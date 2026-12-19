"""紀錄流程的頁面（依手繪 wireflow）：

  F3.2 /intake/bento     篩選便當菜色：左邊一大格主食、右邊三小格配菜、旁邊一碗湯
  F3.3 /intake/portion   調整攝取狀況：依類別分區，每區「＋ 新增」具體菜色，每樣菜一條拉桿
  F3.4 /intake/done      紀錄完成：吉祥物＋今日熱量進度
  F4.2 /intake/other     其它：搜尋餐點、分類標籤、營養資料庫、AI 助手
  F4.3 /intake/ai        AI 助手（示範結果，未串接外部 API）
「這一餐」的草稿存在 layout 的 dcc.Store(id="meal-draft")，邏輯在 meal_draft.py；互動在 callbacks/meal.py。
"""

import math
from pathlib import Path

from dash import dcc, html

from ..components import choice_group, icon
from ..data.dishes import BENTO_TABS, GROUP_KEYS, GROUPS, MEAL_TABS, dish_per_100g, dishes_for, get_dish
from ..data.foods import get_food, search_foods
from ..goals import today_mascot
from ..intake import MEALS, daily_totals, default_meal
from ..data.dishes import item_info
from ..meal_draft import bento_layout, get_item, grouped, totals
from ..nutrition import NUTRIENT_RULES
from ..profiles import get_current_target

TAB_LABELS = {"主食": "主食（澱粉）", "主菜": "主菜", "配菜": "配菜", "湯品": "湯品"}
FOOD_TAB = "資料庫"
ESTIMATE_NOTE = "份量與營養為估算值，僅供參考，不取代營養師建議。"
PORTION_MARKS = {0: "0", 0.5: "0.5", 1: "1", 1.5: "1.5"}


def fmt(value, unit: str = "") -> str:
    text = f"{value:,.1f}" if abs(value) < 10 and value != int(value) else f"{value:,.0f}"
    return f"{text} {unit}".strip()


def unit_kcal(dish: dict) -> float:
    return dish_per_100g(dish)["kcal"] * dish["unit_g"] / 100


# --------------------------------------------------------------------------
# 便當盒（畫面 2 與畫面 3 共用）
#
# 自由拖曳便當畫布：背景隔板僅供視覺參考，菜色可任意拖曳移動與縮放。
# 面積與份數成正比（邊長 ∝ √(portion / full_portion)）：
#   - main_base（主食）：portion = 1.25（250 g）時完整覆蓋左邊整個主食格（寬 52%、高 88%）
#   - side（配菜）：portion = 1.0（1 碟）時約填滿右邊一個配菜格（寬 36%、高 26%）
#   - main_top（主菜）：疊在主食上，可自由拖到任何位置
# 菜色圖片：assets/dishes/<dish_id>.png（或 .webp、.jpg）存在時顯示透明去背圖，否則顯示圖示。
# --------------------------------------------------------------------------
DISH_IMAGE_DIR = Path(__file__).resolve().parents[2] / "assets" / "dishes"
# (佔便當盒寬度 %, 佔便當盒高度 %, 滿格對應份數)
PIECE_SPEC = {
    "main_base": (52.0, 88.0, 1.25),   # 250 g（1.25 碗）完整覆蓋主食格
    "main_top":  (42.0, 54.0, 1.0),
    "side":      (36.0, 26.0, 1.0),
    "soup":      (82.0, 82.0, 1.0),    # 相對於湯碗本身
}


def dish_image_by_id(dish_id: str) -> str | None:
    for ext in ("png", "webp", "jpg"):
        if (DISH_IMAGE_DIR / f"{dish_id}.{ext}").exists():
            return f"/assets/dishes/{dish_id}.{ext}"
    return None


def dish_image(item: dict) -> str | None:
    if item.get("kind") != "dish":
        return None
    return dish_image_by_id(item["id"])


