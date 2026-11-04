"""營養紀錄 & 資料庫（Wireflow 10 營養資料庫、8.1 詳細營養含量、8 今日攝取）。

互動邏輯在 callbacks/intake.py。
"""

import math

from dash import dcc, html

from ..components import icon
from ..data import food_categories, get_food, search_foods
from ..intake import MEALS, default_meal, list_logs, today
from ..nutrition import (
    NUTRIENT_RULES,
    macro_energy_ratio,
    missing_nutrients,
    nutrients_for_portion,
    summarize_intake,
    NutritionTarget,
)
from ..profiles import get_current_target

SEARCH_LIMIT = 50
QUICK_KEYWORDS = ["雞胸肉", "雞蛋", "板豆腐", "鮭魚", "地瓜", "糙米", "燕麥", "花椰菜", "香蕉", "鮮乳"]
PORTION_PRESETS = [50, 100, 150, 200]
WEEKDAYS = "一二三四五六日"


# --------------------------------------------------------------------------
# 共用格式
# --------------------------------------------------------------------------
def fmt(value, unit: str = "") -> str:
    """數值顯示：缺值為「—」，小於 10 留一位小數。"""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "—"
    text = f"{value:,.1f}" if abs(value) < 10 and value != int(value) else f"{value:,.0f}"
    return f"{text} {unit}".strip()


def search_input(id_: str, placeholder: str, value: str = "") -> html.Div:
    return html.Div(
        [icon("search", "search-icon"),
         dcc.Input(id=id_, type="search", placeholder=placeholder, value=value, debounce=False,
                   autoComplete="off", className="search-input")],
        className="search-bar",
    )


# --------------------------------------------------------------------------
# 10 營養資料庫
# --------------------------------------------------------------------------
def food_results(keyword: str | None, category: str | None) -> html.Div:
    keyword = (keyword or "").strip()
    if not keyword and not category:
        return html.P("輸入食物名稱，或選擇分類開始查詢。數值皆為每 100 克。", className="muted empty-hint")

    frame = search_foods(keyword, category or None)
    total = len(frame)
    if total == 0:
        return html.Div(
            [html.P(f"找不到「{keyword}」。", className="empty-hint"),
             html.P("可以試試其他名稱，或到「今日攝取」手動輸入。", className="muted")],
        )

    rows = [
        dcc.Link(
            [
                html.Div(
                    [html.Strong(row["name"]),
                     html.Span(row["category"] + (f"・{row['alias'][:24]}" if row["alias"] else ""), className="food-sub")],
                    className="food-main",
                ),
                html.Div(
                    [html.Strong(fmt(row["kcal"], "kcal")), html.Span(f"蛋白質 {fmt(row['protein_g'], 'g')}", className="food-sub")],
                    className="food-value",
                ),
            ],
            href=f"/food/{row['food_id']}",
            className="food-row",
        )
        for _, row in frame.head(SEARCH_LIMIT).iterrows()
    ]
    note = f"共 {total:,} 筆" + (f"，顯示前 {SEARCH_LIMIT} 筆，可輸入更精確的關鍵字" if total > SEARCH_LIMIT else "")
    return html.Div([html.P(note, className="muted result-count"), html.Div(rows, className="food-list")])


def food_database() -> html.Div:
    return html.Div(
        [
            search_input("food-search", "搜尋食物，例如：雞胸、地瓜"),
            html.Div(
                [html.Button(word, id={"type": "food-quick", "index": word}, className="quick-chip")
                 for word in QUICK_KEYWORDS],
                className="quick-row",
            ),
            dcc.RadioItems(
                id="food-category",
                options=[{"label": "全部", "value": ""}] + [{"label": c, "value": c} for c in food_categories()],
                value="",
                className="category-scroll", inputClassName="chip-input", labelClassName="chip-label",
            ),
            html.Div(food_results("", ""), id="food-results"),
            html.P("資料來源：衛生福利部食品藥物管理署「食品營養成分資料集」", className="source-note"),
        ],
        className="stack",
    )


