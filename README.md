# FitDine：健康餐查詢與營養管理

商管軟體設計期末專案。以 Python **Dash** 開發的健康餐查詢與營養管理網站，
介面依 Wireflow v2.1 的手機 App 設計，支援 RWD（手機／平板／桌機）與 PWA（可安裝到主畫面）。
專案架構參考課程範例 `BMSD_dash_demo`。

- 資料集與 `BMSD_dash_demo` 改動說明：[`docs/資料集與架構來源說明.md`](docs/資料集與架構來源說明.md)
- 期末改版的需求與設計：[`docs/期末改版需求規格書.md`](docs/期末改版需求規格書.md)
- 線上版：部署在 PythonAnywhere（見第 2 節），手機可安裝成 App 使用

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
cd 路徑\FitDine

# 2. 建立虛擬環境（只需做一次，會產生 .venv 資料夾）
py -m venv .venv

# 3. 安裝套件（只需做一次；requirements.txt 更新後再做一次）
.venv\Scripts\python -m pip install -r requirements.txt

# 4. 啟動網站
.venv\Scripts\python app.py
```

### macOS／Linux（終端機）

```bash
cd 路徑/FitDine
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

### 開始使用

1. 看到 `Dash is running on http://127.0.0.1:8050/` 後，用 Chrome 或 Edge 開啟 <http://127.0.0.1:8050>
2. 按「註冊」建立帳號 → 填寫基本資料 → 系統計算每日營養目標 → 進入健康餐雷達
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
| 雷達顯示「預設：美麗島站」 | 瀏覽器詢問位置權限時請按允許；定位只能在 `127.0.0.1`／`localhost` 或 HTTPS 下使用。不在高雄時也會改用美麗島站，可改選行政區 |
| 晚上打開雷達幾乎沒有店家 | 雷達只列出營業中的店，多數健康餐店晚上 9 點後就休息。展示時按雷達頁的「Demo 時間」，選「平日午餐 12:00」等預設或自訂星期與時刻，雷達、店家頁與集點都會改用這個時間判斷營業狀態（只影響目前瀏覽器，按「恢復實際時間」取消） |
| 掃描 QR Code 打不開相機 | 相機同樣只能在 `localhost` 或 HTTPS 下使用；也可以輸入 QR Code 下方的店家代碼 |
| 期中版的飲食紀錄不見了？ | 第一次啟動期末版時會自動升級資料庫，舊紀錄都會保留，可在「紀錄」頁的「今日已記錄」查看 |
| 想清除所有帳號重新開始 | 關閉網站後刪除 `instance` 資料夾，下次啟動會自動重建 |

---

## 2. 部署與手機使用

### 部署到 PythonAnywhere（免費 Beginner 帳號）

網站本身不需要修改，`app.py` 已提供部署用的 `server`。

1. 在自己的電腦把要上線的分支推上 GitHub（例如 `git push -u origin final-redesign`）。
2. 註冊 PythonAnywhere Beginner 帳號，帳號名稱就是網址 `https://帳號.pythonanywhere.com`。
3. 開一個 **Bash console**：
   ```bash
   git clone -b final-redesign https://github.com/homer-105216/FitDine.git
   mkvirtualenv --python=python3.13 --system-site-packages fitdine
   pip install -r FitDine/requirements.txt
   ```
4. **Web** 頁 → Add a new web app → **Manual configuration**（選同一版 Python），設定：
   Source code 與 Working directory 都填 `/home/帳號/FitDine`，Virtualenv 填 `/home/帳號/.virtualenvs/fitdine`。
5. 把 **WSGI configuration file** 的內容換成：
   ```python
   import sys
   path = "/home/帳號/FitDine"
   if path not in sys.path:
       sys.path.insert(0, path)
   from app import server as application
   ```
6. 打開 **Force HTTPS**，按 **Reload**。出錯時看同一頁的 **Error log**。

**之後更新**：console 進到 `FitDine` 執行 `git pull`，再到 Web 頁按 Reload。

**注意**

- 免費網站 1 個月沒延長會停用，展示前到 Web 頁按延長按鈕。
- 伺服器會建立自己的 `instance/`（資料庫與簽章金鑰），本機的帳號不會帶過去，要在線上重新註冊。
- 店家 QR Code 的網址與簽章依網站而不同，**展示用的 QR Code 請從線上版的 `/dev/qrcodes` 產生**。

