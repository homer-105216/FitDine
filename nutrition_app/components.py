"""可重用的介面元件：圖示、導覽列、標題列、頁面卡片。"""

from dash import dcc, html

from .config import APP_TITLE
from .routes import HUB_ITEMS, MODULES, NAV_ITEMS, Page

# 功能分區 → 導覽圖示檔名（assets/icons/*.svg）
MODULE_ICONS = {
    "home": "home",
    "map": "map",
    "intake": "intake",
    "goals": "goals",
    "social": "social",
    "settings": "settings",
    "onboarding": "user",
    "logout": "logout",
    "dev": "database",
}


def icon(name: str, class_name: str = "") -> html.Span:
    """以 CSS mask 顯示 assets/icons 下的單色 SVG，顏色跟隨文字色。"""
    return html.Span(className=f"icon icon-{name} {class_name}".strip(), **{"aria-hidden": "true"})


def nav_link(path: str, label: str, module: str, class_name: str, icon_name: str | None = None) -> dcc.Link:
    """導覽連結；目前所在分區的高亮由外框 class（section-*）以 CSS 控制。"""
    return dcc.Link(
        [icon(icon_name or MODULE_ICONS[module]), html.Span(label, className="nav-label")],
        href=path,
        className=f"{class_name} nav-{module}",
    )


def side_nav() -> html.Aside:
    """桌機（≥1024px）左側導覽欄。"""
    return html.Aside(
        [
            dcc.Link([icon("heart", "brand-icon"), html.Span(APP_TITLE)], href="/", className="brand"),
            html.Nav(
                [nav_link(path, label, module, "side-link") for path, label, module in NAV_ITEMS]
                + [html.Hr(className="side-divider"),
                   nav_link("/foods", "營養資料庫", "intake", "side-link side-link-sub", "database"),
                   nav_link("/settings", "使用者設定", "settings", "side-link")],
                **{"aria-label": "主要導覽"},
            ),
            html.Button([icon("download"), html.Span("安裝 App")], id="pwa-install", className="install-btn"),
        ],
        className="side-nav",
    )


def bottom_nav() -> html.Nav:
    """手機與平板的底部分頁列。"""
    return html.Nav(
        [nav_link(path, label, module, "tab-link") for path, label, module in NAV_ITEMS],
        className="bottom-nav",
        **{"aria-label": "主要導覽"},
    )


def top_bar() -> html.Header:
    """上方標題列：返回鍵、頁面標題、個人設定入口。內容由 navigation 回呼更新。"""
    return html.Header(
        [
            dcc.Link(icon("back"), id="top-back", href="/", className="top-back is-hidden", title="返回"),
            html.H1(APP_TITLE, id="top-title", className="top-title"),
            dcc.Link(icon("user"), href="/settings", className="top-avatar", title="使用者設定"),
        ],
        className="top-bar",
    )


def page_placeholder(page: Page, params: dict | None = None, ctx: dict | None = None) -> html.Section:
    """尚未製作的頁面：顯示 Wireflow 編號與所屬分區，方便對照。"""
    module_name, _ = MODULES[page.module]
    details = [html.Span(f"Wireflow {page.wf_id}", className="chip"), html.Span(module_name, className="chip chip-mod")]
    if params:
        details.append(html.Span("、".join(f"{k} = {v}" for k, v in params.items()), className="chip"))
    return html.Section(
        [
            html.Div(details, className="chip-row"),
            html.H2(page.title),
            html.P("此頁尚未製作。", className="muted"),
        ],
        className="card placeholder-card",
    )


def hub_tiles(badges: dict | None = None) -> html.Div:
    """首頁 Hub 的六個功能入口（Wireflow 5）；badges 為 {網址: 數字}，顯示在圖示右上角。"""
    icons = {"/notifications": "bell", "/foods": "database"}
    badges = badges or {}
    return html.Div(
        [
            dcc.Link(
                [html.Span([icon(icons.get(path, MODULE_ICONS[module])),
                            html.Span(str(badges[path]), className="badge") if badges.get(path) else None],
                           className="tile-icon"),
                 html.Span(label)],
                href=path,
                className=f"hub-tile mod-{module}",
            )
            for path, label, module in HUB_ITEMS
        ],
        className="hub-grid",
    )


def not_found(pathname: str) -> html.Section:
    return html.Section(
        [html.H2("找不到這個頁面"), html.P(pathname, className="muted"), dcc.Link("回到首頁", href="/", className="btn")],
        className="card placeholder-card",
    )