# --------------------------------------------------------------------------
# 8.1 詳細營養含量
# --------------------------------------------------------------------------
def portion_panel(food: dict, grams) -> html.Div:
    """依份量換算後的營養數值（份量改變時由回呼更新）。"""
    try:
        grams = float(grams)
    except (TypeError, ValueError):
        grams = 0
    if grams <= 0 or grams > 5000:
        return html.P("請輸入 1–5000 公克的份量", className="text-error")

    values = nutrients_for_portion(food, grams)
    ratio = macro_energy_ratio(NutritionTarget(kcal=values["kcal"], protein_g=values["protein_g"],
                                               fat_g=values["fat_g"], carbs_g=values["carbs_g"], fiber_g=0))
    rows = [
        html.Div(
            [html.Span(label), html.Strong(fmt(values[key], unit)),
             html.Span(fmt(food.get(key), unit), className="muted")],
            className="nutrient-row",
        )
        for key, (label, unit, _kind) in NUTRIENT_RULES.items() if key != "kcal"
    ]
    macro_bar = html.Div(
        [html.Span(className=f"macro-seg macro-{key}", style={"width": f"{share * 100:.1f}%"})
         for key, share in ratio.items()],
        className="macro-bar",
    ) if ratio else None
    return html.Div(
        [
            html.Div([html.Span(fmt(values["kcal"]), className="portion-kcal"), html.Span(f" kcal／{fmt(grams)} 克")],
                     className="portion-hero"),
            macro_bar,
            html.Div([html.Span("蛋白質", className="legend legend-protein_g"),
                      html.Span("脂肪", className="legend legend-fat_g"),
                      html.Span("碳水", className="legend legend-carbs_g")], className="macro-legend") if ratio else None,
            html.Div(
                [html.Div([html.Span("營養素"), html.Span("此份量"), html.Span("每 100 克")], className="nutrient-row nutrient-head")]
                + rows,
                className="nutrient-table",
            ),
        ]
    )


def food_detail(food_id: str) -> html.Div:
    food = get_food(food_id)
    if food is None:
        return html.Section([html.H2("找不到這項食物"), dcc.Link("回到營養資料庫", href="/foods", className="btn")],
                            className="card")

    serving = food.get("serving_g")
    default_grams = round(serving) if serving and not math.isnan(serving) and serving > 0 else 100
    missing = missing_nutrients(food)
    return html.Div(
        [
            dcc.Store(id="food-id", data=food_id),
            html.Section(
                [
                    html.Div([html.Span(food["category"], className="chip")], className="chip-row"),
                    html.H2(food["name"], className="food-title"),
                    html.P(food["alias"], className="muted") if food["alias"] else None,
                    html.P(food["description"], className="field-hint") if food["description"] else None,
                    html.P(f"資料庫未提供：{'、'.join(missing)}（以 0 計算）", className="field-hint warn-text") if missing else None,
                ],
                className="card food-hero",
            ),
            html.Section(
                [
                    html.Label(
                        [html.Span("份量（公克）", className="field-label"),
                         dcc.Input(id="food-grams", type="number", value=default_grams, min=1, max=5000, step=1,
                                   className="text-input", debounce=False)],
                        className="field",
                    ),
                    html.Div([html.Button(f"{g} g", id={"type": "portion-quick", "index": g}, className="quick-chip")
                              for g in PORTION_PRESETS], className="quick-row"),
                    html.Div(portion_panel(food, default_grams), id="food-portion"),
                ],
                className="card stack",
            ),
            html.Section(
                [
                    html.Span("餐別", className="field-label"),
                    dcc.RadioItems(id="food-meal", options=MEALS, value=default_meal(),
                                   className="segmented segmented-4", inputClassName="segmented-input",
                                   labelClassName="segmented-label"),
                    html.Div(id="food-add-error", className="form-error", role="alert"),
                    html.Button("加入今日紀錄", id="food-add", className="btn btn-block"),
                ],
                className="card stack",
            ),
        ],
        className="stack",
    )


# --------------------------------------------------------------------------
# 8 今日攝取
# --------------------------------------------------------------------------
def kcal_ring(item: dict) -> html.Div:
    percent = item["percent"]
    consumed, goal = item["consumed"], item["target"]
    if consumed > goal:
        side = [html.Strong(f"超過 {fmt(consumed - goal)} kcal", className="text-error")]
    else:
        side = [html.Span("還可攝取"), html.Strong(f"{fmt(goal - consumed)} kcal")]
    return html.Div(
        [
            html.Div(
                html.Div([html.Strong(fmt(consumed)), html.Span(f"/ {fmt(goal)} kcal", className="muted")],
                         className="ring-center"),
                className=f"ring status-{item['status']}",
                style={"--pct": f"{min(percent, 100)}"},
                role="img", **{"aria-label": f"熱量已攝取 {percent}%"},
            ),
            html.Div(side + [html.Span(f"達成 {percent}%", className="muted")], className="ring-side"),
        ],
        className="ring-card card",
    )


def nutrient_bar(key: str, item: dict) -> html.Div:
    kind_note = {"limit": "上限", "minimum": "至少"}.get(item["kind"], "目標")
    return html.Div(
        [
            html.Div(
                [html.Span(item["label"]),
                 html.Span([html.Strong(fmt(item["consumed"])), f" / {fmt(item['target'], item['unit'])}",
                            html.Span(f"（{kind_note}）", className="muted")])],
                className="bar-label",
            ),
            html.Div(html.Div(className="bar-fill", style={"width": f"{min(item['percent'], 100)}%"}),
                     className=f"bar status-{item['status']} kind-{item['kind']}"),
        ],
        className="nutrient-bar",
    )


