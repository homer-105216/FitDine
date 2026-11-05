"""使用者設定（Wireflow 11 設定、11.1 個人設定、11.2 帳號綁定、11.3 邀請朋友）與登出（12）。

登出：連結到 /logout，由 navigation 回呼清除登入狀態後導回歡迎頁。
互動邏輯在 callbacks/settings.py。
"""

from urllib.parse import quote

from dash import dcc, html
from flask import request

from .. import auth
from ..components import icon
from ..config import APP_TITLE
from ..nutrition import GOALS
from ..profiles import get_current_target, get_profile
from .onboarding import field, profile_form, text_input

DATA_SOURCES = [
    ("食品營養成分資料集", "衛生福利部食品藥物管理署", "https://data.gov.tw/dataset/8543"),
    ("輔導推動健康餐飲店", "臺南市政府衛生局", "https://data.gov.tw/dataset/101530"),
    ("餐飲－觀光資訊資料庫", "交通部觀光署", "https://data.gov.tw/dataset/7779"),
    ("健康餐盒店家（自行整理）", "愛食記、蕃新聞等網路資料", None),
    ("地圖圖資", "OpenStreetMap", "https://www.openstreetmap.org/copyright"),
]


def menu_item(href: str, icon_name: str, label: str, note: str | None = None) -> dcc.Link:
    return dcc.Link(
        [html.Span(icon(icon_name), className="menu-icon"),
         html.Span(label, className="menu-label"),
         html.Span(note, className="muted small") if note else None,
         html.Span("›", className="menu-arrow")],
        href=href,
        className="menu-row",
    )


# --------------------------------------------------------------------------
# 11 使用者設定
# --------------------------------------------------------------------------
def settings_home(user_id: int) -> html.Div:
    profile = get_profile(user_id)
    target = get_current_target(user_id)
    name = profile.name if profile else "使用者"
    summary = f"{GOALS[profile.goal][0]}・每日 {target.kcal:,.0f} kcal" if profile and target else ""
    return html.Div(
        [
            html.Section(
                [
                    html.Span(name[:1], className="avatar"),
                    html.Div([html.H2(name), html.Span(auth.get_email(user_id), className="muted small"),
                              html.Span(summary, className="chip") if summary else None],
                             className="profile-text"),
                ],
                className="card profile-card",
            ),
            html.Section(
                [html.H3("帳號", className="menu-title"),
                 menu_item("/settings/profile", "user", "個人設定", "身體資料、目標"),
                 menu_item("/settings/accounts", "settings", "帳號與安全", "密碼、帳號綁定"),
                 menu_item("/social", "social", "好友", "好友代碼、邀請"),
                 menu_item("/settings/invite", "social", "邀請朋友使用")],
                className="card menu-card",
            ),
            html.Section(
                [html.H3("健康", className="menu-title"),
                 menu_item("/goals", "goals", "營養目標"),
                 menu_item("/notifications", "bell", "通知"),
                 menu_item("/foods", "database", "營養資料庫")],
                className="card menu-card",
            ),
            html.Details(
                [
                    html.Summary([icon("intake"), html.Span("資料來源與使用說明")]),
                    html.Div(
                        [
                            html.Ul([
                                html.Li([html.A(title, href=url, target="_blank", rel="noopener", className="link")
                                         if url else html.Strong(title), f"｜{provider}"])
                                for title, provider, url in DATA_SOURCES
                            ], className="source-list"),
                            html.P("營養建議值依 Mifflin-St Jeor 公式與國人膳食營養素參考攝取量計算，僅供參考，"
                                   "不取代醫師或營養師的專業建議。外食營養多為估算或店家公開資訊，可能與實際有落差。",
                                   className="field-hint"),
                            dcc.Link("開發工具：資料檢查", href="/dev/data", className="link small"),
                        ],
                        className="stack-tight manual-body",
                    ),
                ],
                className="card manual-card",
            ),
            dcc.Link([icon("logout"), html.Span("登出")], href="/logout", className="btn btn-block btn-danger"),
            html.P(f"{APP_TITLE}・商管軟體設計期中專案", className="source-note"),
        ],
        className="stack",
    )