def food_piece(item: dict, layer: str, interactive: bool, selected: bool) -> html.Div:
    src = dish_image(item)
    base_w, base_h, full_portion = PIECE_SPEC.get(layer, PIECE_SPEC["side"])
    scale = math.sqrt(max(float(item["portion"]), 0.05) / full_portion)
    picture = (html.Img(src=src, alt=item["name"], className="piece-img", draggable="false") if src
               else html.Span(item["icon"], className="piece-emoji"))
    children = [html.Div(picture, className="piece-pic"),
                html.Span(f"{item['grams']:,.0f} g", className="piece-grams")]
    if interactive and selected:
        children.append(html.Span(className="piece-handle", title="拖曳放大縮小", **{"aria-hidden": "true"}))
    classes = ["food-piece", f"layer-{layer}"]
    if src:
        classes.append("has-img")
    if interactive:
        classes.append("is-interactive")
        if layer != "soup":
            classes.append("is-movable")
    if selected:
        classes.append("is-selected")
    style = {"--base-w": base_w, "--base-h": base_h, "--scale": f"{scale:.3f}"}
    if layer != "soup":
        style["left"] = f"{item.get('x', 50)}%"
        style["top"] = f"{item.get('y', 50)}%"
    return html.Div(
        children,
        className=" ".join(classes),
        title=item["name"],
        style=style,
        **{"data-key": item["key"], "data-base-w": base_w, "data-base-h": base_h,
           "data-full-portion": full_portion, "data-portion": item["portion"],
           "data-unit": item["unit"], "data-unit-g": item["unit_g"], "data-kcal": item["unit_kcal"]},
    )


def bento_box(layout: dict, interactive: bool = False, compact: bool = False, selected: str | None = None) -> html.Div:
    """左邊一大格主食、右邊直排三小格配菜（背景參考線），菜色可於畫布層自由拖曳擺放，盒外一碗湯。"""
    box_pieces = [food_piece(item, item["layer"], interactive, item["key"] == selected)
                  for item in layout.get("box", [])]
    soup_pieces = [food_piece(item, "soup", interactive, item["key"] == selected)
                   for item in layout.get("soup", [])]
    bg_grid = html.Div(
        [
            html.Div(html.Span("主食（滿格約 250 g）", className="bento-label") if not box_pieces else None,
                     className="bento-cell bento-main"),
            html.Div([html.Div(html.Span(f"配菜 {i}", className="bento-label") if not box_pieces else None,
                               className="bento-cell bento-side") for i in range(1, 4)],
                     className="bento-sides"),
        ],
        className="bento-bg",
        **{"aria-hidden": "true"},
    )
    return html.Div(
        [
            html.Div(
                [bg_grid, html.Div(box_pieces, className="bento-canvas")],
                className="bento-box",
            ),
            html.Div(
                html.Div(soup_pieces or html.Span("湯", className="bento-label"), className="bento-items"),
                className="bento-cell soup-bowl" + ("" if soup_pieces else " is-empty"),
            ),
        ],
        className="bento-stage" + (" is-compact" if compact else " is-interactive" if interactive else ""),
    )


def piece_toolbar(draft: dict | None, selected: str | None) -> html.Div:
    """篩選便當菜色頁：選取中的菜色資訊與 −／＋／移除。"""
    item = get_item(draft, selected) if selected else None
    info = item_info(item) if item else None
    if not info:
        return html.P("按住便當裡的菜可自由拖曳位置；點一下菜色後拖曳右下角圓點即可放大縮小（主食滿格約 250 g）。",
                      className="field-hint")
    nutrients = info["nutrients"]
    key = item["key"]
    thumb_src = dish_image(item)
    thumb = (html.Img(src=thumb_src, alt=info["name"], className="toolbar-thumb") if thumb_src
             else html.Span(info["icon"], className="toolbar-emoji"))
    return html.Div(
        [
            thumb,
            html.Div(
                [html.Strong(info["name"]),
                 html.Span(f"{item['portion']:g} {info['unit']}・{info['grams']:,.0f} g・{nutrients['kcal']:,.0f} kcal",
                           id="piece-live", className="piece-live", **{"data-key": key}),
                 html.Span(f"蛋白質 {fmt(nutrients['protein_g'], 'g')}・脂肪 {fmt(nutrients['fat_g'], 'g')}・"
                           f"碳水 {fmt(nutrients['carbs_g'], 'g')}・鈉 {fmt(nutrients['sodium_mg'], 'mg')}",
                           className="food-sub")],
                className="food-main",
            ),
            html.Div(
                [html.Button("−", id={"type": "piece-step", "index": f"{key}|-"}, n_clicks=0, className="step-btn",
                             title="縮小 0.25 份"),
                 html.Button("＋", id={"type": "piece-step", "index": f"{key}|+"}, n_clicks=0, className="step-btn",
                             title="放大 0.25 份"),
                 html.Button(icon("trash"), id={"type": "bento-remove", "index": key}, n_clicks=0, className="icon-btn",
                             title=f"移除{info['name']}")],
                className="toolbar-actions",
            ),
        ],
        className="card piece-toolbar",
    )


