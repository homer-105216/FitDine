"""營養資料庫、手動輸入、今日紀錄清單的回呼（Wireflow 8.1、10；F3.1）。"""

import json

from dash import ALL, Input, Output, State, ctx, no_update

from .. import auth
from ..components import choice_id
from ..data import get_food
from ..intake import MEALS, add_log, delete_log, log_items, list_logs
from ..nutrition import nutrients_for_portion
from ..pages.intake import food_results, portion_panel, today_logs
from .onboarding import error_list


def clicked_value():
    """pattern-matching 按鈕：只有真的被點擊（n_clicks > 0）才回傳觸發的 index。

    新按鈕出現在畫面上時也會觸發回呼（n_clicks 為 None），需排除。
    """
    if not ctx.triggered or not ctx.triggered[0].get("value"):
        return None
    triggered = ctx.triggered_id
    return triggered.get("index") if isinstance(triggered, dict) else None


def optional_number(value):
    """選填數字：空白回傳 0，負數或非數字回傳 None（表示錯誤）。"""
    if value in (None, ""):
        return 0.0
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number >= 0 else None


def register_callbacks(app):
    # ---------------- 10 營養資料庫 ----------------
    @app.callback(
        Output("food-results", "children"),
        Input("food-search", "value"),
        Input(choice_id("food-category"), "data"),
        prevent_initial_call=True,
    )
    def update_food_results(keyword, category):
        return food_results(keyword, category)

    @app.callback(
        Output("food-search", "value"),
        Input({"type": "food-quick", "index": ALL}, "n_clicks"),
        prevent_initial_call=True,
    )
    def quick_search(_clicks):
        keyword = clicked_value()
        return keyword if keyword is not None else no_update

    # ---------------- 8.1 詳細營養含量 ----------------
    @app.callback(
        Output("food-portion", "children"),
        Input("food-grams", "value"),
        State("food-id", "data"),
        prevent_initial_call=True,
    )
    def update_portion(grams, food_id):
        food = get_food(food_id)
        return portion_panel(food, grams) if food else no_update

    @app.callback(
        Output("food-grams", "value"),
        Input({"type": "portion-quick", "index": ALL}, "n_clicks"),
        prevent_initial_call=True,
    )
    def quick_portion(_clicks):
        grams = clicked_value()
        return grams if grams is not None else no_update

    @app.callback(
        Output("food-add-error", "children"),
        Output("url", "pathname", allow_duplicate=True),
        Input("food-add", "n_clicks"),
        State("food-id", "data"),
        State("food-grams", "value"),
        State(choice_id("food-meal"), "data"),
        prevent_initial_call=True,
    )
    def add_food(_clicks, food_id, grams, meal):
        user_id = auth.current_user_id()
        if user_id is None:
            return error_list(["登入已逾時，請重新登入"]), no_update
        food = get_food(food_id)
        try:
            grams = float(grams)
        except (TypeError, ValueError):
            grams = 0
        if food is None:
            return error_list(["找不到這項食物"]), no_update
        if not 0 < grams <= 5000:
            return error_list(["請輸入 1–5000 公克的份量"]), no_update
        if meal not in MEALS:
            return error_list(["請選擇餐別"]), no_update
        add_log(user_id, meal=meal, name=food["name"], nutrients=nutrients_for_portion(food, grams),
                source="food", food_id=food_id, grams=grams)
        return None, "/intake/done"

    # ---------------- 手動輸入（「其它」頁下方）----------------
    @app.callback(
        Output("url", "pathname", allow_duplicate=True),
        Output("manual-error", "children"),
        Input("manual-submit", "n_clicks"),
        State("manual-name", "value"),
        State(choice_id("manual-meal"), "data"),
        State("manual-kcal", "value"),
        State("manual-protein", "value"),
        State("manual-fat", "value"),
        State("manual-carbs", "value"),
        State("manual-sodium", "value"),
        State("manual-sugar", "value"),
        prevent_initial_call=True,
    )
    def add_manual(_clicks, name, meal, kcal, protein, fat, carbs, sodium, sugar):
        user_id = auth.current_user_id()
        if user_id is None:
            return no_update, error_list(["登入已逾時，請重新登入"])
        errors = []
        if not (name or "").strip():
            errors.append("請輸入名稱")
        if meal not in MEALS:
            errors.append("請選擇餐別")
        kcal_value = optional_number(kcal)
        if not kcal_value:
            errors.append("請輸入熱量")
        numbers = {key: optional_number(value) for key, value in
                   {"protein_g": protein, "fat_g": fat, "carbs_g": carbs, "sodium_mg": sodium, "sugar_g": sugar}.items()}
        if any(value is None for value in numbers.values()) or kcal_value is None:
            errors.append("營養數值請輸入 0 以上的數字")
        if errors:
            return no_update, error_list(errors)
        add_log(user_id, meal=meal, name=name, nutrients={"kcal": kcal_value, **numbers}, source="manual")
        return "/intake/done", None

    @app.callback(
        Output("intake-body", "children", allow_duplicate=True),
        Input({"type": "log-delete", "index": ALL}, "n_clicks"),
        prevent_initial_call=True,
    )
    def remove_log(_clicks):
        log_id = clicked_value()
        user_id = auth.current_user_id()
        if log_id is None or user_id is None:
            return no_update
        delete_log(user_id, int(log_id))
        details = today_logs(user_id)
        details.open = True
        return details

    # ---------------- 重新編輯一整餐：載入明細到草稿，存檔時取代原紀錄 ----------------
    @app.callback(
        Output("meal-draft", "data", allow_duplicate=True),
        Output("url", "pathname", allow_duplicate=True),
        Output("url", "search", allow_duplicate=True),
        Input({"type": "log-edit", "index": ALL}, "n_clicks"),
        prevent_initial_call=True,
    )
    def edit_log(_clicks):
        log_id = clicked_value()
        user_id = auth.current_user_id()
        if log_id is None or user_id is None:
            return no_update, no_update, no_update
        log = next((row for row in list_logs(user_id) if row["id"] == int(log_id)), None)
        if log is None:
            return no_update, no_update, no_update
        items = []
        for index, row in enumerate(log_items(log["id"]), start=1):
            items.append({"key": f"i{index}", "kind": "dish" if row["dish_id"] else "food",
                          "id": row["dish_id"] or row["food_id"], "group": row["grp"], "slot": row["slot"],
                          "portion": row["portion"], "overrides": json.loads(row["overrides"] or "{}")})
        route = log["source"] if log["source"] in {"bento", "other"} else "other"
        draft = {"route": route, "restaurant_id": log["restaurant_id"], "meal": log["meal"], "items": items,
                 "next": len(items) + 1, "editing": log["id"]}
        return draft, "/intake/portion", ""
