"""F1 健康餐雷達（登入後的第一個畫面）與店家資訊頁。

只列出「現在正在營業」的店家；離休息 30 分鐘內的店加上提醒。
使用者位置由瀏覽器定位取得，存在 layout 的 dcc.Store(id="user-location")。
互動邏輯在 callbacks/radar.py。
"""

from datetime import datetime

from dash import dcc, html

from ..components import choice_group, icon
from ..config import DEFAULT_LOCATION, FAR_AWAY_M
from ..data.restaurants import (
    DAY_LABELS, categories, data_center, district_center, districts, distance_m, format_distance,
    get_restaurant, maps_url, nearby_open, next_opening, status_for, week_hours,
)
from .. import demo_clock
from ..demo_clock import store_now
from ..figures import CATEGORY_COLORS, radar_figure

RADIUS_OPTIONS = [("500", "500 m"), ("1000", "1 km"), ("3000", "3 km"), ("5000", "5 km")]
SORT_OPTIONS = [("distance", "距離近→遠"), ("rating", "評分高→低")]
GPS = "gps"


# --------------------------------------------------------------------------
# 位置
# --------------------------------------------------------------------------
def resolve_center(place: str | None, location: dict | None) -> dict:
    """決定雷達圓心：{lat, lon, label, note}。

    選了行政區 → 該區店家的平均座標；選「目前位置」→ 瀏覽器定位結果；
    無法定位或不在高雄 → 預設位置（美麗島站）並附上說明。
    """
    if place and place != GPS:
        center = district_center(place)
        if center:
            return {"lat": center[0], "lon": center[1], "label": f"{place}中心", "note": None}
    if location and location.get("lat") is not None:
        lat0, lon0 = data_center()
        if distance_m(lat0, lon0, location["lat"], location["lon"]) <= FAR_AWAY_M:
            accuracy = location.get("accuracy")
            label = "目前位置" + (f"（誤差約 {accuracy:,.0f} m）" if accuracy else "")
            return {"lat": location["lat"], "lon": location["lon"], "label": label, "note": None}
        note = "你目前不在高雄，先以美麗島站為中心；也可以改選行政區。"
    elif location and location.get("error"):
        note = f"無法取得位置（{location['error']}），先以美麗島站為中心；也可以改選行政區。"
    else:
        note = "定位中…取得位置前先以美麗島站為中心。"
    return {"lat": DEFAULT_LOCATION["lat"], "lon": DEFAULT_LOCATION["lon"],
            "label": f"預設：{DEFAULT_LOCATION['label']}", "note": note}


# --------------------------------------------------------------------------
# 清單
# --------------------------------------------------------------------------
def category_chip(category: str) -> html.Span:
    return html.Span(category, className="cat-chip", style={"--cat": CATEGORY_COLORS.get(category, "#94a3b8")})


def status_badge(row) -> html.Span:
    if row["status"] == "closing":
        return html.Span(f"{row['minutes_left']} 分鐘後休息", className="status-badge is-closing")
    return html.Span(f"營業至 {row['closes_at']}", className="status-badge is-open")


def rating_text(row) -> str:
    if row["rating"] != row["rating"]:   # NaN
        return "尚無評分"
    return f"★ {row['rating']:.1f}（{row['reviews']:,}）"


def restaurant_row(row) -> dcc.Link:
    warning = None
    if row["walk_min"] > row["minutes_left"]:
        warning = html.Span("走過去可能已休息", className="walk-warn")
    return dcc.Link(
        [
            html.Span(str(row["rank"]), className="rank-badge" + (" is-top" if row["rank"] <= 3 else "")),
            html.Div(
                [html.Div([html.Strong(row["name"]), category_chip(row["category"])], className="row-title"),
                 html.Span(f"{format_distance(row['distance_m'])}・步行約 {row['walk_min']} 分・{rating_text(row)}",
                           className="food-sub"),
                 html.Div([status_badge(row), warning], className="row-badges")],
                className="food-main",
            ),
        ],
        href=f"/restaurant/{row['id']}",
        className="food-row restaurant-row" + (" is-closing" if row["status"] == "closing" else ""),
    )


