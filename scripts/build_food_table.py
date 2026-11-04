"""將食藥署「食品營養成分資料集」由長格式轉為寬表。

原始資料每一列是「一個食材 × 一個分析項」（約 23 萬列、100 多種分析項），
本程式只保留 config.NUTRIENT_FIELDS 中 App 會用到的營養素，
輸出為「一個食材一列」的 datasets/processed/foods.csv（數值皆為每 100 克）。

使用方式（於專案根目錄）：
    python scripts/build_food_table.py
"""

import csv
import importlib.util
import json
import re
from pathlib import Path

# 直接載入 config.py，不經過套件 __init__，因此執行本程式不需要安裝 Dash。
_CONFIG_PATH = Path(__file__).resolve().parent.parent / "nutrition_app" / "config.py"
_spec = importlib.util.spec_from_file_location("nutrition_config", _CONFIG_PATH)
config = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(config)

FOOD_RAW_FILE = config.FOOD_RAW_FILE
FOOD_TABLE_FILE = config.FOOD_TABLE_FILE
NUTRIENT_FIELDS = config.NUTRIENT_FIELDS

BASE_COLUMNS = {
    "整合編號": "food_id",
    "食品分類": "category",
    "樣品名稱": "name",
    "俗名": "alias",
    "樣品英文名稱": "name_en",
    "內容物描述": "description",
    "廢棄率": "waste_rate",
}


def to_number(value):
    """原始數值為含空白的字串，缺值為 null；轉成 float 或空字串。"""
    if value is None:
        return ""
    text = str(value).strip()
    try:
        return float(text)
    except ValueError:
        return ""


def parse_unit_weight(value):
    """「每單位重」格式如 '150.0克'；0 克視為未提供。"""
    match = re.search(r"[\d.]+", str(value or ""))
    weight = float(match.group()) if match else 0.0
    return weight if weight > 0 else ""


def main():
    with FOOD_RAW_FILE.open("r", encoding="utf-8-sig") as file:
        rows = json.load(file)

    foods: dict[str, dict] = {}
    for row in rows:
        food_id = row.get("整合編號")
        if not food_id:
            continue
        food = foods.get(food_id)
        if food is None:
            food = {target: (row.get(source) or "").strip() for source, target in BASE_COLUMNS.items()}
            food["serving_g"] = parse_unit_weight(row.get("每單位重"))
            food.update({target: "" for target in NUTRIENT_FIELDS.values()})
            foods[food_id] = food

        target = NUTRIENT_FIELDS.get(row.get("分析項"))
        if target:
            food[target] = to_number(row.get("每100克含量"))

    columns = list(BASE_COLUMNS.values()) + ["serving_g"] + list(NUTRIENT_FIELDS.values())
    FOOD_TABLE_FILE.parent.mkdir(parents=True, exist_ok=True)
    # 使用 utf-8-sig，讓 Excel 直接開啟也不會亂碼。
    with FOOD_TABLE_FILE.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(foods.values())

    print(f"原始 {len(rows):,} 列 → 食材 {len(foods):,} 筆，輸出至 {FOOD_TABLE_FILE}")


if __name__ == "__main__":
    main()
