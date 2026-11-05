"""集中註冊各功能模組的 Dash 回呼。

navigation  頁面路由：依網址切換內容、標題列與導覽高亮
choice      選項按鈕組的點擊處理（所有頁面共用）
其餘模組依 Wireflow v2.1 的功能分區切分（互動功能待製作）：
  onboarding  1–3   歡迎、登入、註冊、忘記密碼、基本資料
  home        5, 12 首頁 Hub、登出
  search_map  6     地圖搜尋、附近店家、店家詳細資訊
  goals       7     營養目標、通知、打卡、成就
  intake      8, 10 今日攝取、餐點營養、營養資料庫
  social      9     交友系統：加好友、好友邀請、好友排名
  settings    11    個人設定、帳號綁定、邀請朋友
"""

from . import choice, goals, home, intake, navigation, onboarding, search_map, settings, social


def register_callbacks(app):
    for module in (navigation, choice, onboarding, home, search_map, goals, intake, social, settings):
        module.register_callbacks(app)
