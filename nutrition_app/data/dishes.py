"""便當菜色與常見餐點（F3、F4）。

  datasets/curated/bento_dishes.csv   便當菜色（分頁：主食／主菜／配菜／湯品）
  datasets/curated/common_meals.csv   常見外食（分頁：早午餐／麵食／輕食／飯類），「其它」頁使用

食藥署資料多為生鮮食材，沒有「滷排骨」這類成品，所以每道菜以「每 100 g 成品由哪些食材組成」定義：
  recipe = "food_id:克數;food_id:克數"，克數加總不到 100 g 的部分視為水（例如湯品）
  extra_sodium_mg = 每 100 g 成品額外的調味鈉
份量：拉桿的份數 × unit_g（1 單位的克數）。配方與單位克數皆為初步估算。
"""

import math
from functools import lru_cache

import pandas as pd

from ..config import DISH_FILE, MEAL_FILE
from ..nutrition import NUTRIENT_RULES
from .foods import get_food, load_foods

NUTRIENT_KEYS = list(NUTRIENT_RULES)
OIL_FOOD_ID = "M1100101"    # 大豆油：成分面板的「用油」拉桿調整這一項

# 調整攝取狀況頁的分區：代碼 → (名稱, 圖示, 預設單位)，順序即畫面順序
GROUPS = {
    "飯麵": ("飯／麵（主食）", "🍚", "碗"),
    "蔬菜": ("菜（蔬菜）", "🥬", "份"),
    "肉": ("肉類", "🍖", "份"),
    "魚": ("魚（海鮮）", "🐟", "份"),
    "蛋豆": ("蛋、豆製品", "🥚", "份"),
    "水果": ("水果", "🍎", "份"),
    "湯": ("湯品", "🥣", "碗"),
    "其他": ("其他餐點", "🍽️", "份"),
}
# 元件 id 用的英文代碼（Dash 的 pattern-matching id 用中文時，按鈕觸發會對不上）
GROUP_KEYS = {"飯麵": "grain", "蔬菜": "veg", "肉": "meat", "魚": "fish", "蛋豆": "eggbean", "水果": "fruit",
              "湯": "soup", "其他": "other"}
GROUP_BY_KEY = {key: group for group, key in GROUP_KEYS.items()}
BENTO_TABS = ["主食", "主菜", "配菜", "湯品"]
MEAL_TABS = ["早午餐", "麵食", "輕食", "飯類"]

# 營養資料庫食材 → 分區（依食藥署食品分類）
CATEGORY_GROUPS = {
    "穀物類": "飯麵", "澱粉類": "飯麵",
    "蔬菜類": "蔬菜", "菇類": "蔬菜", "藻類": "蔬菜",
    "肉類": "肉", "蛋類": "蛋豆", "豆類": "蛋豆",
    "魚貝類": "魚",
    "水果類": "水果",
}
FOOD_UNIT = ("份", 100)     # 營養資料庫食材：1 份 = 100 g


def _parse_recipe(text: str) -> list[tuple[str, float]]:
    parts = []
    for chunk in (text or "").split(";"):
        food_id, _, grams = chunk.strip().partition(":")
        if food_id and grams:
            parts.append((food_id.strip(), float(grams)))
    return parts


def _read(path, source: str) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    frame = pd.read_csv(path, encoding="utf-8-sig", dtype=str).fillna("")
    frame["unit_g"] = frame["unit_g"].astype(float)
    frame["extra_sodium_mg"] = pd.to_numeric(frame["extra_sodium_mg"], errors="coerce").fillna(0)
    frame["components"] = frame["recipe"].apply(_parse_recipe)
    frame["source"] = source
    return frame


@lru_cache(maxsize=1)
def load_dishes() -> pd.DataFrame:
    frame = pd.concat([_read(DISH_FILE, "bento"), _read(MEAL_FILE, "meal")], ignore_index=True)
    return frame.set_index("dish_id", drop=False)


def get_dish(dish_id: str) -> dict | None:
    frame = load_dishes()
    return frame.loc[dish_id].to_dict() if dish_id in frame.index else None


def dishes_for(tab: str | None = None, group: str | None = None, keyword: str = "") -> list[dict]:
    frame = load_dishes()
    if tab:
        frame = frame[frame["tab"] == tab]
    if group:
        frame = frame[frame["group"] == group]
    if keyword:
        frame = frame[frame["name"].str.contains(keyword.strip(), regex=False)]
    return frame.to_dict("records")


def food_group(food: dict) -> str:
    return CATEGORY_GROUPS.get(food.get("category", ""), "其他")


def _value(row: dict, key: str) -> float:
    try:
        number = float(row.get(key))
    except (TypeError, ValueError):
        return 0.0
    return 0.0 if math.isnan(number) else number


def dish_per_100g(dish: dict, overrides: dict | None = None) -> dict:
    """每 100 g 成品的營養素；overrides 為成分面板的調整：

      {food_id: 倍數}  某項食材的用量倍數（0–2）
      {"oil": 倍數}    用油倍數（只影響大豆油）
      {"salt": 倍數}   調味鈉倍數（0.5 清淡／1 一般／1.5 重口味）
    """
    overrides = overrides or {}
    foods = load_foods()
    totals = {key: 0.0 for key in NUTRIENT_KEYS}
    for food_id, grams in dish["components"]:
        if food_id not in foods.index:
            continue
        factor = overrides.get("oil", 1.0) if food_id == OIL_FOOD_ID else overrides.get(food_id, 1.0)
        row = foods.loc[food_id]
        for key in NUTRIENT_KEYS:
            totals[key] += _value(row, key) * grams * float(factor) / 100
    totals["sodium_mg"] += dish["extra_sodium_mg"] * float(overrides.get("salt", 1.0))
    return totals


def item_info(item: dict) -> dict | None:
    """草稿中的一項（菜色或食材）→ 名稱、單位、克數、營養素。"""
    portion = float(item.get("portion", 1) or 0)
    if item["kind"] == "dish":
        dish = get_dish(item["id"])
        if dish is None:
            return None
        grams = portion * dish["unit_g"]
        per100 = dish_per_100g(dish, item.get("overrides"))
        name, unit, unit_g, icon = dish["name"], dish["unit"], dish["unit_g"], dish["icon"]
    else:
        food = get_food(item["id"])
        if food is None:
            return None
        unit, unit_g = FOOD_UNIT
        grams = portion * unit_g
        per100 = {key: _value(food, key) for key in NUTRIENT_KEYS}
        name, icon = food["name"], GROUPS[item["group"]][1]
    nutrients = {key: round(value * grams / 100, 1) for key, value in per100.items()}
    return {"name": name, "unit": unit, "unit_g": unit_g, "grams": round(grams, 1), "icon": icon,
            "nutrients": nutrients}