def warnings(summary: dict) -> html.Div | None:
    messages = []
    for item in summary.values():
        if item["status"] != "over":
            continue
        what = "每日上限" if item["kind"] == "limit" else "目標"
        messages.append(f"{item['label']}已超過{what}（{fmt(item['consumed'])} / {fmt(item['target'], item['unit'])}）")
    if not messages:
        return None
    return html.Div([icon("bell"), html.Ul([html.Li(m) for m in messages])], className="alert-card", role="alert")


def meal_sections(logs: list[dict]) -> html.Div:
    if not logs:
        return html.Div([html.P("今天還沒有紀錄", className="empty-hint"),
                         html.P("從營養資料庫加入食物，或手動輸入外食的營養標示。", className="muted")],
                        className="card empty-card")
    sections = []
    for meal in MEALS:
        items = [log for log in logs if log["meal"] == meal]
        if not items:
            continue
        sections.append(html.Section(
            [
                html.Div([html.H3(meal), html.Span(f"{fmt(sum(i['kcal'] for i in items))} kcal", className="muted")],
                         className="meal-head"),
                *[
                    html.Div(
                        [
                            html.Div([html.Strong(log["name"]),
                                      html.Span((f"{fmt(log['grams'])} g・" if log["grams"] else "手動輸入・")
                                                + f"蛋白質 {fmt(log['protein_g'], 'g')}", className="food-sub")],
                                     className="food-main"),
                            html.Strong(f"{fmt(log['kcal'])} kcal", className="log-kcal"),
                            html.Button(icon("trash"), id={"type": "log-delete", "index": log["id"]},
                                        className="icon-btn", title="刪除這筆紀錄"),
                        ],
                        className="log-row",
                    )
                    for log in items
                ],
            ],
            className="card meal-card",
        ))
    return html.Div(sections, className="stack")


def manual_form() -> html.Details:
    def number(id_, label, unit, required=False):
        return html.Label(
            [html.Span(f"{label}（{unit}）" + ("" if required else "・選填"), className="field-label"),
             dcc.Input(id=id_, type="number", min=0, step=0.1, className="text-input", placeholder="0")],
            className="field",
        )

    return html.Details(
        [
            html.Summary([icon("edit"), html.Span("手動輸入（找不到食物時）")]),
            html.Div(
                [
                    html.Label([html.Span("名稱", className="field-label"),
                                dcc.Input(id="manual-name", type="text", placeholder="例如：舒肥雞胸便當",
                                          className="text-input")], className="field"),
                    dcc.RadioItems(id="manual-meal", options=MEALS, value=default_meal(),
                                   className="segmented segmented-4", inputClassName="segmented-input",
                                   labelClassName="segmented-label"),
                    html.Div([number("manual-kcal", "熱量", "kcal", True), number("manual-protein", "蛋白質", "g")],
                             className="field-row"),
                    html.Div([number("manual-fat", "脂肪", "g"), number("manual-carbs", "碳水", "g")], className="field-row"),
                    html.Div([number("manual-sodium", "鈉", "mg"), number("manual-sugar", "糖", "g")], className="field-row"),
                    html.P("可參考包裝或店家菜單上的營養標示。", className="field-hint"),
                    html.Div(id="manual-error", className="form-error", role="alert"),
                    html.Button("加入紀錄", id="manual-submit", className="btn btn-block"),
                ],
                className="stack manual-body",
            ),
        ],
        className="card manual-card",
    )


def intake_body(user_id: int) -> html.Div:
    """今日攝取的主要內容；新增或刪除紀錄後整塊重新產生。"""
    target = get_current_target(user_id)
    if target is None:
        return html.Div([html.P("尚未設定營養目標"), dcc.Link("填寫基本資料", href="/onboarding/profile", className="btn")],
                        className="card")
    logs = list_logs(user_id)
    summary = summarize_intake(logs, target)
    day = today()
    return html.Div(
        [
            html.P(f"{day.month} 月 {day.day} 日（{WEEKDAYS[day.weekday()]}）", className="muted date-line"),
            kcal_ring(summary["kcal"]),
            warnings(summary),
            html.Section([nutrient_bar(key, item) for key, item in summary.items() if key != "kcal"],
                         className="card bars-card"),
            html.P("糖：資料庫為總糖量（含水果、牛奶的天然糖），與添加糖上限比較僅供參考。", className="field-hint"),
            html.Div([html.H3("今天吃了什麼"),
                      dcc.Link([icon("plus"), html.Span("從資料庫新增")], href="/foods", className="btn btn-small")],
                     className="section-head"),
            meal_sections(logs),
            manual_form(),
        ],
        className="stack",
    )


def render(page, params, ctx):
    if page.path == "/foods":
        return food_database()
    if page.path == "/food/<id>":
        return food_detail(params.get("id", ""))
    return html.Div(intake_body(ctx["user_id"]), id="intake-body")
