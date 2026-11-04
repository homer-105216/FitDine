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

    text_columns = ["name", "alias", "name_en", "description", "category"]
    frame[text_columns] = frame[text_columns].fillna("")
    frame["name_lower"] = frame["name"].str.lower()
    frame["search_text"] = frame[["name", "alias", "name_en"]].agg(" ".join, axis=1).str.lower()
    return frame.set_index("food_id", drop=False)


@lru_cache(maxsize=1)
def food_categories() -> list[str]:
    return sorted(load_foods()["category"].unique().tolist())


def get_food(food_id: str) -> dict | None:
    frame = load_foods()
    if food_id not in frame.index:
        return None
    return frame.loc[food_id].to_dict()


# 加工食品、點心排在原型食物之後（使用者查詢多半想找食材本身）
PROCESSED_CATEGORIES = {"加工調理食品及其他類", "糕餅點心類"}


def _alias_terms(alias: str) -> list[str]:
    return [term.strip().lower() for term in alias.replace("，", ",").split(",") if term.strip()]


def _search_rank(row, keyword: str) -> tuple:
    """排序鍵（越小越前面）：

    1. 完全符合：名稱或俗名等於關鍵字（例：「地瓜」→ 俗名為地瓜的甘藷）
    2. 原型食物優先於加工食品、點心
    3. 名稱開頭符合 > 名稱包含 > 只有俗名／英文名包含
    4. 名稱含「平均值」者優先（資料庫中多個樣品的代表值）
    5. 俗名中關鍵字越前面越優先，再依名稱長度（較短較精準）
    """
    name = row["name_lower"]
    terms = _alias_terms(row["alias"])
    exact = name == keyword or name.replace("平均值", "") == keyword or keyword in terms
    if name.startswith(keyword):
        tier = 0
    elif keyword in name:
        tier = 1
    else:
        tier = 2
    alias_position = terms.index(keyword) if keyword in terms else 99
    return (
        0 if exact else 1,
        1 if row["category"] in PROCESSED_CATEGORIES else 0,
        tier,
        0 if "平均值" in name else 1,
        alias_position,
        len(name),
    )


def search_foods(keyword: str = "", category: str | None = None, limit: int | None = None) -> pd.DataFrame:
    """依名稱／俗名／英文名關鍵字與食品分類篩選食材，並依 _search_rank 排序。"""
    frame = load_foods()
    if category:
        frame = frame[frame["category"] == category]
    keyword = (keyword or "").strip().lower()
    if keyword:
        frame = frame[frame["search_text"].str.contains(keyword, regex=False)]
        order = sorted(frame.index, key=lambda food_id: _search_rank(frame.loc[food_id], keyword))
        frame = frame.loc[order]
    else:
        frame = frame.sort_values(["category", "name"])
    return frame.head(limit) if limit else frame
