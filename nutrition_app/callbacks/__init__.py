"""集中註冊各功能模組的 Dash 回呼。

navigation  頁面路由：依網址切換內容、標題列與導覽高亮
choice      選項按鈕組的點擊處理（所有頁面共用）
其餘模組依功能分區切分：
  onboarding  1–3   歡迎、登入、註冊、忘記密碼、基本資料
  radar       F1    健康餐雷達、店家資訊
  stamps      F2    到店集點、兌換優惠、優惠券
  goals       7     營養目標、通知
  intake      10、8.1 營養資料庫、手動輸入、今日紀錄清單
  meal        F3、F4 便當、調整攝取狀況、成分面板、其它、AI 助手
  social      9     交友系統：加好友、好友邀請、好友排名
  settings    11    個人設定、帳號綁定、邀請朋友
"""

from . import choice, goals, intake, meal, navigation, onboarding, radar, settings, social, stamps


def register_callbacks(app):
    for module in (navigation, choice, onboarding, radar, stamps, goals, intake, meal, social, settings):
        module.register_callbacks(app)
