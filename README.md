# 健康營養管理系統（Health & Nutrition App）

商管軟體設計 期中報告。以 Dash 開發，專案架構參考 `BMSD_dash_demo`。

> 目前進度：專案架構、資料讀取、App 外框（RWD）、PWA、登入註冊、營養目標計算、營養資料庫與飲食紀錄、營養目標與通知、地圖搜尋、使用者設定與登出、交友系統完成；打卡成就（7.2）目前顯示占位卡片。
> 開發用資料檢查頁：`/dev/data`

## 啟動方式（Anaconda）

在 Anaconda Prompt 切到本資料夾後：

```powershell
# 第一次：建立環境（或在已安裝 Dash 的既有環境執行 pip install -r requirements.txt）
conda env create -f environment.yml
conda activate nutrition-app

# 第一次執行（或更新營養原始資料後）：產生食材營養寬表
python scripts/build_food_table.py

# 啟動 Dash 開發伺服器
python app.py
```

啟動後開啟 `http://127.0.0.1:8050`。

## RWD 與 PWA

**RWD（mobile-first）**：網站以 Wireflow 的手機 App 畫面為基準，依螢幕寬度切換版面。

| 寬度 | 版面 |
| --- | --- |
| < 768px 手機 | 上方標題列（返回鍵／標題／個人設定）＋ 底部分頁列 |
| 768–1023px 平板 | 同手機，內容加寬、首頁功能入口改三欄 |
| ≥ 1024px 桌機 | 左側導覽欄取代底部分頁列 |

登入流程頁（Wireflow 1–3、12）不顯示導覽列。

**PWA**：可「安裝到主畫面」並以 App 模式開啟，離線時仍能開啟外框。

- `pwa/manifest.webmanifest`：名稱、圖示、主題色、捷徑
- `pwa/sw.js`：Service Worker 快取策略（修改後請把 `CACHE_VERSION` 加 1）
- `pwa/offline.html`：離線備用頁
- `assets/pwa.js`：註冊 Service Worker、桌機側欄「安裝 App」按鈕
- 安裝測試：Chrome／Edge 開啟網站 → 網址列右側的安裝圖示；手機需透過 HTTPS（`localhost` 除外）才能安裝

## 登入註冊與營養目標

- 流程：歡迎 → 註冊（電子郵件＋密碼）→ 基本資料（身體資料、活動量、目標、健康狀況）→ 顯示每日營養建議 → 首頁
- 未登入只能進入歡迎／登入／註冊／忘記密碼；已登入但未填基本資料會被導向基本資料頁
- 使用者資料存在 `instance/app.db`（SQLite，第一次啟動自動建立）；密碼以 scrypt 雜湊儲存
- 登入狀態存在 Flask session，簽章金鑰存在 `instance/secret_key`（或環境變數 `NUTRITION_APP_SECRET`）
- 忘記密碼目前只顯示提示訊息，尚未串接寄信服務
- 營養目標計算與參考依據寫在 `nutrition_app/nutrition.py` 檔案開頭

## 營養資料庫與飲食紀錄（Wireflow 10、8.1、8）

- `/foods`：以名稱、俗名、英文名搜尋食材，可依分類篩選；排序優先「完全符合 → 原型食物 → 平均值樣品」
- `/food/<id>`：輸入份量即時換算營養（預設為資料庫的每單位重，例如雞蛋 54 g），選擇餐別後加入今日紀錄
- `/intake`：熱量環形圖、各營養素進度（目標／至少／上限）、超標提醒、依餐別列出紀錄（可刪除），以及手動輸入
- 紀錄存在 `intake_logs` 資料表，營養數值在新增當下換算後儲存
- 資料限制：糖為「總糖量」（含天然糖），與添加糖上限比較僅供參考；資料庫缺值的營養素以 0 計算並在頁面提示

## 營養目標與通知（Wireflow 7、7.1、7.1.1）

- `/goals`：今日各營養素進度、最近 7 天熱量達成率、目前目標與來源（系統建議／自訂）
  - 調整目標：自行輸入各營養素目標（有合理範圍檢查；三大營養素熱量與總熱量差距過大時提醒）
  - 恢復系統建議：依個人資料重新計算
  - 更新體重：依新體重重新計算目標（構想 3：目標隨時間調整）
  - 目標變更紀錄：所有目標都保留在 `targets` 資料表
- `/notifications`：依當天紀錄與時間即時產生，不另外儲存
  - 目標達成、熱量或鈉／糖超過上限、某一餐超過時間未記錄、傍晚後蛋白質不足 70%、本週記錄天數
- `/goals/achieved`：達成條件為熱量在目標 ±10%、蛋白質達標、且沒有營養素超過上限
- 首頁「通知」圖示顯示通知數量
- 打卡、成就、報告（7.2–7.2.2）尚未製作

## 地圖搜尋（Wireflow 6、6.1、6.2、6.1.1）

觀光資訊資料庫在台南、高雄幾乎沒有真正的健康餐店家（被關鍵字標記的多為誤判），
因此地圖改用自行整理的店家清單：

