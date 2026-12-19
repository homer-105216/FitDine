"""集中管理資料路徑、營養欄位對照與分類名稱。"""

from pathlib import Path
from zoneinfo import ZoneInfo

APP_TITLE = "FitDine"
APP_TAGLINE = "健康餐查詢與營養管理"
THEME_COLOR = "#2e5e3e"   # Wireflow 主色（深綠），同時用於 PWA 狀態列

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "datasets" / "raw"
PROCESSED_DIR = BASE_DIR / "datasets" / "processed"

# 原始資料：食藥署 食品營養成分資料集（長格式，> 100 MB，不進 git）
FOOD_RAW_FILE = RAW_DIR / "FoodNutrition.json"

# 使用者資料（SQLite，不納入版本控制）
INSTANCE_DIR = BASE_DIR / "instance"
DB_FILE = INSTANCE_DIR / "app.db"
SECRET_KEY_FILE = INSTANCE_DIR / "secret_key"
SESSION_DAYS = 30

# 自行整理的資料
CURATED_DIR = BASE_DIR / "datasets" / "curated"
RESTAURANT_FILE = CURATED_DIR / "kaohsiung_healthy_restaurants.csv"   # 高雄健康餐廳（scripts/build_restaurants.py）
DISH_FILE = CURATED_DIR / "bento_dishes.csv"                          # 便當菜色配方
MEAL_FILE = CURATED_DIR / "common_meals.csv"                          # 常見外食配方
REWARD_FILE = CURATED_DIR / "rewards.csv"                             # 集點優惠（展示用）

TAIPEI = ZoneInfo("Asia/Taipei")

# 雷達的預設位置：無法定位或不在高雄時使用（捷運美麗島站）
DEFAULT_LOCATION = {"lat": 22.6313, "lon": 120.3020, "label": "美麗島站"}
FAR_AWAY_M = 30_000          # 離資料範圍中心超過 30 km 視為不在高雄

# 前處理後資料（由 scripts/build_food_table.py 產生）
FOOD_TABLE_FILE = PROCESSED_DIR / "foods.csv"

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
