"""交友系統的回呼（Wireflow 9）：加好友、回覆／取消邀請、移除好友、複製好友代碼。"""

from dash import ALL, Input, Output, State, ctx, no_update

from .. import auth
from ..friends import cancel_request, remove_friend, respond_request, send_request
from ..pages.social import social_body

COPY_CODE_JS = """
function (n, code) {
    if (!n) { return window.dash_clientside.no_update; }
    if (!navigator.clipboard) { return "無法自動複製，請手動記下代碼"; }
    navigator.clipboard.writeText(code).then(
        function () { window.dash_clientside.set_props("friend-code-status", {children: "已複製好友代碼"}); },
        function () { window.dash_clientside.set_props("friend-code-status", {children: "複製失敗，請手動記下代碼"}); }
    );
    return "";
}
"""

ACTION_TYPES = ("friend-accept", "friend-decline", "friend-cancel", "friend-remove")


def register_callbacks(app):
    app.clientside_callback(
        COPY_CODE_JS,
        Output("friend-code-status", "children"),
        Input("friend-code-copy", "n_clicks"),
        State("friend-code", "data"),
        prevent_initial_call=True,
    )

    @app.callback(
        Output("social-body", "children", allow_duplicate=True),
        Input("friend-add", "n_clicks"),
        Input("friend-query", "n_submit"),
        State("friend-query", "value"),
        prevent_initial_call=True,
    )
    def add_friend(_clicks, _submit, query):
        user_id = auth.current_user_id()
        if user_id is None:
            return no_update
        if not (query or "").strip():
            return social_body(user_id, "請輸入朋友的好友代碼或 Email", error=True)
        ok, message = send_request(user_id, query)
        return social_body(user_id, message, error=not ok)

    @app.callback(
        Output("social-body", "children", allow_duplicate=True),
        *[Input({"type": action, "index": ALL}, "n_clicks") for action in ACTION_TYPES],
        prevent_initial_call=True,
    )
    def friend_action(*_clicks):
        # 新按鈕出現時也會觸發（n_clicks 為 0），只處理真的被點擊的
        if not ctx.triggered or not ctx.triggered[0].get("value"):
            return no_update
        triggered = ctx.triggered_id
        user_id = auth.current_user_id()
        if user_id is None or not isinstance(triggered, dict):
            return no_update
        action, target = triggered["type"], int(triggered["index"])
        if action == "friend-accept":
            ok, message = respond_request(user_id, target, True), "已成為好友"
        elif action == "friend-decline":
            ok, message = respond_request(user_id, target, False), "已婉拒邀請"
        elif action == "friend-cancel":
            ok, message = cancel_request(user_id, target), "已取消邀請"
        else:
            ok, message = remove_friend(user_id, target), "已移除好友"
        return social_body(user_id, message if ok else "這個邀請已失效，請重新整理", error=not ok)
