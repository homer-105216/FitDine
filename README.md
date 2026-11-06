# 健康營養管理系統（Health & Nutrition App）

商管軟體設計期中專案。以 Python **Dash** 開發的健康餐查詢與營養管理網站，
介面依 Wireflow v2.1 的手機 App 設計，支援 RWD（手機／平板／桌機）與 PWA（可安裝到主畫面）。
專案架構參考課程範例 `BMSD_dash_demo`。

- 資料集與 `BMSD_dash_demo` 改動說明：[`docs/資料集與架構來源說明.md`](docs/資料集與架構來源說明.md)

---

## 1. 安裝與啟動

只需要一般的 Python，**不需要 Anaconda 或 Docker**。

### 事前準備

- Python **3.10 以上**（建議 3.12）：到 <https://www.python.org/downloads/> 下載安裝
  - Windows 安裝時請勾選 **「Add python.exe to PATH」**
- 第一次安裝套件時需要網路

### Windows（命令提示字元或 PowerShell）

```powershell
# 1. 切到專案資料夾（路徑請換成你電腦上的位置）
cd 路徑\營養管理系統

# 2. 建立虛擬環境（只需做一次，會產生 .venv 資料夾）
py -m venv .venv

# 3. 安裝套件（只需做一次；requirements.txt 更新後再做一次）
.venv\Scripts\python -m pip install -r requirements.txt

# 4. 啟動網站
.venv\Scripts\python app.py
```

### macOS／Linux（終端機）

```bash
cd 路徑/營養管理系統
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

### 開始使用

1. 看到 `Dash is running on http://127.0.0.1:8050/` 後，用 Chrome 或 Edge 開啟 <http://127.0.0.1:8050>
2. 按「註冊」建立帳號 → 填寫基本資料 → 系統計算每日營養目標 → 進入首頁
3. 停止網站：在終端機按 `Ctrl + C`

> - 之後每次啟動只要做第 1、4 步。
> - 帳號與飲食紀錄存在**各自電腦**的 `instance/app.db`，組員之間不共用；每個人第一次使用都要自己註冊。
> - 測試交友功能需要兩個帳號：用一般視窗與無痕視窗各登入一個帳號即可。

### 常見問題

| 狀況 | 解決方式 |
| --- | --- |
| `py` 不是內部或外部命令 | 改用 `python -m venv .venv`；仍不行代表 Python 沒加入 PATH，重新安裝並勾選「Add python.exe to PATH」 |
| `Address already in use`／8050 埠被占用 | 已經有一個網站在執行，先關掉那個終端機視窗，或在原視窗按 `Ctrl + C` |
| 畫面樣式怪怪的、跳出 *Callback failed: the server did not respond* | 伺服器剛重新啟動（修改程式碼或 `git pull` 後會自動重啟）。按 `Ctrl + F5` 強制重新整理 |
| 地圖是空白的 | 地圖圖資來自 OpenStreetMap，需要網路 |
| 按「定位」沒反應 | 瀏覽器詢問位置權限時請按允許；定位只能在 `127.0.0.1`／`localhost` 或 HTTPS 下使用 |
| 想清除所有帳號重新開始 | 關閉網站後刪除 `instance` 資料夾，下次啟動會自動重建 |

---

## 2. 功能與頁面

| Wireflow | 網址 | 功能 |
| --- | --- | --- |
| 1–2.2 | `/welcome` `/login` `/signup` `/forgot-password` | 歡迎、登入、註冊、忘記密碼（展示版不寄信） |
| 3 | `/onboarding/profile` | 基本資料：身體資料、活動量、目標、健康狀況 → 計算每日營養目標 |
| 5 | `/` | 首頁：今日攝取摘要、六個功能入口（通知、好友邀請顯示紅點數字） |
| 6、6.1、6.2、6.1.1 | `/map` `/map/nearby` `/map/search` `/restaurant/<id>` | 健康餐地圖：城市／類別篩選、定位依距離排序、搜尋、店家詳細與菜單營養 |
| 7、7.1、7.1.1 | `/goals` `/notifications` `/goals/achieved` | 營養目標：今日進度、7 天趨勢、自訂目標、更新體重重算；即時通知；達成頁 |
| 7.2–7.2.2 | `/checkin` `/achievements` `/report` | 打卡、成就、報告：**未製作**（占位頁） |
| 8、8.1、10 | `/intake` `/food/<id>` `/foods` | 今日攝取、食物營養與份量換算、營養資料庫搜尋、手動輸入 |
| 9、9.1 | `/social` `/social/ranking` | 交友系統：好友代碼、加好友、邀請、好友排名 |
| 11–11.3 | `/settings` `/settings/profile` `/settings/accounts` `/settings/invite` | 使用者設定、個人資料、修改密碼、邀請朋友 |
| 12 | `/logout` | 登出，回到歡迎頁 |
| — | `/dev/data` | 開發用：檢查各資料集載入筆數 |

