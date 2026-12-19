"""檢查便當菜色與常見餐點的配方。

  - 每個 food_id 都要存在於 datasets/processed/foods.csv
  - 印出每道菜 1 單位的熱量、蛋白質、鈉，方便對照市售便當的營養標示調整配方

執行：python scripts/check_bento_dishes.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nutrition_app.data.dishes import dish_per_100g, load_dishes  # noqa: E402
from nutrition_app.data.foods import load_foods  # noqa: E402


def main() -> int:
    foods = load_foods()
    dishes = load_dishes()
    missing = [(row["dish_id"], food_id) for _, row in dishes.iterrows()
               for food_id, _ in row["components"] if food_id not in foods.index]
    for dish_id, food_id in missing:
        print(f"[錯誤] {dish_id} 的食材 {food_id} 不在 foods.csv")
    print(f"{'編號':<5}{'菜色':<10}{'1 單位':>12}{'熱量 kcal':>10}{'蛋白質 g':>9}{'鈉 mg':>8}")
    for _, row in dishes.iterrows():
        per100 = dish_per_100g(row.to_dict())
        factor = row["unit_g"] / 100
        print(f"{row['dish_id']:<5}{row['name']:<10}{row['unit']:>4} {row['unit_g']:>5.0f} g"
              f"{per100['kcal'] * factor:>10.0f}{per100['protein_g'] * factor:>9.1f}{per100['sodium_mg'] * factor:>8.0f}")
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
