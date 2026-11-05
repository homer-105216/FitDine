"""各頁面的內容。

每個功能分區一個模組，提供 render(page, params, ctx) 回傳該頁內容：
  page    routes.Page（網址、Wireflow 編號、標題…）
  params  網址中的動態參數，例如 /restaurant/<id> 的 {"id": ...}
  ctx     目前使用者資訊，例如 {"user_id": 1}
navigation 回呼依路由表（routes.py）呼叫對應模組；尚未製作的分區回傳占位卡片。
互動行為（按鈕、表單）放在 callbacks/ 對應模組。
"""

from ..components import page_placeholder
from . import dev, goals, home, intake, onboarding, search_map, settings, social

# module 名稱 → render 函式；未列出的分區使用占位頁
RENDERERS = {
    "onboarding": onboarding.render,
    "home": home.render,
    "intake": intake.render,
    "goals": goals.render,
    "map": search_map.render,
    "settings": settings.render,
    "social": social.render,
    "dev": dev.render,
}


def render_page(page, params, ctx=None):
    renderer = RENDERERS.get(page.module, page_placeholder)
    return renderer(page, params, ctx or {})
