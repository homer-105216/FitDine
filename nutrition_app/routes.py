"""全站路由表：依 Wireflow v2.1 的畫面編號定義每一頁。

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


# 功能分區（Wireflow 的色塊）：名稱與代表色
MODULES = {
    "onboarding": ("帳號登入", "#3b82f6"),
    "home": ("首頁", "#14b8a6"),
    "map": ("地圖搜尋", "#0ea5e9"),
    "goals": ("營養目標 & 打卡", "#f59e0b"),
    "intake": ("營養紀錄 & 資料庫", "#22c55e"),
    "social": ("社交功能 & 病友社群", "#ec4899"),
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
    # 首頁 Home Hub
    Page("/", "5", "首頁", "home", None),
    # 地圖搜尋 Search Map
    Page("/map", "6", "地圖搜尋", "map", None),
    Page("/map/nearby", "6.1", "附近的健康餐店家", "map", "/map"),
    Page("/map/search", "6.2", "搜尋指定店家", "map", "/map"),
    Page("/restaurant/<id>", "6.1.1", "店家詳細資訊", "map", "/map/nearby"),
    # 營養目標 & 打卡 Goals & Gamification
    Page("/goals", "7", "營養目標", "goals", None),
    Page("/notifications", "7.1", "通知", "goals", "/goals"),
    Page("/goals/achieved", "7.1.1", "營養目標達成", "goals", "/notifications"),
    Page("/checkin", "7.2", "打卡小遊戲", "goals", "/goals"),
    Page("/achievements", "7.2.1", "成就與獎勵", "goals", "/checkin"),
    Page("/report", "7.2.2", "完整營養分析", "goals", "/achievements"),
    # 營養紀錄 & 資料庫 Nutrition & Database
    Page("/intake", "8", "今日攝取", "intake", None),
    Page("/food/<id>", "8.1", "詳細營養含量", "intake", "/intake"),
    Page("/foods", "10", "營養資料庫", "intake", None),
    # 社交功能 & 病友社群 Social
    Page("/social", "9", "社交", "social", None),
    Page("/social/ranking", "9.1", "好友排名", "social", "/social"),
    Page("/social/family", "9.2", "家人偵測", "social", "/social"),
    Page("/social/journal", "9.3", "使用者週記", "social", "/social"),
    Page("/community", "9.4", "病友社群", "social", "/social"),
    Page("/community/<id>", "9.4.1", "詳細聊天室", "social", "/community"),
    # 使用者設定 User Setting
    Page("/settings", "11", "使用者設定", "settings", None),
    Page("/settings/profile", "11.1", "個人設定", "settings", "/settings"),
    Page("/settings/accounts", "11.2", "帳號綁定", "settings", "/settings"),
    Page("/settings/invite", "11.3", "邀請朋友", "settings", "/settings"),
    # 登出
    Page("/logout", "12", "登出", "logout", None, "auth"),
    # 開發用
    Page("/dev/data", "dev", "資料檢查", "dev", "/settings"),
]

# 主要導覽：手機為底部導覽列，桌機為左側欄（順序相同）
NAV_ITEMS = [
    ("/", "首頁", "home"),
    ("/map", "地圖", "map"),
    ("/intake", "紀錄", "intake"),
    ("/goals", "目標", "goals"),
    ("/social", "社群", "social"),
]

# 首頁 Hub 的六個功能入口（Wireflow 5）
HUB_ITEMS = [
    ("/goals", "營養目標", "goals"),
    ("/map", "地圖搜尋", "map"),
    ("/foods", "營養資料庫", "intake"),
    ("/social", "社群", "social"),
    ("/notifications", "通知", "goals"),
    ("/settings", "個人設定", "settings"),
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
    if page.path == "/foods" or page.path.startswith("/food/"):
        return "/intake"
    if page.module in {"settings", "dev"}:
        return "/settings"
    for path, _, module in NAV_ITEMS:
        if module == page.module:
            return path
    return None
