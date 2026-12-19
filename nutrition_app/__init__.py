"""FitDine：健康餐查詢與營養管理。"""

from datetime import timedelta
from pathlib import Path

from dash import Dash

from .auth import load_secret_key
from .callbacks import register_callbacks
from .config import APP_TITLE, SESSION_DAYS
from .db import init_db
from .layout import build_layout
from .pwa import META_TAGS, register_pwa


def create_app():
    """建立應用程式：樣式目錄、登入 session、資料庫、PWA、頁面外框與回呼。"""
    app = Dash(
        __name__,
        title=APP_TITLE,
        assets_folder=str(Path(__file__).resolve().parent.parent / "assets"),
        assets_ignore=r"html5-qrcode\.min\.js",   # QR Code 掃描套件只在掃描頁才載入（見 assets/scanner.js）
        meta_tags=META_TAGS,
        update_title=None,  # 切換頁面時不要把分頁標題改成 "Updating..."
        suppress_callback_exceptions=True,
    )
    # 登入狀態：Flask session（簽章 cookie）
    app.server.secret_key = load_secret_key()
    app.server.config.update(
        PERMANENT_SESSION_LIFETIME=timedelta(days=SESSION_DAYS),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    init_db()
    register_pwa(app)
    app.layout = build_layout()
    register_callbacks(app)
    return app