### 安裝到手機（PWA）

- **Android（Chrome）**：開啟網站 → 網址列的「安裝應用程式」，或右上角 ⋮ →「加到主畫面」
- **iPhone（Safari）**：開啟網站 → 分享按鈕 →「加入主畫面」（iPhone 的 Chrome 無法安裝）

安裝後從主畫面圖示開啟會進入健康餐雷達，長按圖示有「健康餐雷達、記錄這一餐、集點優惠、掃描店家 QR Code」捷徑。
雷達、紀錄、集點都需要連到伺服器，離線時只會顯示離線頁。

### 到店集點（掃描店家 QR Code）怎麼用

1. **準備店家 QR Code**：開啟網站的 `/dev/qrcodes`（依行政區列出 301 家店），列印或用另一台裝置顯示。
2. **手機掃描**：底部「集點」→「掃描店家 QR Code 集點」→ 允許使用相機 → 對準 QR Code，會自動跳到集點結果。
   也可以直接用手機內建相機掃描，開啟網址後在已登入的瀏覽器完成集點。
3. **相機不能用時**：在掃描頁下方「輸入店家代碼」，輸入 QR Code 下方的代碼（例如 `KH001-A1B2C3`）。
4. 集點成功後可直接「記錄這一餐」，會帶入該店家開始選便當菜色。
5. 點數夠了到「集點」頁兌換優惠券；結帳時出示優惠券頁，由店員按「店員確認使用」核銷。

**集點條件**（不符合時會顯示原因）：店家營業中或休息後 30 分鐘內、同一家店每天 1 點、每人每天最多 3 點、
手機有定位時需在店家 300 m 內（沒有定位仍可集點）。

**展示小技巧**：晚上展示先在雷達頁設定「Demo 時間 → 平日午餐 12:00」，營業判斷就會改用中午；
人不在店家附近時，挑雷達上離你最近的店家掃描，或在瀏覽器關閉定位權限，以免被 300 m 限制擋下。

---

## 3. 功能與頁面

| 編號 | 網址 | 功能 |
| --- | --- | --- |
| 1–3 | `/welcome` `/login` `/signup` `/forgot-password` `/onboarding/profile` | 歡迎、登入、註冊、忘記密碼、基本資料 → 計算每日營養目標 |
| F1 | `/radar` | **健康餐雷達**（登入後第一頁）：只列出現在營業中的店家，可選半徑、類別，依距離或評分排序，即將休息會提醒 |
| F1.1 | `/restaurant/<id>` | 店家資訊：營業狀態、一週營業時間、Google 地圖導航、到店集點 |
| F2 | `/stamps` `/stamps/scan` `/stamps/claim` `/stamps/coupon/<id>` | **到店集點**：掃描店家 QR Code 集點、兌換優惠（展示用）、優惠券核銷 |
| F3 | `/intake` → `/intake/bento` → `/intake/portion` → `/intake/done` | **營養紀錄**：選「便當」或「其它」→ 把菜色照片放進便當盒，可自由拖曳位置、拖出盒外即刪除、拖曳右下角圓點放大縮小（下方即時顯示整個便當的營養合計）→ 依分區新增菜色、用拉桿微調份量 → 選餐別（依時間預選最接近的正餐）→ 紀錄完成（吉祥物） |
| F4 | `/intake/other` `/intake/ai` | 其它：常見外食、營養資料庫、手動輸入；成分面板；AI 助手（示範結果） |
| F5 | `/intake/done`、`/goals` | 吉祥物：依當天營養目標顯示初階小怪獸／進化怪獸／疲憊小豬 |
| 7 | `/goals` `/notifications` `/goals/achieved` | 營養目標：今日進度、本週熱量（固定週一～週日，含每日吉祥物）、自訂目標、更新體重；通知 |
| 10、8.1 | `/foods` `/food/<id>` | 營養資料庫與詳細營養含量 |
| 9 | `/social` `/social/ranking` | 交友系統：好友代碼、加好友、好友排名 |
| 11–12 | `/settings…` `/logout` | 使用者設定、登出 |
| 開發用 | `/dev/data` `/dev/qrcodes` | 檢查資料集筆數；列印 301 家店的集點 QR Code |

