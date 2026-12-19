"""F2 到店集點的回呼：掃描器、輸入店家代碼、兌換優惠、優惠券核銷。"""

from dash import ALL, Input, Output, State, no_update

from .. import auth
from ..stamps import get_reward, parse_short_code, points_balance, redeem, use_coupon
from ..pages.stamps import coupon_body, redeem_content
from .intake import clicked_value
from .onboarding import error_list

MODAL_OPEN, MODAL_CLOSED = "modal is-open", "modal"


def register_callbacks(app):
    # 進入掃描頁時開啟相機；離開掃描頁時關閉相機
    app.clientside_callback(
        "function (start) { if (window.fitdineScanner) { window.fitdineScanner.start(); } "
        "return window.dash_clientside.no_update; }",
        Output("scan-status", "title"),
        Input("scan-start", "data"),
    )
    app.clientside_callback(
        "function (path) { if (path !== '/stamps/scan' && window.fitdineScanner) { window.fitdineScanner.stop(); } "
        "return window.dash_clientside.no_update; }",
        Output("url", "hash"),
        Input("url", "pathname"),
    )

    @app.callback(
        Output("url", "pathname", allow_duplicate=True),
        Output("url", "search", allow_duplicate=True),
        Output("stamp-code-error", "children"),
        Input("stamp-code-submit", "n_clicks"),
        State("stamp-code", "value"),
        prevent_initial_call=True,
    )
    def submit_code(n, code):
        if not n:
            return no_update, no_update, no_update
        parsed = parse_short_code(code or "")
        if parsed is None:
            return no_update, no_update, error_list(["店家代碼不正確，請確認後再輸入（例如 KH001-A1B2C3）"])
        restaurant_id, token = parsed
        return "/stamps/claim", f"?r={restaurant_id}&t={token}", None

    @app.callback(
        Output("redeem-modal", "children"),
        Output("redeem-modal", "className"),
        Output("redeem-id", "data"),
        Input({"type": "redeem", "index": ALL}, "n_clicks"),
        prevent_initial_call=True,
    )
    def ask_redeem(_clicks):
        reward_id = clicked_value()
        user_id = auth.current_user_id()
        reward = get_reward(reward_id) if reward_id else None
        if reward is None or user_id is None:
            return no_update, no_update, no_update
        return redeem_content(reward, points_balance(user_id)), MODAL_OPEN, reward_id

    @app.callback(
        Output("redeem-modal", "className", allow_duplicate=True),
        Input("redeem-cancel", "n_clicks"),
        prevent_initial_call=True,
    )
    def cancel_redeem(n):
        return MODAL_CLOSED if n else no_update

    @app.callback(
        Output("url", "pathname", allow_duplicate=True),
        Output("redeem-error", "children"),
        Input("redeem-confirm", "n_clicks"),
        State("redeem-id", "data"),
        prevent_initial_call=True,
    )
    def confirm_redeem(n, reward_id):
        if not n:
            return no_update, no_update
        user_id = auth.current_user_id()
        if user_id is None:
            return no_update, error_list(["登入已逾時，請重新登入"])
        try:
            coupon_id = redeem(user_id, reward_id)
        except ValueError as error:
            return no_update, error_list([str(error)])
        return f"/stamps/coupon/{coupon_id}", None

    @app.callback(
        Output("coupon-confirm-wrap", "className"),
        Input("coupon-use", "n_clicks"),
        prevent_initial_call=True,
    )
    def ask_use(n):
        return "card stack-tight" if n else no_update

    @app.callback(
        Output("coupon-body", "children"),
        Input("coupon-confirm", "n_clicks"),
        State("coupon-id", "data"),
        prevent_initial_call=True,
    )
    def confirm_use(n, coupon_id):
        user_id = auth.current_user_id()
        if not n or user_id is None:
            return no_update
        use_coupon(user_id, int(coupon_id))
        return coupon_body(user_id, int(coupon_id))