def bento_totals(draft: dict | None) -> html.Div | None:
    meal = totals(draft or {"items": []})
    if not (draft or {}).get("items"):
        return None
    cells = [("熱量", meal["kcal"], "kcal"), ("蛋白質", meal["protein_g"], "g"), ("脂肪", meal["fat_g"], "g"),
             ("碳水", meal["carbs_g"], "g"), ("鈉", meal["sodium_mg"], "mg")]
    return html.Div([html.Div([html.Span(label, className="muted"), html.Strong(fmt(value, unit))], className="ing-cell")
                     for label, value, unit in cells], className="ing-grid bento-totals")


# --------------------------------------------------------------------------
# F3.2 篩選便當菜色
# --------------------------------------------------------------------------
def dish_card(dish: dict) -> html.Div:
    src = dish_image_by_id(dish["dish_id"])
    visual = (html.Img(src=src, alt=dish["name"], className="dish-thumb") if src
              else html.Span(dish["icon"], className="dish-emoji"))
    return html.Div(
        [visual,
         html.Strong(dish["name"]),
         html.Span(f"1 {dish['unit']}・{unit_kcal(dish):,.0f} kcal", className="food-sub"),
         html.Button(icon("plus"), id={"type": "bento-add", "index": dish["dish_id"]}, n_clicks=0,
                     className="dish-add", title=f"把{dish['name']}放進便當")],
        className="dish-card",
    )


def bento_grid(tab: str) -> list:
    cards = [dish_card(dish) for dish in dishes_for(tab=tab)]
    cards.append(dcc.Link([html.Span("＋", className="dish-emoji"), html.Strong("其他"),
                           html.Span("到營養資料庫找", className="food-sub")],
                          href=f"/intake/other?return=bento&tab={tab}", className="dish-card dish-card-more"))
    return cards


def bento_page(query: dict) -> html.Div:
    tab = query.get("tab") if query.get("tab") in BENTO_TABS else "主食"
    return html.Div(
        [
            dcc.Store(id="draft-init", data={"route": "bento", "new": query.get("new") == "1",
                                             "restaurant": query.get("restaurant")}),
            dcc.Store(id="bento-selected"),
            dcc.Store(id="bento-resize"),
            dcc.Store(id="bento-move"),
            html.Div(id="bento-restaurant"),
            html.Div(bento_box(bento_layout({"items": []}), interactive=True), id="bento-box-wrap"),
            html.Div(id="bento-totals"),
            html.Div(piece_toolbar(None, None), id="piece-toolbar"),
            html.P(id="bento-message", className="form-error", role="alert"),
            choice_group("bento-tab", [(t, TAB_LABELS[t]) for t in BENTO_TABS], tab, variant="scroll"),
            html.Div(bento_grid(tab), id="bento-grid", className="dish-grid"),
            html.Div(dcc.Link("下一步：調整攝取份量", href="/intake/portion", id="bento-next",
                              className="btn btn-block is-disabled"), className="sticky-bar"),
        ],
        className="stack meal-page",
    )


# --------------------------------------------------------------------------
# F3.3 調整攝取狀況
# --------------------------------------------------------------------------
def item_label(item: dict) -> str:
    return f"{item['portion']:g} {item['unit']}・{item['grams']:,.0f} g・{item['nutrients']['kcal']:,.0f} kcal"


def group_subtotal(items: list[dict]) -> str:
    if not items:
        return "尚未新增"
    kcal = sum(item["nutrients"]["kcal"] for item in items)
    return f"{len(items)} 樣・約 {kcal:,.0f} kcal"


def portion_row(item: dict) -> html.Div:
    dish = get_dish(item["id"]) if item["kind"] == "dish" else None
    adjustable = bool(dish and len(dish["components"]) or dish and dish["extra_sodium_mg"])
    marks = {**PORTION_MARKS, 1.5: f"1.5 {item['unit']}"}
    return html.Div(
        [
            html.Div(
                [html.Span(item["icon"], className="row-emoji"),
                 html.Div([html.Strong(item["name"]),
                           html.Span(item_label(item), id={"type": "portion-grams", "index": item["key"]},
                                     className="food-sub")], className="food-main"),
                 html.Button("成分", id={"type": "portion-detail", "index": item["key"]}, n_clicks=0,
                             className="btn btn-small btn-outline") if adjustable else None,
                 html.Button(icon("close"), id={"type": "portion-remove", "index": item["key"]}, n_clicks=0,
                             className="icon-btn", title=f"移除{item['name']}")],
                className="portion-head",
            ),
            dcc.Slider(id={"type": "portion-slider", "index": item["key"]}, min=0, max=1.5, step=0.05,
                       value=item["portion"], marks=marks, included=True, className="portion-slider",
                       tooltip={"placement": "top", "always_visible": False}),
        ],
        className="portion-row",
    )


