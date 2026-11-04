"""依網址與登入狀態切換頁面內容、標題列與導覽高亮。

登入規則：
  - 未登入：只能看歡迎、登入、註冊、忘記密碼，其他頁導向 /welcome
  - 已登入但未填基本資料：導向 /onboarding/profile
  - 已登入：再進入登入／註冊頁時導回首頁
  - /logout：登出後導向 /welcome
"""

from dash import Input, Output, no_update

from .. import auth
from ..components import not_found
from ..config import APP_TITLE
from ..pages import render_page
from ..profiles import has_profile
from ..routes import match_route, nav_section

PUBLIC_PATHS = {"/welcome", "/login", "/signup", "/forgot-password"}
PROFILE_PATH = "/onboarding/profile"


def guard(path: str, user_id: int | None, profile_done: bool) -> str | None:
    """回傳應導向的網址；不需導向時回傳 None。"""
    page, _ = match_route(path)
    if page is None:
        return None
    if page.path == "/logout":
        return "/welcome"
    if user_id is None:
        return None if page.path in PUBLIC_PATHS else "/welcome"
    if page.path in PUBLIC_PATHS:
        return "/" if profile_done else PROFILE_PATH
    if not profile_done and page.path != PROFILE_PATH:
        return PROFILE_PATH
    return None


def render_route(pathname: str | None, user_id: int | None = None, profile_done: bool = False):
    """純函式（方便測試）。

    回傳 (內容, 標題, 返回網址, 返回鍵 class, 外框 class, 導向網址或 None)。
    """
    path = pathname or "/"
    redirect = guard(path, user_id, profile_done)
    if redirect:
        path = redirect

    page, params = match_route(path)
    if page is None:
        return not_found(path), APP_TITLE, "/", "top-back", "app-shell chrome-app", redirect

    section = (nav_section(page) or "").strip("/") or "home"
    shell_class = f"app-shell chrome-{page.chrome} section-{section} mod-{page.module}"
    # 基本資料頁在註冊流程中不提供返回
    back_class = "top-back" if page.parent else "top-back is-hidden"
    title = APP_TITLE if page.path == "/" else page.title
    content = render_page(page, params, {"user_id": user_id})
    return content, title, page.parent or "/", back_class, shell_class, redirect


def register_callbacks(app):
    @app.callback(
        Output("page-content", "children"),
        Output("top-title", "children"),
        Output("top-back", "href"),
        Output("top-back", "className"),
        Output("app-shell", "className"),
        Output("url", "pathname"),
        Input("url", "pathname"),
    )
    def update_page(pathname):
        if pathname == "/logout":
            auth.logout_user()
        user_id = auth.current_user_id()
        profile_done = has_profile(user_id) if user_id else False
        *outputs, redirect = render_route(pathname, user_id, profile_done)
        return (*outputs, redirect if redirect else no_update)
