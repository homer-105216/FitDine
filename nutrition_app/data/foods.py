"""讀取前處理後的食材營養寬表（datasets/processed/foods.csv）。"""

from functools import lru_cache

import pandas as pd

from ..config import FOOD_TABLE_FILE, NUTRIENT_FIELDS


@lru_cache(maxsize=1)
def load_foods() -> pd.DataFrame:
    """回傳一個食材一列的營養表，營養數值皆為每 100 克。"""
    if not FOOD_TABLE_FILE.exists():
        raise FileNotFoundError(
            f"找不到 {FOOD_TABLE_FILE}，請先執行 python scripts/build_food_table.py"
        )
    frame = pd.read_csv(FOOD_TABLE_FILE, encoding="utf-8-sig", dtype={"food_id": str})
    for column in list(NUTRIENT_FIELDS.values()) + ["serving_g", "waste_rate"]:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")

    text_columns = ["name", "alias", "name_en"]
    frame[text_columns] = frame[text_columns].fillna("")
    frame["search_text"] = frame[text_columns].agg(" ".join, axis=1).str.lower()
    return frame


def search_foods(keyword: str = "", category: str | None = None) -> pd.DataFrame:
    """依名稱／俗名／英文名關鍵字與食品分類篩選食材。"""
    frame = load_foods()
    if category:
        frame = frame[frame["category"] == category]
    keyword = (keyword or "").strip().lower()
    if keyword:
        frame = frame[frame["search_text"].str.contains(keyword, regex=False)]
    return frame