def portion_sections(draft: dict | None) -> list:
    sections = grouped(draft or {"items": []})
    cards = []
    for group, (label, emoji, _unit) in GROUPS.items():
        items = sections.get(group, [])
        cards.append(html.Section(
            [
                html.Div(
                    [html.Span(emoji, className="group-emoji"),
                     html.Div([html.Strong(label),
                               html.Span(group_subtotal(items), id={"type": "group-subtotal", "index": GROUP_KEYS[group]},
                                         className="food-sub")], className="food-main"),
                     html.Button([icon("plus"), html.Span("新增")], id={"type": "group-add", "index": GROUP_KEYS[group]},
                                 n_clicks=0, className="btn btn-small")],
                    className="group-head",
                ),
                *[portion_row(item) for item in items],
            ],
            className="card group-card" + ("" if items else " is-empty"),
        ))
    return cards


def summary_panel(draft: dict | None, user_id: int | None) -> html.Div:
    meal = totals(draft or {"items": []})
    target = get_current_target(user_id) if user_id else None
    eaten = daily_totals(user_id) if user_id else {}
    rows = []
    for key, (label, unit, kind) in NUTRIENT_RULES.items():
        value = meal[key]
        share, warn = "", False
        if target:
            remaining = max(getattr(target, key) - eaten.get(key, 0), 0)
            if remaining:
                share = f"佔今日剩餘 {value / remaining:.0%}"
            elif value:
                share = "今日已達上限" if kind == "limit" else "今日已達標"
            warn = (key == "kcal" or kind == "limit") and value > remaining
        rows.append(html.Div([html.Span(label), html.Strong(fmt(value, unit)), html.Span(share, className="muted")],
                             className="nutrient-row" + (" is-warn" if warn else "")))
    return html.Div(
        [html.Div([html.H3("這一餐的營養"), html.Span(f"{fmt(meal['kcal'])} kcal", className="portion-kcal")],
                  className="section-head-inline"),
         html.Div(rows, className="nutrient-table summary-table"),
         html.P(ESTIMATE_NOTE, className="field-hint")],
        className="card",
    )


def portion_page() -> html.Div:
    return html.Div(
        [
            dcc.Store(id="draft-init", data={"route": None}),
            dcc.Store(id="picker-group"),
            dcc.Store(id="detail-key"),
            html.Div(id="portion-preview"),
            html.Div(id="portion-sections", className="stack"),
            html.Div(id="portion-summary"),
            html.Section([html.Span("餐別", className="field-label"),
                          html.Div(choice_group("portion-meal", MEALS, default_meal()), id="portion-meal-wrap")],
                         className="card stack-tight"),
            html.Div(id="portion-error", className="form-error", role="alert"),
            html.Div(html.Button("確認送出", id="portion-submit", className="btn btn-block"), className="sticky-bar"),
            html.Div(id="picker-modal", className="modal"),
            html.Div(id="detail-modal", className="modal"),
        ],
        className="stack meal-page",
    )


def picker_content(group: str, draft: dict | None) -> list:
    label, emoji, _ = GROUPS[group]
    existing = {item["id"] for item in (draft or {}).get("items", [])}
    dishes = [dish for dish in dishes_for(group=group) if dish["dish_id"] not in existing]
    options = [(dish["dish_id"], f"{dish['icon']} {dish['name']}") for dish in dishes]
    return [
        html.Div(
            [
                html.Div([html.H3(f"新增{label}"),
                          html.Button(icon("close"), id="picker-cancel", n_clicks=0, className="icon-btn")],
                         className="section-head-inline"),
                choice_group("picker-choice", options, [], multi=True, variant="chips"),
                None if options else html.P("這一區的菜色都已加入，可以到營養資料庫找其他食材。", className="muted"),
                dcc.Link([icon("database"), html.Span("到營養資料庫找")],
                         href=f"/intake/other?return=portion&group={group}&tab={FOOD_TAB}", className="link icon-link"),
                html.Button("加入", id="picker-confirm", n_clicks=0, className="btn btn-block"),
            ],
            className="modal-sheet stack-tight",
        ),
    ]