# --------------------------------------------------------------------------
# 11.2 帳號與安全
# --------------------------------------------------------------------------
def accounts_page(user_id: int) -> html.Div:
    return html.Div(
        [
            html.Section(
                [html.H3("登入帳號"),
                 html.Div([html.Span("電子郵件", className="muted"), html.Span(auth.get_email(user_id))],
                          className="info-row"),
                 html.Div([html.Span("加入日期", className="muted"), html.Span(auth.get_created_date(user_id))],
                          className="info-row")],
                className="card stack-tight",
            ),
            html.Section(
                [
                    html.H3("修改密碼"),
                    field("目前的密碼", text_input("password-current", "", "password", "current-password")),
                    field("新密碼", text_input("password-new", "至少 8 個字元，含英文與數字", "password", "new-password")),
                    field("確認新密碼", text_input("password-confirm", "再輸入一次新密碼", "password", "new-password")),
                    html.Div(id="password-error", className="form-error", role="alert"),
                    html.Div(id="password-message", className="form-message", role="status"),
                    html.Button("更新密碼", id="password-submit", className="btn btn-block"),
                ],
                className="card stack",
            ),
            html.Section(
                [
                    html.H3("帳號綁定"),
                    *[
                        html.Div([html.Span(name, className="bind-name"),
                                  html.Button("尚未開放", disabled=True, className="btn btn-small btn-outline")],
                                 className="bind-row")
                        for name in ("Google", "Apple")
                    ],
                    html.P("綁定後可用第三方帳號快速登入；展示版本尚未串接。", className="field-hint"),
                ],
                className="card stack-tight",
            ),
        ],
        className="stack",
    )


# --------------------------------------------------------------------------
# 11.3 邀請朋友
# --------------------------------------------------------------------------
def invite_page(user_id: int) -> html.Div:
    url = request.host_url if request else "/"
    profile = get_profile(user_id)
    text = f"{profile.name if profile else '我'}邀請你一起使用「{APP_TITLE}」，找健康餐、記錄飲食、互相督促！"
    return html.Div(
        [
            html.Section(
                [
                    html.Span(icon("social"), className="celebrate-icon invite-icon"),
                    html.H2("邀請朋友一起健康飲食"),
                    html.P("和朋友互相督促，比一個人更容易持續。", className="muted"),
                    dcc.Input(id="invite-link", value=url, readOnly=True, className="text-input invite-link"),
                    html.Div(
                        [html.Button([icon("copy"), html.Span("複製連結")], id="invite-copy", className="btn"),
                         html.Button([icon("social"), html.Span("分享")], id="invite-share", className="btn btn-outline")],
                        className="button-row",
                    ),
                    html.Div(
                        [html.A("LINE", href="https://social-plus.line.me/lineit/share?url=" + quote(url),
                                target="_blank", rel="noopener", className="btn btn-small btn-outline"),
                         html.A("Email", href=f"mailto:?subject={quote(APP_TITLE)}&body={quote(text + ' ' + url)}",
                                className="btn btn-small btn-outline")],
                        className="button-row",
                    ),
                    html.P(id="invite-status", className="muted small", role="status"),
                    dcc.Store(id="invite-text", data=text),
                ],
                className="card celebrate invite-card",
            ),
            html.P("提醒：目前網站在本機（localhost）執行時，朋友無法從其他裝置開啟這個連結；部署到網路後即可使用。",
                   className="field-hint") if "127.0.0.1" in url or "localhost" in url else None,
        ],
        className="stack",
    )


def render(page, params, ctx):
    user_id = ctx["user_id"]
    if page.path == "/settings/profile":
        return profile_form(user_id, mode="settings")
    if page.path == "/settings/accounts":
        return accounts_page(user_id)
    if page.path == "/settings/invite":
        return invite_page(user_id)
    return settings_home(user_id)