def radar_view(place: str | None, radius: str | None, cats: list | None, sort_by: str | None,
               location: dict | None, now: datetime | None = None):
    """回傳 (figure, 清單, 標題, 位置文字, 提醒)。"""
    now = now or store_now()
    center = resolve_center(place, location)
    radius_m = float(radius or 1000)
    frame = nearby_open(center["lat"], center["lon"], radius_m, categories_=cats or [],
                        sort_by=sort_by or "distance", now=now)
    frame = frame.copy()
    frame["rank"] = range(1, len(frame) + 1)
    figure = radar_figure(frame, radius_m, revision=f"{place}-{radius}")
    heading = f"附近營業中 {len(frame)} 家"
    closing_count = int((frame["status"] == "closing").sum()) if len(frame) else 0
    alerts = []
    if center["note"]:
        alerts.append(html.P(center["note"], className="muted small"))
    if closing_count:
        alerts.append(html.Div([icon("clock"), html.Span(f"有 {closing_count} 家店即將休息，請留意時間")],
                               className="notice-card is-warn"))
    if not cats:
        items = html.P("請至少選擇一個類別。", className="muted empty-hint")
    elif frame.empty:
        upcoming = next_opening(center["lat"], center["lon"], radius_m, now)
        hint = None
        if upcoming:
            day = {0: "今天", 1: "明天"}.get(upcoming["opens_day_offset"], f"{upcoming['opens_day_offset']} 天後")
            hint = html.P(f"半徑內最快開門的是「{upcoming['name']}」，{day} {upcoming['opens_at']} 開始營業。", className="muted")
        items = html.Div(
            [html.P("附近目前沒有營業中的健康餐", className="empty-hint"), hint,
             html.Button("擴大到 3 km", id="radar-expand", className="btn btn-small") if radius_m < 3000 else None],
            className="card empty-card stack-tight",
        )
    else:
        items = html.Div([restaurant_row(row) for _, row in frame.iterrows()], className="food-list")
    return figure, items, heading, center["label"], alerts



# --------------------------------------------------------------------------
# Demo 時間（展示用）
# --------------------------------------------------------------------------
def demo_status():
    """回傳 (按鈕文字, 按鈕 class)。"""
    if demo_clock.is_active():
        return f"Demo 時間：{demo_clock.label()}", "demo-toggle is-active"
    return "Demo 時間", "demo-toggle"


