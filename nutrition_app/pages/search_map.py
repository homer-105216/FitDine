"""地圖搜尋（Wireflow 6 地圖、6.1 附近店家、6.2 搜尋店家、6.1.1 店家詳細資訊）。

店家資料來自 datasets/curated/healthy_restaurants.csv（自行整理）。
使用者位置由瀏覽器定位取得，存在 layout 的 dcc.Store(id="user-location")。
互動邏輯在 callbacks/search_map.py。
"""

import math
from urllib.parse import quote

import pandas as pd
from dash import dcc, html

from ..components import icon
from ..config import CITY_CENTERS, PLACE_KINDS
from ..data import format_distance, get_place, load_places, menu_for, query_places
from ..figures import store_map
from .intake import fmt, search_input

CITY_OPTIONS = [{"label": "臺南市", "value": "臺南市"}, {"label": "高雄市", "value": "高雄市"}]
NEAR = "near"
KIND_OPTIONS = [{"label": "健康餐盒", "value": "box"}, {"label": "衛生局輔導", "value": "bureau"},
                {"label": "全部", "value": "all"}]
BUREAU_NOTE = ("此店家列於臺南市政府衛生局「輔導推動健康餐飲店」名單。名單包含一般餐廳，"
               "不代表每道餐點都經過營養設計，點餐時仍可參考今日營養目標。")


def kind_filter(id_: str, value: str = "box") -> dcc.RadioItems:
    return dcc.RadioItems(id=id_, options=KIND_OPTIONS, value=value, className="segmented segmented-3",
                          inputClassName="segmented-input", labelClassName="segmented-label")


def kind_value(kind: str | None) -> str | None:
    return None if kind in (None, "", "all") else kind
PREVIEW_COUNT = 5
HOURS_NOTE = "營業時間整理自網路資料，可能依星期或店家調整而不同，出發前請以店家公告為準。"


# --------------------------------------------------------------------------
# 共用
# --------------------------------------------------------------------------
def place_row(row) -> dcc.Link:
    distance = format_distance(row.get("distance_km"))
    tags = " ".join(f"#{tag}" for tag in row["tag_list"][:3])
    if row["kind"] == "bureau":
        tags = " ".join(f"#{tag}" for tag in row["tag_list"])
    return dcc.Link(
        [
            html.Span(icon("map"), className=f"place-pin pin-{row['kind']}"),
            html.Div(
                [html.Strong(row["name"]),
                 html.Span(f"{row['district']}・{row['hours'] or ('營業時間未提供' if row['kind'] == 'box' else row['address'])}",
                           className="food-sub"),
                 html.Span(tags, className="place-tags") if tags else None],
                className="food-main",
            ),
            html.Span(distance or ("" if row["has_geo"] else "尚無座標"), className="place-distance"),
        ],
        href=f"/restaurant/{row['id']}",
        className="food-row place-row",
    )


def place_list(frame, limit: int | None = None, empty: str = "沒有符合的店家") -> html.Div:
    if frame is None or frame.empty:
        return html.P(empty, className="muted empty-hint")
    rows = [place_row(row) for _, row in (frame.head(limit) if limit else frame).iterrows()]
    return html.Div(rows, className="food-list")


def geo_notice() -> html.Div | None:
    places = load_places()
    if places.empty:
        return html.Div("找不到店家資料檔 datasets/curated/healthy_restaurants.csv", className="alert-card")
    missing = int((~places["has_geo"]).sum())
    if not missing:
        return None
    return html.Div(
        [icon("map"),
         html.Span(f"有 {missing} 家店尚無經緯度，不會顯示在地圖上。請在專案資料夾執行 "
                   "python scripts/geocode_restaurants.py 補上座標。")],
        className="notice-card",
    )