社交功能只做交友系統；Wireflow 的家人偵測（9.2）、週記（9.3）、病友社群（9.4）不在本次範圍。

### 主要規則

- **登入**：未登入只能看歡迎／登入／註冊／忘記密碼；已登入但沒填基本資料會被導向基本資料頁。密碼以 scrypt 雜湊儲存。
- **營養目標**（`nutrition_app/nutrition.py` 開頭有完整依據）：
  Mifflin-St Jeor 基礎代謝率 × 活動係數，依目標調整（減脂 −15%、增肌 +10%）；
  蛋白質一般 1.1 g/kg、增肌／減脂 1.6 g/kg（BMI ≥ 24 時以理想體重計算）；脂肪 25% 熱量；
  膳食纖維每 1,000 kcal 14 g；鈉上限 2,400 mg；添加糖上限 10% 熱量。只適用 18 歲以上成人。
- **今日目標達成**：熱量在目標 ±10%、蛋白質達標、鈉與糖未超過上限。
- **通知**：每次開啟時依當天紀錄與時間即時產生（不儲存）。
- **好友排名**：本週分數＝最近 7 天每日分數平均（未記錄為 0），每日分數＝熱量接近度與蛋白質達成度各半。
  好友只看得到名字、分數與記錄天數，看不到飲食明細與身體資料。
- **地圖店家**：綠色＝健康餐盒（自行整理，台南 16、高雄 20 家）；橘色＝臺南市衛生局輔導健康餐飲店（162 家）。

### RWD 與 PWA

| 螢幕寬度 | 版面 |
| --- | --- |
| < 768px 手機 | 上方標題列（返回／標題／個人設定）＋ 底部分頁列 |
| 768–1023px 平板 | 同手機，內容加寬 |
| ≥ 1024px 桌機 | 左側導覽欄（含登出）取代底部分頁列 |

PWA：Chrome／Edge 網址列右側的安裝圖示可把網站安裝成 App；離線時仍可開啟外框。
手機安裝需要 HTTPS（本機 `localhost` 除外）。

---

## 3. 資料集

詳細來源、欄位、處理方式與限制見 [`docs/資料集與架構來源說明.md`](docs/資料集與架構來源說明.md)。

| 檔案 | 來源 | 用途 |
| --- | --- | --- |
| `datasets/processed/foods.csv` | 食藥署「食品營養成分資料集」轉換而成 | 營養資料庫、份量換算（2,213 種食材） |
| `datasets/curated/healthy_restaurants.csv` | 自行整理（愛食記、蕃新聞等） | 地圖：健康餐盒店家（36 家，已含座標） |
| `datasets/curated/menu_items.csv` | 自行整理 | 店家菜單營養（目前 1 筆） |
| `datasets/raw/TainanHealthBureauRestaurants.csv` | 臺南市政府衛生局（政府資料開放平臺） | 地圖：衛生局輔導健康餐飲店（162 家） |
| `datasets/raw/RestaurantList.json` 等 | 交通部觀光署「餐飲－觀光資訊資料庫」 | 僅 `/dev/data` 評估用，未用於地圖 |
| `datasets/raw/FoodNutrition.json` | 食藥署原始檔（>100 MB） | **不在 git 中**；只有要重新產生 `foods.csv` 時才需要 |

### 資料維護腳本（一般使用不需要執行）

```powershell
# 食藥署營養資料更新時：先把新檔放到 datasets/raw/FoodNutrition.json，再重新產生 foods.csv
.venv\Scripts\python scripts\build_food_table.py

# 在 healthy_restaurants.csv 新增店家後：補上新店家的經緯度（需要網路，只處理還沒有座標的店家）
.venv\Scripts\python scripts\geocode_restaurants.py
```

店家或菜單 CSV 可以直接用文字編輯器修改（UTF-8），網站不用重新啟動。
Excel 開啟後另存時請選「CSV UTF-8」，避免中文亂碼。

---

## 4. 程式架構

