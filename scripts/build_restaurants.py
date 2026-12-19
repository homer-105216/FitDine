"""整理高雄健康餐廳資料。

讀取 datasets/raw/kaohsiung_healthy_restaurants_source.csv（原檔名「Healthy Meal Restaurant List.xlsx - 餐廳資料.csv」），
改成程式使用的英文欄位、修正已確認的營業時間錯誤，輸出 datasets/curated/kaohsiung_healthy_restaurants.csv。

執行：python scripts/build_restaurants.py
"""

from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
SOURCE = BASE_DIR / "datasets" / "raw" / "kaohsiung_healthy_restaurants_source.csv"
OUTPUT = BASE_DIR / "datasets" / "curated" / "kaohsiung_healthy_restaurants.csv"

DAYS = ["週一", "週二", "週三", "週四", "週五", "週六", "週日"]
DAY_COLUMNS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]

# 原始資料的營業時間錯誤（2026-12-19 由組員依 Google 地圖確認）：{ID: {星期: 正確時間}}
HOURS_FIXES = {
    3: {"週日": "10:50–19:30"},                          # 菜菜舒肥健康餐：原為 10:50–07:15
    174: {"週六": "11:00–00:00", "週日": "00:00–07:00"},  # 日日輕食餐盒：原為週六 11:00–07:00、週日公休
}


def main() -> None:
    frame = pd.read_csv(SOURCE, encoding="utf-8-sig", dtype=str).fillna("")
    for restaurant_id, fixes in HOURS_FIXES.items():
        for day, hours in fixes.items():
            frame.loc[frame["ID"] == str(restaurant_id), day] = hours

    output = pd.DataFrame({
        "id": "KH" + frame["ID"].str.zfill(3),
        "name": frame["店名（含分店）"].str.strip(),
        "district": frame["行政區"],
        "category": frame["類別"],
        "address": frame["地址"],
        "phone": frame["電話"].replace("（未提供）", ""),
        "lat": frame["緯度"],
        "lon": frame["經度"],
        **{column: frame[day].replace("（未提供）", "") for day, column in zip(DAYS, DAY_COLUMNS)},
        "rating": frame["Google 評分"],
        "reviews": frame["評論數"].str.replace(r"\.0$", "", regex=True),
        "place_id": frame["Place ID"],
    })
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(OUTPUT, index=False, encoding="utf-8-sig")
    print(f"輸出 {len(output)} 家 → {OUTPUT.relative_to(BASE_DIR)}")


if __name__ == "__main__":
    main()
