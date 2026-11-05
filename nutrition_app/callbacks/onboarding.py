"""帳號登入流程的回呼：註冊、登入、忘記密碼、基本資料（Wireflow 1–3）。

登入成功後改變網址（url.pathname），由 navigation 回呼依登入狀態顯示對應頁面。
"""

from datetime import date

from dash import Input, Output, State, html, no_update

from .. import auth
from ..components import choice_id
from ..nutrition import UserProfile, calculate_daily_target, validate_profile
from ..pages.onboarding import target_result
from ..profiles import has_profile, save_profile, save_target


def error_list(errors: list[str]):
    return html.Ul([html.Li(message) for message in errors]) if errors else None


def to_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def register_callbacks(app):
    @app.callback(
        Output("signup-error", "children"),
        Output("url", "pathname", allow_duplicate=True),
        Input("signup-submit", "n_clicks"),
        Input("signup-confirm", "n_submit"),
        State("signup-email", "value"),
        State("signup-password", "value"),
        State("signup-confirm", "value"),
        prevent_initial_call=True,
    )
    def submit_signup(_clicks, _submit, email, password, confirm):
        user_id, errors = auth.register(email, password, confirm)
        if errors:
            return error_list(errors), no_update
        auth.login_user(user_id)
        return None, "/onboarding/profile"

    @app.callback(
        Output("login-error", "children"),
        Output("url", "pathname", allow_duplicate=True),
        Input("login-submit", "n_clicks"),
        Input("login-password", "n_submit"),
        State("login-email", "value"),
        State("login-password", "value"),
        prevent_initial_call=True,
    )
    def submit_login(_clicks, _submit, email, password):
        if not email or not password:
            return error_list(["請輸入電子郵件與密碼"]), no_update
        user_id = auth.authenticate(email, password)
        if user_id is None:
            return error_list(["電子郵件或密碼不正確"]), no_update
        auth.login_user(user_id)
        return None, "/" if has_profile(user_id) else "/onboarding/profile"

    @app.callback(
        Output("forgot-message", "children"),
        Input("forgot-submit", "n_clicks"),
        State("forgot-email", "value"),
        prevent_initial_call=True,
    )
    def submit_forgot(_clicks, email):
        if not auth.EMAIL_PATTERN.match(auth.normalize_email(email)):
            return html.Span("請輸入有效的電子郵件", className="text-error")
        # 展示版本尚未串接寄信服務；正式版應在此產生一次性重設連結並寄出。
        # 不論帳號是否存在都顯示相同訊息，避免被用來查詢哪些信箱已註冊。
        return "若此電子郵件已註冊，重設連結將寄到你的信箱。（展示版本：尚未串接寄信服務）"

    @app.callback(
        Output("profile-error", "children"),
        Output("profile-form", "style"),
        Output("profile-result", "children"),
        Input("profile-submit", "n_clicks"),
        State("profile-name", "value"),
        State(choice_id("profile-sex"), "data"),
        State("profile-birth", "date"),
        State("profile-height", "value"),
        State("profile-weight", "value"),
        State(choice_id("profile-activity"), "data"),
        State(choice_id("profile-goal"), "data"),
        State(choice_id("profile-health"), "data"),
        State("profile-mode", "data"),
        prevent_initial_call=True,
    )
    def submit_profile(_clicks, name, sex, birth, height, weight, activity, goal, health, mode):
        user_id = auth.current_user_id()
        if user_id is None:
            return error_list(["登入已逾時，請重新登入"]), no_update, no_update
        if not birth:
            return error_list(["請選擇生日"]), no_update, no_update

        profile = UserProfile(
            name=name or "",
            sex=sex or "",
            birth_date=date.fromisoformat(str(birth)[:10]),
            height_cm=to_float(height),
            weight_kg=to_float(weight),
            activity_level=activity or "",
            goal=goal or "",
            health_notes=health or [],
        )
        errors = validate_profile(profile)
        if errors:
            return error_list(errors), no_update, no_update

        target = calculate_daily_target(profile)
        save_profile(user_id, profile)
        save_target(user_id, target, source="auto")
        return None, {"display": "none"}, target_result(profile, target, mode or "onboarding")
