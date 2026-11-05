"""使用者設定的回呼（Wireflow 11.2 修改密碼、11.3 邀請朋友）。

個人設定（11.1）共用基本資料表單，儲存由 callbacks/onboarding.py 的 submit_profile 處理。
"""

from dash import Input, Output, State, no_update

from .. import auth
from .onboarding import error_list

# 複製連結：使用瀏覽器剪貼簿 API（需在 localhost 或 HTTPS 下）
COPY_JS = """
function (n, link) {
    if (!n) { return window.dash_clientside.no_update; }
    if (!navigator.clipboard) { return "無法自動複製，請手動選取上方連結"; }
    navigator.clipboard.writeText(link).then(
        function () { window.dash_clientside.set_props("invite-status", {children: "已複製連結"}); },
        function () { window.dash_clientside.set_props("invite-status", {children: "複製失敗，請手動選取上方連結"}); }
    );
    return "複製中…";
}
"""

# 分享：手機與支援的瀏覽器會開啟系統分享選單（Web Share API）
SHARE_JS = """
function (n, link, text) {
    if (!n) { return window.dash_clientside.no_update; }
    if (!navigator.share) { return "這個瀏覽器不支援直接分享，請改用複製連結、LINE 或 Email"; }
    navigator.share({title: document.title, text: text, url: link}).catch(function () {});
    return "";
}
"""


def register_callbacks(app):
    app.clientside_callback(
        COPY_JS,
        Output("invite-status", "children", allow_duplicate=True),
        Input("invite-copy", "n_clicks"),
        State("invite-link", "value"),
        prevent_initial_call=True,
    )
    app.clientside_callback(
        SHARE_JS,
        Output("invite-status", "children", allow_duplicate=True),
        Input("invite-share", "n_clicks"),
        State("invite-link", "value"),
        State("invite-text", "data"),
        prevent_initial_call=True,
    )

    @app.callback(
        Output("password-error", "children"),
        Output("password-message", "children"),
        Output("password-current", "value"),
        Output("password-new", "value"),
        Output("password-confirm", "value"),
        Input("password-submit", "n_clicks"),
        State("password-current", "value"),
        State("password-new", "value"),
        State("password-confirm", "value"),
        prevent_initial_call=True,
    )
    def submit_password(_clicks, current, new, confirm):
        user_id = auth.current_user_id()
        if user_id is None:
            return error_list(["登入已逾時，請重新登入"]), None, no_update, no_update, no_update
        errors = auth.change_password(user_id, current, new, confirm)
        if errors:
            return error_list(errors), None, no_update, no_update, no_update
        return None, "密碼已更新，下次登入請使用新密碼。", "", "", ""