```
營養管理系統/
├── app.py                  啟動入口（python app.py）
├── requirements.txt        套件清單
├── nutrition_app/          主程式
│   ├── __init__.py         create_app()：建立 Dash、登入 session、資料庫、PWA、版面、回呼
│   ├── config.py           路徑與共用設定
│   ├── routes.py           路由表：每個 Wireflow 畫面的網址、標題、返回頁、導覽項目
│   ├── layout.py           App 外框：側欄、標題列、內容區、底部分頁列
│   ├── components.py       共用元件：圖示、導覽、選項按鈕組 choice_group
│   ├── figures.py          Plotly 地圖
│   ├── pwa.py              PWA 設定與路由
│   │
│   ├── db.py               SQLite 資料表與自動更新欄位
│   ├── auth.py             註冊、登入、登出、修改密碼
│   ├── profiles.py         個人資料、營養目標（含歷史）
│   ├── intake.py           飲食紀錄
│   ├── nutrition.py        營養目標計算與攝取彙總（純計算，不含介面）
│   ├── goals.py            目標達成判斷、通知規則
│   ├── friends.py          好友關係、排名分數
│   ├── time_utils.py       營業時間解析
│   │
│   ├── data/               讀取資料集：foods.py、places.py、restaurants.py
│   ├── pages/              各頁面內容：一個功能分區一個檔案，提供 render(page, params, ctx)
│   └── callbacks/          各頁面互動：一個功能分區一個檔案，提供 register_callbacks(app)
├── assets/                 style.css、pwa.js、圖示（Dash 自動載入）
├── pwa/                    manifest、Service Worker、離線頁
├── scripts/                資料維護腳本
├── datasets/               raw（原始下載）、processed（轉換後）、curated（自行整理）
├── docs/                   說明文件
└── instance/               使用者資料庫與 session 金鑰（自動產生，不進 git）
```

| 功能分區 | 頁面 `pages/` | 互動 `callbacks/` | 商業邏輯 |
| --- | --- | --- | --- |
| 登入流程 | `onboarding.py` | `onboarding.py` | `auth.py`、`nutrition.py`、`profiles.py` |
| 首頁 | `home.py` | `home.py`（目前無互動） | — |
| 地圖搜尋 | `search_map.py` | `search_map.py` | `data/places.py`、`figures.py` |
| 營養目標 | `goals.py` | `goals.py` | `goals.py`、`profiles.py` |
| 營養紀錄 | `intake.py` | `intake.py` | `intake.py`、`data/foods.py` |
| 好友 | `social.py` | `social.py` | `friends.py` |
| 使用者設定 | `settings.py` | `settings.py` | `auth.py` |
| 頁面切換 | — | `navigation.py` | `routes.py` |
| 選項按鈕組 | — | `choice.py`（瀏覽器端執行） | `components.py` |
| 開發工具 | `dev.py` | — | `data/` |

### 資料庫（`instance/app.db`，第一次啟動自動建立）

| 資料表 | 內容 |
| --- | --- |
| `users` | 帳號、密碼雜湊、好友代碼 |
| `profiles` | 身體資料、活動量、目標、健康狀況 |
| `targets` | 每日營養目標（每次變更新增一筆，保留歷史） |
| `intake_logs` | 飲食紀錄（新增當下換算好營養數值） |
| `friendships` | 好友邀請與好友關係 |

---

## 5. 開發說明

**新增或修改頁面**

1. 在 `nutrition_app/routes.py` 的 `PAGES` 加入網址（或修改既有頁面）
2. 在 `nutrition_app/pages/` 對應的檔案寫 `render(page, params, ctx)`；新分區需在 `pages/__init__.py` 的 `RENDERERS` 登記
3. 按鈕、表單等互動寫在 `nutrition_app/callbacks/` 對應檔案的 `register_callbacks(app)`；新檔案需在 `callbacks/__init__.py` 登記

**注意事項**

- 單選／複選請使用 `components.choice_group()`，不要用 `dcc.RadioItems`／`dcc.Checklist`
  （Dash 4 改版後這兩個元件的 HTML 結構不同，樣式會失效）。回呼讀取值：`Input(choice_id("名稱"), "data")`
- 修改 `pwa/sw.js` 的快取內容後，請把 `CACHE_VERSION` 加 1
- `app.py` 以 debug 模式執行：存檔後伺服器自動重啟，瀏覽器請按 `Ctrl + F5`
- 營養建議值僅供參考，頁面上已註明不取代醫師或營養師建議
