"""集中管理資料路徑、營養欄位對照與分類名稱。"""

from pathlib import Path

APP_TITLE = "健康營養管理系統"
APP_SHORT_NAME = "營養管理"
THEME_COLOR = "#2e5e3e"   # Wireflow 主色（深綠），同時用於 PWA 狀態列

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "datasets" / "raw"
PROCESSED_DIR = BASE_DIR / "datasets" / "processed"

# 原始資料（由 data.gov.tw 下載）
RESTAURANT_FILE = RAW_DIR / "RestaurantList.json"            # 餐飲－觀光資訊資料庫
SERVICE_TIME_FILE = RAW_DIR / "RestaurantServiceTimeList.json"
FOOD_RAW_FILE = RAW_DIR / "FoodNutrition.json"                # 食藥署 食品營養成分資料集（長格式）

# 使用者資料（SQLite，不納入版本控制）
INSTANCE_DIR = BASE_DIR / "instance"
DB_FILE = INSTANCE_DIR / "app.db"
SECRET_KEY_FILE = INSTANCE_DIR / "secret_key"
SESSION_DAYS = 30

# 自行整理的健康餐店家與菜單（地圖搜尋使用）
CURATED_DIR = BASE_DIR / "datasets" / "curated"
PLACES_FILE = CURATED_DIR / "healthy_restaurants.csv"
MENU_FILE = CURATED_DIR / "menu_items.csv"
# 臺南市政府衛生局「輔導推動健康餐飲店」（政府資料開放平臺下載，已含經緯度）
BUREAU_FILE = RAW_DIR / "TainanHealthBureauRestaurants.csv"
BUREAU_SOURCE_URL = "https://data.gov.tw/dataset/101530"
BUREAU_DOWNLOADED = "2026-11-05"

# 店家類別：curated＝自行整理的健康餐盒店、bureau＝衛生局輔導健康餐飲店
PLACE_KINDS = {
    "box": "健康餐盒",
    "bureau": "衛生局輔導",
}

# 地圖預設中心（市政府附近）
CITY_CENTERS = {
    "臺南市": (22.9917, 120.2047),
    "高雄市": (22.6273, 120.3014),
}

# 前處理後資料（由 scripts/build_food_table.py 產生）
FOOD_TABLE_FILE = PROCESSED_DIR / "foods.csv"

# Persona 所在城市（Rebecca：台南；Bruce：高雄）
TARGET_CITIES = ["臺南市", "高雄市"]

# 原始「分析項」→ App 內使用的英文欄位名稱（數值皆為每 100 克）。
# 熱量採「修正熱量」（扣除膳食纖維後的熱量），與一般營養標示較一致。
NUTRIENT_FIELDS = {
    "修正熱量": "kcal",
    "熱量": "kcal_raw",
    "粗蛋白": "protein_g",
    "粗脂肪": "fat_g",
    "總碳水化合物": "carbs_g",
    "膳食纖維": "fiber_g",
    "糖質總量": "sugar_g",
    "飽和脂肪": "sat_fat_g",
    "反式脂肪": "trans_fat_g",
    "膽固醇": "cholesterol_mg",
    "鈉": "sodium_mg",
    "鉀": "potassium_mg",
    "鈣": "calcium_mg",
    "鐵": "iron_mg",
}

# 中文顯示名稱，供介面與圖表使用
NUTRIENT_LABELS = {
    "kcal": "熱量 (kcal)",
    "protein_g": "蛋白質 (g)",
    "fat_g": "脂肪 (g)",
    "carbs_g": "碳水化合物 (g)",
    "fiber_g": "膳食纖維 (g)",
    "sugar_g": "糖 (g)",
    "sat_fat_g": "飽和脂肪 (g)",
    "trans_fat_g": "反式脂肪 (g)",
    "cholesterol_mg": "膽固醇 (mg)",
    "sodium_mg": "鈉 (mg)",
    "potassium_mg": "鉀 (mg)",
    "calcium_mg": "鈣 (mg)",
    "iron_mg": "鐵 (mg)",
}

# 判斷「健康餐」店家：菜色分類代碼 204（健康飲食）或店名／簡介含以下關鍵字。
HEALTHY_CUISINE_CODES = {204}
HEALTHY_KEYWORDS = ["健康餐", "健身餐", "餐盒", "沙拉", "輕食", "低卡", "減脂", "舒肥", "水煮", "高蛋白", "健康飲食"]

# 依交通部觀光資料標準 V2.1 將 CuisineClassEnum 代碼轉為中文名稱（沿用 Demo）。
CUISINE_LABELS = {
    1: "台灣小吃／台菜",
    2: "中式料理",
    3: "港式料理",
    4: "日式料理",
    5: "韓式料理",
    96: "南亞料理",
    97: "東南亞料理",
    98: "美式／歐式料理",
    99: "其他異國料理",
    100: "夜市小吃",
    101: "甜點冰品",
    102: "麵包糕點",
    103: "咖啡／茶等非酒精飲品",
    104: "酒類飲品",
    105: "燒烤／鐵板燒",
    106: "火鍋",
    107: "海鮮",
    108: "牛排",
    109: "速食",
    110: "連鎖餐飲",
    111: "吃到飽",
    112: "便當／自助餐",
    113: "牛肉麵",
    114: "粥品",
    115: "地方特產",
    116: "伴手禮",
    200: "純素飲食",
    201: "素食飲食",
    202: "清真飲食",
    203: "無麩質飲食",
    204: "健康飲食",
    254: "其他",
}