def demo_panel() -> html.Div:
    text, css = demo_status()
    now = store_now()
    return html.Div(
        [
            html.Button([icon("clock"), html.Span(text, id="demo-label")], id="demo-toggle", className=css,
                        type="button", title="調整店家營業狀態使用的時間，方便展示"),
            html.Div(
                [
                    html.P("把雷達、店家頁與集點的營業判斷調到指定時間，時間會從這裡繼續往前走。"
                           "飲食紀錄的日期不受影響。開啟期間，到店集點不檢查與店家的距離。", className="muted small"),
                    html.Div([html.Button(name, id={"type": "demo-preset", "index": code}, n_clicks=0,
                                          className="btn btn-small btn-outline", type="button")
                              for code, name, _day, _time in demo_clock.PRESETS], className="demo-presets"),
                    html.Div(
                        [dcc.Dropdown(id="demo-day", options=[{"label": f"週{d}", "value": i}
                                                              for i, d in enumerate(demo_clock.WEEKDAYS)],
                                      value=now.weekday(), clearable=False, searchable=False, className="demo-day"),
                         dcc.Dropdown(id="demo-hour", options=[{"label": f"{h:02d} 時", "value": h} for h in range(24)],
                                      value=now.hour, clearable=False, searchable=False, className="demo-hm"),
                         dcc.Dropdown(id="demo-minute", options=[{"label": f"{m:02d} 分", "value": m} for m in range(0, 60, 5)],
                                      value=now.minute // 5 * 5, clearable=False, searchable=False, className="demo-hm"),
                         html.Button("套用", id="demo-apply", className="btn btn-small", type="button")],
                        className="demo-custom",
                    ),
                    html.Button("恢復實際時間", id="demo-reset", className="demo-reset", type="button"),
                ],
                id="demo-panel", className="demo-panel card stack-tight", hidden=True,
            ),
        ],
        className="demo-clock",
    )


def radar_page() -> html.Div:
    cats = categories()
    figure, items, heading, label, alerts = radar_view(GPS, "1000", cats, "distance", None)
    return html.Div(
        [
            dcc.Store(id="radar-autolocate", data=1),
            dcc.Interval(id="radar-tick", interval=60_000),   # 每分鐘更新營業狀態
            html.Div(
                [html.Div([icon("map"), html.Span(label, id="radar-location")], className="location-line"),
                 html.Button([icon("radar"), html.Span("重新定位")], id="locate-btn", className="btn btn-small btn-outline")],
                className="radar-toolbar",
            ),
            html.P(id="locate-status", className="muted small", role="status"),
            demo_panel(),
            dcc.Store(id="demo-clock"),
            choice_group("radar-place", [(GPS, "目前位置")] + districts(), GPS, variant="scroll"),
            html.Div([html.Span("搜尋半徑", className="field-label"), choice_group("radar-radius", RADIUS_OPTIONS, "1000")],
                     className="field"),
            choice_group("radar-cats", cats, cats, multi=True, variant="chips"),
            html.Div(
                [dcc.Graph(id="radar-graph", figure=figure, className="radar-graph",
                           config={"displayModeBar": False, "responsive": True}),
                 html.Div(className="radar-sweep", **{"aria-hidden": "true"})],
                className="radar-card",
            ),
            html.Div(id="radar-picked"),
            html.Div(alerts, id="radar-alerts", className="stack-tight"),
            html.Div([html.H3(heading, id="radar-heading"), choice_group("radar-sort", SORT_OPTIONS, "distance")],
                     className="section-head radar-list-head"),
            html.Div(items, id="radar-list"),
            html.P("只顯示現在營業中的店家；營業時間來自 Google 地圖，可能因店家調整而不同。", className="field-hint"),
        ],
        className="stack radar-page",
    )


def picked_card(restaurant_id: str, now: datetime | None = None) -> html.Div | None:
    row = get_restaurant(restaurant_id)
    if row is None:
        return None
    status = status_for(row, now)
    text = (f"{status['minutes_left']} 分鐘後休息" if status["status"] == "closing"
            else f"營業至 {status.get('closes_at', '')}")
    return dcc.Link(
        [html.Div([html.Strong(row["name"]), category_chip(row["category"])], className="row-title"),
         html.Span(f"{row['district']}・{text}・{rating_text(row)}", className="food-sub"),
         html.Span(["查看店家", icon("back", "flip")], className="link")],
        href=f"/restaurant/{row['id']}", className="card picked-card",
    )


# --------------------------------------------------------------------------
# F1.1 店家資訊
# --------------------------------------------------------------------------
def hours_table(row, now: datetime) -> html.Div:
    today = now.weekday()
    rows = []
    for index, (label, text) in enumerate(zip(DAY_LABELS, week_hours(row))):
        rows.append(html.Div([html.Span(label), html.Span(text or "未提供")],
                             className="hours-row" + (" is-today" if index == today else "")))
    return html.Div(rows, className="hours-table")


def status_line(status: dict) -> html.Div:
    kind = status["status"]
    if kind == "open":
        text, css = f"營業中・營業至 {status['closes_at']}", "is-open"
    elif kind == "closing":
        text, css = f"即將休息・{status['minutes_left']} 分鐘後（{status['closes_at']}）", "is-closing"
    elif kind == "unknown":
        text, css = "營業時間未提供", "is-closed"
    elif status.get("opens_at"):
        day = {0: "今天", 1: "明天"}.get(status["opens_day_offset"], f"{status['opens_day_offset']} 天後")
        text, css = f"休息中・{day} {status['opens_at']} 開始營業", "is-closed"
    else:
        text, css = "休息中", "is-closed"
    return html.Div([icon("clock"), html.Span(text)], className=f"status-line {css}")


def detail_page(restaurant_id: str, user_id: int | None) -> html.Div:
    from ..stamps import store_summary   # 避免循環匯入

    row = get_restaurant(restaurant_id)
    if row is None:
        return html.Section([html.H2("找不到這家店"), dcc.Link("回到雷達", href="/radar", className="btn")], className="card")
    now = store_now()
    summary = store_summary(user_id, restaurant_id) if user_id else None
    stamp_text = (f"你在這家店已集點 {summary['count']} 次，最近一次 {summary['last']}" if summary and summary["count"]
                  else "你還沒在這家店集過點")
    info_rows = [
        ("地址", row["address"]),
        ("電話", html.A(row["phone"], href=f"tel:{row['phone']}", className="link") if row["phone"] else "未提供"),
        ("評分", rating_text(row)),
    ]
    return html.Div(
        [
            html.Section(
                [
                    html.Div([category_chip(row["category"]), html.Span(row["district"], className="chip")], className="chip-row"),
                    html.H2(row["name"], className="food-title"),
                    status_line(status_for(row, now)),
                    html.P(f"目前以 Demo 時間（{demo_clock.label(now)}）判斷營業狀態", className="field-hint")
                    if demo_clock.is_active() else None,
                    html.Div([html.Div([html.Span(label, className="muted"), html.Span(value)], className="info-row")
                              for label, value in info_rows], className="info-list"),
                    html.Div(
                        [html.A([icon("map"), html.Span("Google 地圖導航")], href=maps_url(row), target="_blank",
                                rel="noopener", className="btn btn-outline"),
                         dcc.Link([icon("qr"), html.Span("到店集點")], href="/stamps/scan", className="btn")],
                        className="button-row",
                    ),
                    html.P([icon("stamp"), html.Span(stamp_text)], className="muted small stamp-note"),
                ],
                className="card stack-tight",
            ),
            html.Section([html.H3("營業時間"), hours_table(row, now),
                          html.P("營業時間來自 Google 地圖，出發前請以店家公告為準。", className="field-hint")],
                         className="card stack-tight"),
        ],
        className="stack",
    )


def render(page, params, ctx):
    if page.path == "/radar":
        return radar_page()
    return detail_page(params.get("id", ""), ctx.get("user_id"))