期中版的網址（`/`、`/map`、`/checkin`…）會自動導向新頁面。

### 主要規則

- **營養目標**（`nutrition_app/nutrition.py` 開頭有完整依據）：Mifflin-St Jeor 基礎代謝率 × 活動係數，依目標調整（減脂 −15%、增肌 +10%）；
  蛋白質一般 1.1 g/kg、增肌／減脂 1.6 g/kg；脂肪 25% 熱量；膳食纖維每 1,000 kcal 14 g；鈉上限 2,400 mg；添加糖上限 10% 熱量。
- **營業狀態**（`time_utils.py`）：跨夜時段（例如 11:00–00:30）延伸到隔天，前後相連的時段合併；離休息 30 分鐘內為「即將休息」。
  營業時間未提供的 5 家店無法確認是否營業，不列入雷達。
- **集點**（`stamps.py`）：店家營業中（或休息後 30 分鐘內）、同一家店每天 1 點、每人每天最多 3 點、有定位時需在 300 m 內。
  QR Code 內含以 `instance/secret_key` 簽章的網址，**每台電腦產生的 QR Code 不同**，展示時請用同一個網站的 `/dev/qrcodes`。
- **份量換算**：畫面只顯示份量，主食與湯品以「碗」、其他菜色以「份」計；背後以 克數 ＝ 份數 × 1 單位克數
  （白飯 1 碗 200 g、配菜 1 份 100 g、滷蛋 1 份 55 g…）換算，菜色營養 ＝ 配方中各食材的營養加總。
  每道菜 0.25–3 份：拖曳圖片右下角圓點可調到 1.5 份（圖片的最大尺寸），更多份量用 −／＋ 或調整頁的拉桿。
  圖片面積與份數成正比（主食 1.25 碗約鋪滿主食格）；主食永遠在最下層，不會蓋住其他菜（`assets/bento.js`）。
- **分區**：調整攝取狀況頁分成飯麵、蔬菜、肉類、魚、蛋與豆製品、水果、湯品、其他；滷蛋、豆干、豆腐歸在「蛋、豆製品」。
- **菜色照片**：`assets/dishes/<dish_id>.png`（512×512 透明去背，例如 `D01.png`），沒有照片的菜色顯示圖示。
  純色背景的照片可用 `python scripts/cutout_dish.py 原圖 輸出.png` 去背。配方與單位克數為初步估算，可用 `python scripts/check_bento_dishes.py` 檢查。
- **吉祥物**：熱量 > 目標 110% → 疲憊小豬；今日目標達成（熱量 ±10%、蛋白質達標、鈉與糖未超過上限）→ 進化怪獸；其餘 → 初階小怪獸。
- **AI 助手**：本期未串接外部 API，按「辨識」會載入固定的示範結果；之後只需改 `nutrition_app/ai_vision.py`。

### RWD 與 PWA

| 螢幕寬度 | 版面 |
| --- | --- |
| < 768px 手機 | 上方標題列（返回／標題／個人設定）＋ 底部分頁列（雷達、紀錄、集點、目標、好友） |
| 768–1023px 平板 | 同手機，內容加寬 |
| ≥ 1024px 桌機 | 左側導覽欄（含營養資料庫、設定、登出）取代底部分頁列 |

PWA：Chrome／Edge 網址列右側的安裝圖示可把網站安裝成 App；手機安裝方式見第 2 節。手機安裝、定位、相機都需要 HTTPS（本機 `localhost` 除外）。

---

## 4. 資料集

詳細來源、欄位、處理方式與限制見 [`docs/資料集與架構來源說明.md`](docs/資料集與架構來源說明.md)。