- `datasets/curated/healthy_restaurants.csv`：台南 16 家、高雄 20 家健康餐店家，整理自愛食記、蕃新聞等網路資料（2026-11-05）
- `datasets/curated/menu_items.csv`：菜單營養標示；目前只有 1 筆公開資料，其他店家沒有公開營養數值
- `datasets/raw/TainanHealthBureauRestaurants.csv`：臺南市政府衛生局「輔導推動健康餐飲店」162 家（[政府資料開放平臺](https://data.gov.tw/dataset/101530)，2026-11-05 下載，已含經緯度、高齡友善標記）
  - 名單包含一般餐廳、飯店、火鍋店等，因此在地圖上與「健康餐盒」分開：綠色為健康餐盒、橘色為衛生局輔導
  - 更新方式：重新下載後以相同檔名覆蓋即可
- **第一次使用前**，在 Anaconda 環境執行一次（需要網路，約 1–2 分鐘）補上經緯度：

  ```powershell
  python scripts/geocode_restaurants.py
  ```

  使用 OpenStreetMap Nominatim；`geo_precision` 標示定位精確度（門牌／巷弄／路段／店名），找不到的請手動填入
- 新增店家或菜單：直接編輯上述 CSV（UTF-8），伺服器不用重啟

頁面：
- `/map`：OpenStreetMap 地圖（不需金鑰），可切換臺南市／高雄市、健康餐盒／衛生局輔導／全部，或按「定位」取得目前位置並依距離排列；點標記進入店家頁
- `/map/nearby`：全部店家清單，可依城市與類別篩選、依距離或店名排序
- `/map/search`：以店名、地址、行政區或標籤（例如「舒肥」）搜尋
- `/restaurant/<id>`：地址、電話、營業時間、Google 地圖導航連結、小地圖；有菜單營養資料時可直接加入今日紀錄
- 定位只存在瀏覽器分頁（`dcc.Store`），不寫入資料庫；定位需在 `localhost` 或 HTTPS 下使用
- 營業時間來自網路資料，可能依星期不同，頁面上已註明

## 使用者設定與登出（Wireflow 11、11.1–11.3、12）

- `/settings`：個人資料摘要、帳號與健康相關入口、資料來源與使用說明、登出
- `/settings/profile`：修改身體資料、活動量、目標、健康狀況（與註冊時的基本資料表單共用），儲存後重新計算營養目標
- `/settings/accounts`：登入帳號資訊、修改密碼；Google／Apple 綁定標示「尚未開放」
- `/settings/invite`：複製連結、系統分享（Web Share API）、LINE、Email；本機執行時提醒朋友無法從其他裝置開啟
- 登出：設定頁底部按鈕，以及桌機側欄底部；清除登入狀態後回到歡迎頁

## 交友系統（Wireflow 9、9.1）

社交功能只做交友系統；家人偵測（9.2）、週記（9.3）、病友社群（9.4）不在本次範圍。

- `/social`：我的好友代碼（可複製）、以好友代碼或 Email 加好友、好友邀請（接受／婉拒）、好友列表（移除）、等待回覆（取消）、本週排名預覽
  - 雙方互相邀請時自動成為好友；首頁「好友」圖示顯示待回覆的邀請數
- `/social/ranking`：我與好友的本週排名
  - 本週分數＝最近 7 天每日分數平均（未記錄為 0）；每日分數＝熱量接近度與蛋白質達成度各半
- 隱私：好友只看得到名字、本週分數與記錄天數，看不到飲食明細與身體資料
- 資料表 `friendships`；`users` 新增 `friend_code` 欄位（舊資料庫啟動時自動補上）

## 新增頁面的方式

1. `nutrition_app/routes.py` 的 `PAGES` 已列出 Wireflow 全部畫面與網址
2. 在 `nutrition_app/pages/` 新增或修改對應分區模組的 `render(page, params)`，並在 `pages/__init__.py` 的 `RENDERERS` 登記
3. 頁面互動（按鈕、表單）寫在 `nutrition_app/callbacks/` 對應模組

## 資料集

| 檔案 | 來源 | 說明 |
| --- | --- | --- |
| `datasets/raw/RestaurantList.json` | [餐飲－觀光資訊資料庫](https://data.gov.tw/dataset/7779)（交通部觀光署） | 全台餐飲店家，含經緯度、地址、菜色分類 |
| `datasets/raw/RestaurantServiceTimeList.json` | 同上 | 店家營業時間 |
| `datasets/raw/TainanHealthBureauRestaurants.csv` | [臺南市政府衛生局輔導推動健康餐飲店](https://data.gov.tw/dataset/101530) | 162 家，含經緯度、高齡友善標記 |
| `datasets/raw/FoodNutrition.json` | [食品營養成分資料集](https://data.gov.tw/dataset/8543)（食藥署） | 長格式，約 23 萬列；檔案 > 100MB，不納入 git |
| `datasets/processed/foods.csv` | 由 `scripts/build_food_table.py` 產生 | 一個食材一列，營養數值為每 100 克 |

授權：皆為政府資料開放授權條款－第 1 版。

## 程式架構與各檔案用途

| 檔案 | 功用 |
| --- | --- |
| `app.py` | 啟動入口，提供 `app`、`server`。 |
| `nutrition_app/__init__.py` | `create_app()` 工廠，組合頁面、註冊回呼、指定 `assets/` 樣式。 |
| `nutrition_app/config.py` | 資料路徑、營養欄位對照、健康餐判斷關鍵字、菜色分類名稱。 |
| `nutrition_app/data/restaurants.py` | 載入觀光資料庫店家，整理欄位並標記 `is_healthy`。 |
| `nutrition_app/data/foods.py` | 載入食材營養寬表，提供 `search_foods()` 關鍵字查詢。 |
| `nutrition_app/nutrition.py` | 營養目標計算（BMR／TDEE／三大營養素）、目標調整、當日攝取彙總。 |
| `nutrition_app/db.py` | SQLite 連線與資料表：`users`、`profiles`、`targets`（保留目標歷史）。 |
| `nutrition_app/auth.py` | 註冊、登入、登出、密碼雜湊、session。 |
| `nutrition_app/profiles.py` | 個人資料與營養目標的讀寫。 |
| `nutrition_app/intake.py` | 飲食紀錄的新增、查詢、刪除與每日加總。 |
| `nutrition_app/pages/intake.py` | 營養資料庫、詳細營養含量、今日攝取頁面。 |
| `nutrition_app/callbacks/intake.py` | 搜尋、份量換算、加入紀錄、手動輸入、刪除。 |
| `nutrition_app/goals.py` | 目標達成判斷、通知產生規則。 |
| `nutrition_app/pages/goals.py` | 營養目標、通知、目標達成頁面。 |
| `nutrition_app/callbacks/goals.py` | 自訂目標、恢復系統建議、更新體重。 |
| `nutrition_app/data/places.py` | 健康餐店家與菜單載入、距離計算、篩選搜尋。 |
| `nutrition_app/pages/search_map.py` | 地圖、附近店家、搜尋店家、店家詳細頁面。 |
| `nutrition_app/callbacks/search_map.py` | 定位、地圖更新、點擊標記、篩選、菜單加入紀錄。 |
| `scripts/geocode_restaurants.py` | 以 OpenStreetMap 為店家地址補上經緯度。 |
| `nutrition_app/pages/onboarding.py` | 歡迎、登入、註冊、忘記密碼、基本資料頁面。 |
| `nutrition_app/callbacks/onboarding.py` | 上述表單的送出處理。 |
| `nutrition_app/time_utils.py` | 營業時間解析（沿用 Demo）。 |
| `nutrition_app/routes.py` | 路由表：Wireflow 每個畫面的網址、編號、標題、返回頁，以及導覽項目。 |
| `nutrition_app/layout.py` | App 外框：側欄（桌機）、標題列、內容區、底部分頁列（手機）。 |
| `nutrition_app/components.py` | 可重用元件：圖示、導覽列、標題列、首頁功能入口、占位卡片、選項按鈕組 `choice_group`（取代 Dash 4 改版後樣式失效的 RadioItems／Checklist；回呼讀取 `Input(choice_id("名稱"), "data")`）。 |
| `nutrition_app/pages/` | 各分區頁面內容；目前完成 `home`（首頁 Hub）與 `dev`（資料檢查）。 |
| `nutrition_app/pwa.py` | PWA：HTML 標頭、manifest／Service Worker／離線頁路由。 |
| `nutrition_app/figures.py` | Plotly 圖表：健康餐店家地圖。 |
| `nutrition_app/callbacks/choice.py` | 選項按鈕組的點擊處理（瀏覽器端執行，所有頁面共用）。 |
| `nutrition_app/pages/settings.py` | 使用者設定、帳號與安全、邀請朋友頁面。 |
| `nutrition_app/callbacks/settings.py` | 修改密碼、複製與分享邀請連結。 |
| `nutrition_app/friends.py` | 好友代碼、好友邀請與關係、本週分數與排名規則。 |
| `nutrition_app/pages/social.py` | 好友、好友排名頁面。 |
| `nutrition_app/callbacks/social.py` | 加好友、回覆／取消邀請、移除好友、複製好友代碼。 |
| `nutrition_app/callbacks/navigation.py` | 依網址切換頁面內容、標題、返回鍵與導覽高亮。 |
| `nutrition_app/callbacks/` 其他模組 | 依 Wireflow 功能分區：`onboarding`、`home`、`search_map`、`goals`、`intake`、`social`、`settings`（待製作）。 |
| `scripts/build_food_table.py` | 將食藥署長格式資料轉成 `foods.csv`（不需安裝 Dash 即可執行）。 |
| `assets/style.css` | 全域樣式與 RWD 斷點，沿用 Wireflow 綠色系。 |
| `assets/pwa.js` | 註冊 Service Worker、處理安裝按鈕。 |
| `assets/icons/` | 介面圖示（SVG）與 App 圖示（PNG）。 |
| `pwa/` | manifest、Service Worker、離線頁。 |
