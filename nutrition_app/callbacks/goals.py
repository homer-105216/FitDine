"""營養目標的回呼（Wireflow 7）：自訂目標、恢復系統建議、更新體重重新計算。"""

from dash import Input, Output, State, no_update

from .. import auth
from ..nutrition import NUTRIENT_RULES, NutritionTarget, calculate_daily_target
from ..pages.goals import TARGET_LIMITS, goals_body
from ..profiles import get_profile, save_target, update_weight
from .onboarding import error_list

TARGET_KEYS = list(TARGET_LIMITS)


def register_callbacks(app):
    @app.callback(
        Output("goals-body", "children", allow_duplicate=True),
        Output("goal-error", "children"),
        Input("goal-save", "n_clicks"),
        *[State(f"goal-{key}", "value") for key in TARGET_KEYS],
        prevent_initial_call=True,
    )
    def save_manual_target(_clicks, *values):
        user_id = auth.current_user_id()
        if user_id is None:
            return no_update, error_list(["登入已逾時，請重新登入"])
        errors, numbers = [], {}
        for key, value in zip(TARGET_KEYS, values):
            low, high = TARGET_LIMITS[key]
            label, unit, _kind = NUTRIENT_RULES[key]
            try:
                number = float(value)
            except (TypeError, ValueError):
                number = None
            if number is None or not low <= number <= high:
                errors.append(f"{label}請輸入 {low:,}–{high:,} {unit}")
            else:
                numbers[key] = round(number)
        if errors:
            return no_update, error_list(errors)

        macro_kcal = numbers["protein_g"] * 4 + numbers["fat_g"] * 9 + numbers["carbs_g"] * 4
        save_target(user_id, NutritionTarget(**numbers), source="manual")
        message = "已儲存自訂目標。"
        if abs(macro_kcal - numbers["kcal"]) > numbers["kcal"] * 0.15:
            message += f"提醒：三大營養素合計約 {macro_kcal:,.0f} kcal，與熱量目標相差較多。"
        return goals_body(user_id, message), None

    @app.callback(
        Output("goals-body", "children", allow_duplicate=True),
        Input("goal-reset", "n_clicks"),
        prevent_initial_call=True,
    )
    def reset_target(_clicks):
        user_id = auth.current_user_id()
        profile = get_profile(user_id) if user_id else None
        if profile is None:
            return no_update
        save_target(user_id, calculate_daily_target(profile), source="auto")
        return goals_body(user_id, "已恢復系統建議值。")

    @app.callback(
        Output("goals-body", "children", allow_duplicate=True),
        Output("weight-error", "children"),
        Input("weight-save", "n_clicks"),
        State("weight-input", "value"),
        prevent_initial_call=True,
    )
    def save_weight(_clicks, weight):
        user_id = auth.current_user_id()
        if user_id is None:
            return no_update, error_list(["登入已逾時，請重新登入"])
        try:
            weight = float(weight)
        except (TypeError, ValueError):
            weight = 0
        if not 30 <= weight <= 300:
            return no_update, error_list(["體重請輸入 30–300 公斤"])
        old = get_profile(user_id)
        profile = update_weight(user_id, round(weight, 1))
        target = calculate_daily_target(profile)
        save_target(user_id, target, source="auto")
        change = profile.weight_kg - old.weight_kg
        trend = f"（{'+' if change >= 0 else ''}{change:.1f} kg）" if change else ""
        return goals_body(user_id, f"體重已更新為 {profile.weight_kg:.1f} kg{trend}，每日熱量目標調整為 {target.kcal:,.0f} kcal。"), None