| 檔案 | 來源 | 用途 |
| --- | --- | --- |
| `datasets/curated/kaohsiung_healthy_restaurants.csv` | 組員整理的高雄健康餐廳（Google 地圖），由 `scripts/build_restaurants.py` 產生 | 雷達、店家資訊、集點（301 家） |
| `datasets/raw/kaohsiung_healthy_restaurants_source.csv` | 上面那份的原始檔（原名「Healthy Meal Restaurant List.xlsx - 餐廳資料.csv」） | 只供重新產生使用 |
| `datasets/processed/foods.csv` | 食藥署「食品營養成分資料集」轉換而成 | 營養資料庫、菜色配方的營養（2,213 種食材） |
| `datasets/curated/bento_dishes.csv` | 自行整理（初步估算） | 便當菜色：主食、主菜、配菜、湯品 |
| `datasets/curated/common_meals.csv` | 自行整理（初步估算） | 其它頁的常見外食：早午餐、麵食、輕食、飯類 |
| `datasets/curated/rewards.csv` | 自行設定（展示用） | 集點可兌換的優惠 |
| `datasets/raw/FoodNutrition.json` | 食藥署原始檔（>100 MB） | **不在 git 中**；只有要重新產生 `foods.csv` 時才需要 |

### 資料維護腳本（一般使用不需要執行）

```powershell
# 餐廳原始檔更新後：重新產生整理後的餐廳資料（營業時間的修正寫在腳本裡的 HOURS_FIXES）
.venv\Scripts\python scripts\build_restaurants.py

# 修改便當菜色或常見餐點後：檢查食材編號，並印出每道菜 1 單位的熱量、蛋白質、鈉
.venv\Scripts\python scripts\check_bento_dishes.py

# 食藥署營養資料更新時：先把新檔放到 datasets/raw/FoodNutrition.json，再重新產生 foods.csv
.venv\Scripts\python scripts\build_food_table.py

# 新增菜色照片：把純色背景的俯拍照去背成 512×512 透明 PNG（需要先 pip install pillow）
.venv\Scripts\python scripts\cutout_dish.py 原始照片.jpg assets\dishes\D16.png
```

CSV 可以直接用文字編輯器修改（UTF-8），網站不用重新啟動（菜色表除外，需重新啟動）。
Excel 開啟後另存時請選「CSV UTF-8」，避免中文亂碼。

---

## 5. 程式架構

```
FitDine/
├── app.py                  啟動入口（python app.py；部署時使用 app:server）
├── requirements.txt        套件清單
├── nutrition_app/          主程式
│   ├── __init__.py         create_app()：建立 Dash、登入 session、資料庫、PWA、版面、回呼
│   ├── config.py           路徑與共用設定（預設位置：美麗島站）
│   ├── routes.py           路由表：每個畫面的網址、標題、返回頁、導覽項目、舊網址導向
│   ├── layout.py           App 外框：側欄、標題列、內容區、底部分頁列；定位與「這一餐」草稿的 Store
│   ├── components.py       共用元件：圖示、導覽、選項按鈕組 choice_group
│   ├── demo_clock.py       展示用 Demo 時間（調整營業狀態判斷的時間）
│   ├── figures.py          Plotly 雷達圖
│   ├── pwa.py              PWA 設定與路由
│   │
│   ├── db.py               SQLite 資料表與自動升級
│   ├── auth.py             註冊、登入、登出、修改密碼
│   ├── profiles.py         個人資料、營養目標（含歷史）
│   ├── intake.py           飲食紀錄：單項食物與一整餐（含明細）
│   ├── meal_draft.py       「這一餐」草稿的純函式：加入、移除、份量、便當格位置、合計
│   ├── nutrition.py        營養目標計算與攝取彙總（純計算，不含介面）
│   ├── goals.py            目標達成判斷、通知規則、吉祥物狀態
│   ├── stamps.py           集點規則、QR Code 簽章、點數、優惠兌換
│   ├── ai_vision.py        AI 圖像辨識（目前回傳示範結果）
│   ├── friends.py          好友關係、排名分數
│   ├── time_utils.py       營業時間解析與營業狀態
│   │
│   ├── data/               讀取資料集：foods.py、restaurants.py、dishes.py（便當菜色、分區、份量單位）
│   ├── pages/              各頁面內容：一個功能分區一個檔案，提供 render(page, params, ctx)
│   └── callbacks/          各頁面互動：一個功能分區一個檔案，提供 register_callbacks(app)
├── assets/                 style.css、pwa.js、scanner.js、bento.js（便當盒拖曳、縮放、拖出刪除）、圖示、吉祥物（mascot/）、
│                           菜色照片（dishes/）、QR Code 掃描套件（vendor/）
├── pwa/                    manifest、Service Worker、離線頁
├── scripts/                資料維護腳本
├── datasets/               raw（原始下載）、processed（轉換後）、curated（自行整理）
├── docs/                   說明文件
└── instance/               使用者資料庫與 session 金鑰（自動產生，不進 git）
```