def map_view(city: str, location: dict | None, kind: str | None = "box"):
    """依城市、類別或使用者位置產生地圖與附近清單，回傳 (figure, 清單, 說明文字)。"""
    kind = kind_value(kind)
    label = {"box": "健康餐盒", "bureau": "衛生局輔導店家"}.get(kind, "健康餐店家")
    if city == NEAR and location:
        frame = query_places(None, location=location, kind=kind)
        nearby = frame[frame["distance_km"].notna()]
        figure = store_map(frame, (location["lat"], location["lon"]), 13.5, location, revision=NEAR)
        heading = f"離你最近的{label}"
        return figure, place_list(nearby, PREVIEW_COUNT, "附近沒有已建立座標的店家"), heading

    if city == NEAR:
        heading = "請先按「定位」，目前顯示臺南市"
        city = "臺南市"
    else:
        city = city if city in CITY_CENTERS else "臺南市"
        heading = f"{city}的{label}" + ("（依距離）" if location else "")
    frame = query_places(city, location=location, kind=kind)
    figure = store_map(frame, CITY_CENTERS[city], 12, location, revision=city)
    empty = "衛生局輔導名單目前只有臺南市的資料" if kind == "bureau" and city != "臺南市" else "沒有符合的店家"
    return figure, place_list(frame, PREVIEW_COUNT, empty), heading


# --------------------------------------------------------------------------
# 6 地圖
# --------------------------------------------------------------------------
def map_page() -> html.Div:
    figure, preview, heading = map_view("臺南市", None)
    return html.Div(
        [
            dcc.Link([icon("search", "search-icon"), html.Span("搜尋店家名稱、地址或行政區")],
                     href="/map/search", className="search-bar search-link"),
            html.Div(
                [
                    dcc.RadioItems(
                        id="map-city",
                        options=[{"label": "我的附近", "value": NEAR}] + CITY_OPTIONS,
                        value="臺南市",
                        className="category-scroll", inputClassName="chip-input", labelClassName="chip-label",
                    ),
                    html.Button([icon("map"), html.Span("定位")], id="locate-btn", className="btn btn-small"),
                ],
                className="map-toolbar",
            ),
            kind_filter("map-kind"),
            html.P(id="locate-status", className="muted small", role="status"),
            geo_notice(),
            html.Div(
                dcc.Graph(id="map-graph", figure=figure, className="map-graph",
                          config={"displayModeBar": False, "scrollZoom": True, "responsive": True}),
                className="map-card card",
            ),
            html.Div([html.H3(heading, id="map-heading"), dcc.Link("查看全部", href="/map/nearby", className="link")],
                     className="section-head"),
            html.Div(preview, id="map-list"),
            html.P("點選地圖標記可查看店家資訊：綠色為健康餐盒，橘色為衛生局輔導的健康餐飲店（僅台南）。",
                   className="field-hint"),
        ],
        className="stack",
    )


# --------------------------------------------------------------------------
# 6.1 附近的健康餐店家
# --------------------------------------------------------------------------
def nearby_page() -> html.Div:
    return html.Div(
        [
            dcc.RadioItems(id="nearby-city", options=[{"label": "全部", "value": ""}] + CITY_OPTIONS, value="",
                           className="category-scroll", inputClassName="chip-input", labelClassName="chip-label"),
            kind_filter("nearby-kind"),
            dcc.RadioItems(id="nearby-sort",
                           options=[{"label": "依距離", "value": "distance"}, {"label": "依店名", "value": "name"}],
                           value="distance", className="segmented", inputClassName="segmented-input",
                           labelClassName="segmented-label"),
            html.Div(place_list(query_places(kind="box")), id="nearby-list"),
            html.P(HOURS_NOTE, className="field-hint"),
        ],
        className="stack",
    )


# --------------------------------------------------------------------------
# 6.2 搜尋指定店家
# --------------------------------------------------------------------------
def search_page() -> html.Div:
    return html.Div(
        [
            search_input("place-search", "店名、路名或行政區，例如：舒肥、東區"),
            html.Div(html.P("輸入關鍵字開始搜尋。", className="muted empty-hint"), id="place-results"),
        ],
        className="stack",
    )


def search_results(keyword: str | None, location: dict | None) -> html.Div:
    if not (keyword or "").strip():
        return html.P("輸入關鍵字開始搜尋。", className="muted empty-hint")
    frame = query_places(None, keyword, location)
    return html.Div([html.P(f"搜尋結果 {len(frame)} 筆", className="muted result-count"),
                     place_list(frame, empty=f"找不到「{keyword.strip()}」相關的店家")])


# --------------------------------------------------------------------------
# 6.1.1 店家詳細資訊
# --------------------------------------------------------------------------
def known(value) -> bool:
    return value is not None and not (isinstance(value, float) and math.isnan(value))