def detail_content(item: dict | None) -> list:
    """成分面板：份量由主畫面的拉桿決定，這裡只調整食材、用油與調味。"""
    if item is None:
        return []
    dish = get_dish(item["id"]) if item["kind"] == "dish" else None
    close = html.Button(icon("close"), id="ing-cancel", n_clicks=0, className="icon-btn")
    if dish is None:
        return [html.Div([html.Div([html.H3("成分"), close], className="section-head-inline"),
                          html.P("這是營養資料庫的單一食材，沒有成分可以調整。", className="muted")],
                         className="modal-sheet stack-tight")]
    overrides = item.get("overrides") or {}
    rows = []
    for food_id, grams in dish["components"]:
        food = get_food(food_id)
        name = food["name"] if food else food_id
        key = "oil" if food_id == "M1100101" else food_id
        label = "用油" if key == "oil" else name
        rows.append(html.Div(
            [html.Div([html.Span(label), html.Span(f"配方 {grams:g} g／100 g", className="muted small")],
                      className="bar-label"),
             dcc.Slider(id={"type": "ing-slider", "index": key}, min=0, max=2, step=0.1,
                        value=float(overrides.get(key, 1)), marks={0: "0", 1: "100%", 2: "200%"})],
            className="ing-row"))
    salt = float(overrides.get("salt", 1))
    return [html.Div(
        [
            html.Div([html.H3(f"{dish['name']}的成分"), close], className="section-head-inline"),
            *rows,
            html.Div([html.Span("調味（鈉）", className="field-label"),
                      choice_group("ing-salt", [(0.5, "清淡"), (1, "一般"), (1.5, "重口味")], salt)],
                     className="field"),
            html.Div(id="ing-preview", className="ing-preview"),
            dcc.Link([icon("plus"), html.Span("加入其他食材")],
                     href=f"/intake/other?return=portion&group={item['group']}&tab={FOOD_TAB}", className="link icon-link"),
            html.Div([html.Button("重設為預設", id="ing-reset", n_clicks=0, className="btn btn-small btn-outline"),
                      html.Button("套用", id="ing-save", n_clicks=0, className="btn btn-small")], className="button-row"),
        ],
        className="modal-sheet stack-tight",
    )]


# --------------------------------------------------------------------------
# F3.4 紀錄完成
# --------------------------------------------------------------------------
def done_page(user_id: int) -> html.Div:
    target = get_current_target(user_id)
    if target is None:
        return html.Div([html.P("尚未設定營養目標"), dcc.Link("填寫基本資料", href="/onboarding/profile", className="btn")],
                        className="card")
    mascot = today_mascot(user_id, target)
    eaten = daily_totals(user_id)
    percent = eaten["kcal"] / target.kcal * 100 if target.kcal else 0
    over = eaten["kcal"] > target.kcal
    protein = eaten["protein_g"]
    return html.Div(
        [
            html.Section(
                [html.Img(src=mascot.gif, alt=mascot.label, className="mascot-big"),
                 html.Div(mascot.message, className=f"speech-bubble mascot-{mascot.kind}")],
                className="mascot-stage",
            ),
            html.Section(
                [
                    html.H3("今日營養目標攝取狀況"),
                    html.Div([html.Span("熱量"), html.Strong(f"{eaten['kcal']:,.0f} / {target.kcal:,.0f} kcal")],
                             className="summary-row"),
                    html.Div(html.Div(className="progress-fill", style={"width": f"{min(percent, 100):.0f}%"}),
                             className="progress-bar" + (" is-over" if over else "")),
                    html.Div([html.Span("蛋白質"), html.Strong(f"{protein:,.0f} / {target.protein_g:,.0f} g")],
                             className="summary-row"),
                    html.Div(html.Div(className="progress-fill",
                                      style={"width": f"{min(protein / target.protein_g * 100 if target.protein_g else 0, 100):.0f}%"}),
                             className="progress-bar is-protein"),
                ],
                className="card stack-tight",
            ),
            dcc.Link("完成記錄", href="/intake", className="btn btn-block"),
            dcc.Link("查看歷史趨勢", href="/goals", className="btn btn-block btn-outline"),
        ],
        className="stack meal-page",
    )


# --------------------------------------------------------------------------
# F4.2 其它
# --------------------------------------------------------------------------
def other_card(key: str, emoji: str, name: str, sub: str, selected: bool) -> html.Button:
    return html.Button(
        [html.Span(emoji, className="dish-emoji"), html.Strong(name), html.Span(sub, className="food-sub"),
         html.Span(icon("check"), className="dish-check")],
        id={"type": "other-pick", "index": key}, n_clicks=0,
        className="dish-card is-pickable" + (" is-selected" if selected else ""),
    )


