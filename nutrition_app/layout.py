"""應用程式外框（App Shell）。

RWD 版面：
  - 手機 / 平板（< 1024px）：上方標題列 + 內容 + 底部分頁列，對應 Wireflow 的手機畫面
  - 桌機（≥ 1024px）：左側導覽欄 + 標題列 + 較寬內容區
登入流程頁（chrome="auth"）隱藏導覽，內容置中。
頁面內容由 callbacks/navigation.py 依網址與登入狀態填入 #page-content。
使用者資料存在伺服器端 SQLite，登入狀態存在 Flask session；定位結果與「這一餐」草稿存在瀏覽器（dcc.Store）。
"""

from dash import dcc, html

from .components import bottom_nav, side_nav, top_bar


def build_layout() -> html.Div:
    return html.Div(
        [
            # refresh=False：由回呼改網址時不重新載入整頁（登入後導向、未登入導回歡迎頁）
            dcc.Location(id="url", refresh=False),
            # 瀏覽器定位結果（只存在這個分頁，關閉即清除；不送到資料庫）
            dcc.Store(id="user-location", storage_type="session"),
            # 「這一餐」的草稿（紀錄流程各頁共用，見 meal_draft.py）；只存在這個分頁
            dcc.Store(id="meal-draft", storage_type="session"),
            side_nav(),
            html.Div(
                [top_bar(), html.Main(id="page-content", className="page")],
                className="app-body",
            ),
            bottom_nav(),
        ],
        id="app-shell",
        className="app-shell chrome-app",
    )
