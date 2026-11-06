"""PWA（Progressive Web App）設定。

- /manifest.webmanifest：App 名稱、圖示、主題色，讓瀏覽器可「安裝到主畫面」
- /sw.js：Service Worker，快取 App 外框與靜態檔，離線時仍能開啟
- /offline.html：完全離線且沒有快取時的備用頁

sw.js 必須放在網站根目錄（而非 /assets/）才能控制整個網站，
且 Dash 會自動載入 assets/ 內所有 .js，因此 PWA 檔案放在專案根目錄的 pwa/，
由這裡以 Flask 路由提供。
"""

from pathlib import Path

from flask import send_from_directory

from .config import APP_TITLE, THEME_COLOR

PWA_DIR = Path(__file__).resolve().parent.parent / "pwa"

META_TAGS = [
    {"name": "viewport", "content": "width=device-width, initial-scale=1, viewport-fit=cover"},
    {"name": "theme-color", "content": THEME_COLOR},
    {"name": "description", "content": "FitDine：查詢附近健康餐、記錄飲食並掌握每日營養攝取"},
    # iOS Safari 加入主畫面後以全螢幕 App 方式開啟
    {"name": "apple-mobile-web-app-capable", "content": "yes"},
    {"name": "mobile-web-app-capable", "content": "yes"},
    {"name": "apple-mobile-web-app-status-bar-style", "content": "default"},
    {"name": "apple-mobile-web-app-title", "content": APP_TITLE},
]

INDEX_STRING = """<!DOCTYPE html>
<html lang="zh-Hant-TW">
    <head>
        {%metas%}
        <title>{%title%}</title>
        <link rel="manifest" href="/manifest.webmanifest">
        <link rel="icon" type="image/png" sizes="192x192" href="/assets/icons/icon-192.png">
        <link rel="apple-touch-icon" href="/assets/icons/apple-touch-icon.png">
        {%favicon%}
        {%css%}
    </head>
    <body>
        {%app_entry%}
        <footer>
            {%config%}
            {%scripts%}
            {%renderer%}
        </footer>
        <noscript>本網站需要啟用 JavaScript。</noscript>
    </body>
</html>"""


def register_pwa(app):
    """在 Dash 背後的 Flask 伺服器加入 PWA 需要的路由與 HTML 標頭。"""
    app.index_string = INDEX_STRING
    server = app.server

    @server.route("/manifest.webmanifest")
    def pwa_manifest():
        response = send_from_directory(PWA_DIR, "manifest.webmanifest", mimetype="application/manifest+json")
        response.headers["Cache-Control"] = "no-cache"
        return response

    @server.route("/sw.js")
    def pwa_service_worker():
        response = send_from_directory(PWA_DIR, "sw.js", mimetype="application/javascript")
        # 瀏覽器每次都檢查 sw.js 是否更新，更新後才會換新版快取
        response.headers["Cache-Control"] = "no-cache"
        response.headers["Service-Worker-Allowed"] = "/"
        return response

    @server.route("/offline.html")
    def pwa_offline():
        return send_from_directory(PWA_DIR, "offline.html", mimetype="text/html")