def other_grid(tab: str | None, keyword: str | None, selected: list | None) -> list:
    keyword = (keyword or "").strip()
    picked = set(selected or [])
    if tab == FOOD_TAB:
        if not keyword:
            return [html.P("輸入食材名稱，搜尋營養資料庫（2,213 種食材，1 份＝100 g）。", className="muted empty-hint grid-wide")]
        frame = search_foods(keyword, limit=30)
        if frame.empty:
            return [html.P(f"營養資料庫找不到「{keyword}」，可以改用下方的手動輸入。", className="muted grid-wide")]
        return [other_card(f"food:{row['food_id']}", "🔎", row["name"],
                           f"{row['category']}・{row['kcal']:,.0f} kcal／100 g" if row["kcal"] == row["kcal"] else row["category"],
                           f"food:{row['food_id']}" in picked)
                for _, row in frame.iterrows()]
    dishes = dishes_for(tab=None if keyword else tab, keyword=keyword)
    dishes = [dish for dish in dishes if dish["source"] == "meal" or keyword]
    if not dishes:
        return [html.P(f"常見餐點找不到「{keyword}」，可以切到「營養資料庫」搜尋。", className="muted grid-wide")]
    return [other_card(f"dish:{dish['dish_id']}", dish["icon"], dish["name"],
                       f"1 {dish['unit']}・{unit_kcal(dish):,.0f} kcal", f"dish:{dish['dish_id']}" in picked)
            for dish in dishes]


def other_page(query: dict) -> html.Div:
    from .intake import manual_form

    ret = query.get("return") if query.get("return") in {"bento", "portion"} else None
    tab = query.get("tab") if query.get("tab") in MEAL_TABS + [FOOD_TAB] else (FOOD_TAB if ret else MEAL_TABS[0])
    next_label = {"bento": "放進便當", "portion": "加入這一區"}.get(ret, "下一步：調整攝取份量")
    return html.Div(
        [
            dcc.Store(id="draft-init", data={"route": None if ret else "other", "new": query.get("new") == "1"}),
            dcc.Store(id="other-context", data={"return": ret, "group": query.get("group"),
                                                "tab": query.get("tab")}),
            dcc.Store(id="other-selected", data=[]),
            html.Div([icon("search", "search-icon"), dcc.Input(id="other-search", type="search", placeholder="搜尋餐點，例如：蛋餅、牛肉麵、雞胸",
                                debounce=True, autoComplete="off", className="search-input")],
                     className="search-bar"),
            choice_group("other-tab", [(t, "營養資料庫" if t == FOOD_TAB else t) for t in MEAL_TABS + [FOOD_TAB]], tab,
                         variant="scroll"),
            html.Div(other_grid(tab, "", []), id="other-grid", className="dish-grid"),
            manual_form(),
            html.Div(
                [html.Span("尚未選擇", id="other-count", className="muted"),
                 dcc.Link([icon("sparkle"), html.Span("AI 助手")], href="/intake/ai", className="btn btn-small btn-outline"),
                 html.Button(next_label, id="other-next", n_clicks=0, disabled=True, className="btn btn-small")],
                className="sticky-bar other-bar",
            ),
        ],
        className="stack meal-page",
    )


# --------------------------------------------------------------------------
# F4.3 AI 助手（示範）
# --------------------------------------------------------------------------
def ai_page() -> html.Div:
    return html.Div(
        [
            dcc.Store(id="ai-data"),
            html.Div([icon("sparkle"), html.Span("示範模式：目前尚未串接 AI 服務，按「辨識」會載入一組固定的示範結果。")],
                     className="notice-card"),
            dcc.Upload(id="ai-upload", accept="image/*", max_size=5 * 1024 * 1024,
                       children=html.Div([icon("camera"), html.Span("拍照或選擇照片")], className="upload-inner"),
                       className="upload-box"),
            html.Div(id="ai-preview"),
            html.Button([icon("sparkle"), html.Span("辨識")], id="ai-run", n_clicks=0, className="btn btn-block"),
            html.Div(id="ai-result"),
            html.P("照片只用於這次辨識，不會存入資料庫；之後串接 AI 服務時，照片會傳送到外部 AI 服務。", className="field-hint"),
        ],
        className="stack meal-page",
    )