def menu_section(place_id: str) -> html.Section:
    items = menu_for(place_id)
    if not items:
        return html.Section(
            [
                html.H3("菜單營養資訊"),
                html.P("這家店目前沒有公開餐點的營養標示。", className="empty-hint"),
                html.P("用餐後可以依包裝或菜單上的資訊手動記錄，或到營養資料庫依食材估算。", className="muted"),
                html.Div([dcc.Link("手動記錄這一餐", href="/intake", className="btn btn-small"),
                          dcc.Link("用營養資料庫估算", href="/foods", className="btn btn-small btn-outline")],
                         className="button-row"),
            ],
            className="card stack-tight",
        )
    rows = []
    for index, item in enumerate(items):
        values = [f"{label} {fmt(item[key], unit)}" for key, label, unit in
                  [("kcal", "熱量", "kcal"), ("protein_g", "蛋白質", "g"), ("fat_g", "脂肪", "g"), ("carbs_g", "碳水", "g")]
                  if known(item.get(key))]
        rows.append(html.Div(
            [
                html.Div([html.Strong(item["item"]),
                          html.Span("・".join(values) or "營養資訊未公開", className="food-sub"),
                          html.Span(f"來源：{item['checked_date']}", className="food-sub") if item.get("checked_date") else None],
                         className="food-main"),
                html.Button([icon("plus")], id={"type": "menu-add", "index": f"{place_id}|{index}"},
                            className="icon-btn icon-btn-accent", title="加入今日紀錄"),
            ],
            className="log-row menu-row",
        ))
    return html.Section(
        [html.H3("菜單營養資訊"), *rows,
         html.P("數值為店家或網路公開資訊；未公開的營養素加入紀錄時以 0 計算。", className="field-hint"),
         html.Div(id="menu-add-error", className="form-error", role="alert")],
        className="card meal-card",
    )


def detail_page(place_id: str) -> html.Div:
    place = get_place(place_id)
    if place is None:
        return html.Section([html.H2("找不到這家店"), dcc.Link("回到地圖", href="/map", className="btn")], className="card")
    maps_url = "https://www.google.com/maps/search/?api=1&query=" + quote(f"{place['name']} {place['address']}")
    mini_map = None
    if place["has_geo"]:
        mini_map = dcc.Graph(
            figure=store_map(pd.DataFrame([place]), (place["lat"], place["lon"]), 15, revision=place_id),
            config={"displayModeBar": False, "staticPlot": False, "scrollZoom": False},
            className="map-graph map-graph-small",
        )
    precision_note = {"巷弄": "地圖位置為巷口附近", "路段": "地圖位置為路段附近，可能有數百公尺誤差",
                      "店名": "地圖位置依店名查詢，可能不精確"}.get(place.get("geo_precision", ""))
    info_rows = [
        ("地址", place["address"]),
        ("電話", html.A(place["phone"], href=f"tel:{place['phone']}", className="link") if place["phone"] else "未提供"),
        ("營業時間", place["hours"] or "未提供"),
        ("類別", PLACE_KINDS.get(place["kind"], "")),
    ]
    return html.Div(
        [
            html.Section(
                [
                    html.Div([html.Span(f"#{tag}", className="chip") for tag in place["tag_list"]], className="chip-row"),
                    html.H2(place["name"], className="food-title"),
                    html.P(f"{place['city']}{place['district']}", className="muted"),
                    html.Div([html.Div([html.Span(label, className="muted"), html.Span(value)], className="info-row")
                              for label, value in info_rows], className="info-list"),
                    html.P(BUREAU_NOTE if place["kind"] == "bureau" else HOURS_NOTE, className="field-hint"),
                    html.A([icon("map"), html.Span("在 Google 地圖開啟／導航")], href=maps_url, target="_blank",
                           rel="noopener", className="btn btn-block btn-outline"),
                ],
                className="card stack-tight",
            ),
            html.Div([mini_map, html.P(precision_note, className="field-hint") if precision_note else None],
                     className="card map-card") if mini_map else None,
            menu_section(place_id),
            html.P(["店家資料整理自 ", html.A(place["source_name"], href=place["source_url"], target="_blank",
                                         rel="noopener", className="link"),
                    f"（{place['checked_date']}）"], className="source-note"),
        ],
        className="stack",
    )


def render(page, params, ctx):
    if page.path == "/map":
        return map_page()
    if page.path == "/map/nearby":
        return nearby_page()
    if page.path == "/map/search":
        return search_page()
    return detail_page(params.get("id", ""))