| 功能分區 | 頁面 `pages/` | 互動 `callbacks/` | 商業邏輯 |
| --- | --- | --- | --- |
| 登入流程 | `onboarding.py` | `onboarding.py` | `auth.py`、`nutrition.py`、`profiles.py` |
| F1 健康餐雷達 | `radar.py` | `radar.py` | `data/restaurants.py`、`time_utils.py`、`figures.py` |
| F2 到店集點 | `stamps.py` | `stamps.py` | `stamps.py` |
| F3、F4 營養紀錄 | `intake.py`（Choice、資料庫）、`meal.py`（便當、調整攝取狀況、完成、其它、AI） | `intake.py`、`meal.py` | `meal_draft.py`、`data/dishes.py`、`intake.py`、`ai_vision.py` |
| 營養目標、F5 吉祥物 | `goals.py` | `goals.py` | `goals.py`、`profiles.py` |
| 好友 | `social.py` | `social.py` | `friends.py` |
| 使用者設定 | `settings.py` | `settings.py` | `auth.py` |
| 頁面切換 | — | `navigation.py` | `routes.py` |
| 開發工具 | `dev.py` | — | `data/`、`stamps.py` |

### 資料庫（`instance/app.db`，第一次啟動自動建立；期中版的資料庫會自動升級，舊資料保留）

| 資料表 | 內容 |
| --- | --- |
| `users` | 帳號、密碼雜湊、好友代碼 |
| `profiles` | 身體資料、活動量、目標、健康狀況 |
| `targets` | 每日營養目標（每次變更新增一筆，保留歷史） |
| `intake_logs` | 飲食紀錄：一筆＝一餐或一項食物（新增當下換算好營養數值）；`source` 為 food／manual／bento／other／ai |
| `intake_items` | 一餐的明細（每樣菜的份數、克數、成分調整、營養），用來重新編輯 |
| `stamps` | 到店集點（同一使用者、同一店家、同一天只有一筆） |
| `coupons` | 兌換的優惠券與使用時間 |
| `friendships` | 好友邀請與好友關係 |

---

## 6. 開發說明

**新增或修改頁面**

1. 在 `nutrition_app/routes.py` 的 `PAGES` 加入網址（或修改既有頁面）
2. 在 `nutrition_app/pages/` 對應的檔案寫 `render(page, params, ctx)`；新分區需在 `pages/__init__.py` 的 `RENDERERS` 登記
   - `ctx` 內有 `user_id`、`query`（網址 `?` 後的參數）、`location`（瀏覽器定位結果）
3. 按鈕、表單等互動寫在 `nutrition_app/callbacks/` 對應檔案的 `register_callbacks(app)`；新檔案需在 `callbacks/__init__.py` 登記

**注意事項**

- 單選／複選請使用 `components.choice_group()`，不要用 `dcc.RadioItems`／`dcc.Checklist`
  （Dash 4 改版後這兩個元件的 HTML 結構不同，樣式會失效）。回呼讀取值：`Input(choice_id("名稱"), "data")`
- pattern-matching 的元件 id（`{"type": ..., "index": ...}`）裡的 `index` 請用英文或數字；用中文時按鈕觸發會對不上
  （例如分區改用 `data/dishes.py` 的 `GROUP_KEYS`）
- 「這一餐」的草稿存在 `dcc.Store(id="meal-draft")`；拉桿只更新數字，分區只在新增、移除時重畫，避免回呼迴圈
- 修改 `pwa/sw.js` 的快取內容後，請把 `CACHE_VERSION` 加 1
- 份數上限在 `meal_draft.py` 的 `MAX_PORTION`；圖片最大尺寸在 `pages/meal.py` 的 `VISUAL_MAX` 與 `assets/bento.js` 的 `VISUAL_MAX`（兩處要一致）
- `app.py` 以 debug 模式執行：存檔後伺服器自動重啟，瀏覽器請按 `Ctrl + F5`
- 營養建議值與菜色營養僅供參考，頁面上已註明不取代醫師或營養師建議
