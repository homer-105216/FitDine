"""全站路由表：期末版依需求規格書（F1–F5）與 Wireflow v2.1 的畫面編號定義每一頁。

layout 只負責外框，navigation 回呼依網址從這裡找出要顯示的頁面。
新增或調整頁面時只需改這份表。
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Page:
    path: str            # 網址；<id> 代表動態參數
    wf_id: str           # Wireflow 畫面編號
    title: str           # 頁面標題（顯示在上方標題列）
    module: str          # 所屬功能分區（對應 callbacks/ 模組與主題色）
    parent: str | None   # 返回鍵要回到的頁面；None 表示第一層頁面
    chrome: str = "app"  # "app"：顯示導覽列；"auth"：登入流程全螢幕、不顯示導覽


# 功能分區：名稱與代表色
MODULES = {
    "onboarding": ("帳號登入", "#3b82f6"),
    "radar": ("健康餐雷達", "#0ea5e9"),
    "stamps": ("集點優惠", "#a855f7"),
    "goals": ("營養目標", "#f59e0b"),
    "intake": ("營養紀錄", "#22c55e"),
    "social": ("好友", "#ec4899"),
    "settings": ("使用者設定", "#64748b"),
    "logout": ("登出", "#ef4444"),
    "dev": ("開發工具", "#94a3b8"),
}

PAGES = [
    # 帳號登入 Onboarding
    Page("/welcome", "1", "歡迎", "onboarding", None, "auth"),
    Page("/login", "2", "登入", "onboarding", "/welcome", "auth"),
    Page("/forgot-password", "2.1", "忘記密碼", "onboarding", "/login", "auth"),
    Page("/signup", "2.2", "註冊", "onboarding", "/welcome", "auth"),
    Page("/onboarding/profile", "3", "基本資料", "onboarding", None, "auth"),
    # F1 健康餐雷達（登入後的第一個畫面）
    Page("/radar", "F1", "健康餐雷達", "radar", None),
    Page("/restaurant/<id>", "F1.1", "店家資訊", "radar", "/radar"),
    # F2 到店集點
    Page("/stamps", "F2", "集點優惠", "stamps", None),
    Page("/stamps/scan", "F2.1", "掃描店家 QR Code", "stamps", "/stamps"),
    Page("/stamps/claim", "F2.2", "到店集點", "stamps", "/stamps"),
    Page("/stamps/coupon/<id>", "F2.3", "優惠券", "stamps", "/stamps"),
    # 營養目標
    Page("/goals", "7", "營養目標", "goals", None),
    Page("/notifications", "7.1", "通知", "goals", "/goals"),
    Page("/goals/achieved", "7.1.1", "營養目標達成", "goals", "/notifications"),
    # F3、F4 營養紀錄
    Page("/intake", "F3.1", "記錄這一餐", "intake", None),
    Page("/intake/bento", "F3.2", "篩選便當菜色", "intake", "/intake"),
    Page("/intake/other", "F4.2", "其它", "intake", "/intake"),
    Page("/intake/ai", "F4.3", "AI 助手", "intake", "/intake/other"),
    Page("/intake/portion", "F3.3", "調整攝取狀況", "intake", "/intake"),
    Page("/intake/done", "F3.4", "紀錄完成", "intake", "/intake"),
    Page("/food/<id>", "8.1", "詳細營養含量", "intake", "/foods"),
    Page("/foods", "10", "營養資料庫", "intake", "/intake"),
    # 社交功能：交友系統
    Page("/social", "9", "好友", "social", None),
    Page("/social/ranking", "9.1", "好友排名", "social", "/social"),
    # 使用者設定
    Page("/settings", "11", "使用者設定", "settings", None),
    Page("/settings/profile", "11.1", "個人設定", "settings", "/settings"),
    Page("/settings/accounts", "11.2", "帳號與安全", "settings", "/settings"),
    Page("/settings/invite", "11.3", "邀請朋友", "settings", "/settings"),
    # 登出
    Page("/logout", "12", "登出", "logout", None, "auth"),
    # 開發用
    Page("/dev/data", "dev", "資料檢查", "dev", "/settings"),
    Page("/dev/qrcodes", "dev", "店家 QR Code", "dev", "/settings"),
]

# 舊網址 → 新網址（期中版的頁面）
LEGACY_REDIRECTS = {
    "/": "/radar",
    "/map": "/radar",
    "/map/nearby": "/radar",
    "/map/search": "/radar",
    "/checkin": "/stamps",
    "/achievements": "/stamps",
    "/report": "/goals",
}

# 主要導覽：手機為底部導覽列，桌機為左側欄（順序相同）
NAV_ITEMS = [
    ("/radar", "雷達", "radar"),
    ("/intake", "紀錄", "intake"),
    ("/stamps", "集點", "stamps"),
    ("/goals", "目標", "goals"),
    ("/social", "好友", "social"),
]


def match_route(pathname: str | None) -> tuple[Page | None, dict]:
    """依網址找出頁面與動態參數；找不到時回傳 (None, {})。"""
    path = (pathname or "/").rstrip("/") or "/"
    parts = path.strip("/").split("/") if path != "/" else []
    for page in PAGES:
        pattern = page.path.strip("/").split("/") if page.path != "/" else []
        if len(pattern) != len(parts):
            continue
        params = {}
        for expected, actual in zip(pattern, parts):
            if expected.startswith("<") and expected.endswith(">"):
                params[expected[1:-1]] = actual
            elif expected != actual:
                break
        else:
            return page, params
    return None, {}


def nav_section(page: Page | None) -> str | None:
    """回傳目前頁面在主要導覽中應該亮起的項目。"""
    if page is None:
        return None
    if page.module in {"settings", "dev"}:
        return "/settings"
    for path, _, module in NAV_ITEMS:
        if module == page.module:
            return path
    return None
