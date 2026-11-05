"""為健康餐店家補上經緯度（只需執行一次；新增店家後再執行即可）。

使用 OpenStreetMap 的 Nominatim 免費地址查詢服務：
  - 每秒最多查詢一次（服務使用規範），36 家店約需 1–2 分鐘
  - 只補「還沒有經緯度」的店家；加上 --force 則全部重新查詢
  - 依序嘗試：完整地址 → 去掉巷弄、之號 → 只到路名 → 店名＋城市
    geo_precision 欄位記錄最後用哪一種找到，「路段」「店名」的位置可能有數百公尺誤差

使用方式（於專案根目錄、Anaconda 環境中）：
    python scripts/geocode_restaurants.py
"""

import csv
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

CSV_FILE = Path(__file__).resolve().parent.parent / "datasets" / "curated" / "healthy_restaurants.csv"
ENDPOINT = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "nutrition-app-coursework/1.0"
# 台南、高雄範圍，避免查到同名路段在其他縣市
VIEWBOX = "119.9,23.5,120.9,22.4"


def query(text: str) -> tuple[float, float] | None:
    params = urllib.parse.urlencode({
        "q": text, "format": "json", "limit": 1, "countrycodes": "tw",
        "viewbox": VIEWBOX, "bounded": 1, "accept-language": "zh-TW",
    })
    request = urllib.request.Request(f"{ENDPOINT}?{params}", headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            results = json.load(response)
    except Exception as error:  # 網路錯誤時略過，下次執行會再試
        print(f"    查詢失敗：{error}")
        results = []
    finally:
        time.sleep(1.1)
    if not results:
        return None
    return float(results[0]["lat"]), float(results[0]["lon"])


def candidates(row: dict) -> list[tuple[str, str]]:
    """由精確到粗略的查詢字串。

    不可直接刪掉「巷」：海佃路一段158巷7號 ≠ 海佃路一段7號，會定位到錯的地方。
    """
    address = row["address"]
    no_sub_number = re.sub(r"之\d+", "", address)                 # 600之13號 → 600號（同一門牌區）
    lane = re.sub(r"(\d+巷).*$", r"\1", address) if "巷" in address else ""   # 到巷為止
    road = re.sub(r"(\d+巷|\d+號).*$", "", no_sub_number)        # 只到路名／段
    options = [("門牌", address), ("門牌", no_sub_number), ("巷弄", lane), ("路段", road),
               ("店名", f"{row['name'].split(' ')[0]} {row['city']}")]
    seen, unique = set(), []
    for precision, text in options:
        if text and text not in seen:
            seen.add(text)
            unique.append((precision, text))
    return unique


def main():
    force = "--force" in sys.argv
    with CSV_FILE.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        fields = reader.fieldnames
        rows = list(reader)

    found = 0
    for row in rows:
        if row["lat"] and row["lon"] and not force:
            continue
        print(f"{row['id']} {row['name']}")
        for precision, text in candidates(row):
            result = query(text)
            if result:
                row["lat"], row["lon"] = f"{result[0]:.6f}", f"{result[1]:.6f}"
                row["geo_precision"] = precision
                found += 1
                print(f"    {precision}：{text} → {row['lat']}, {row['lon']}")
                break
        else:
            print("    找不到，請手動在 Google 地圖查詢後填入 lat、lon")

    with CSV_FILE.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    missing = sum(1 for row in rows if not (row["lat"] and row["lon"]))
    print(f"\n本次補上 {found} 家；仍缺經緯度 {missing} 家。")


if __name__ == "__main__":
    main()
