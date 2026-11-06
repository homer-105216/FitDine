"""讀取「餐飲－觀光資訊資料庫」（沿用 BMSD_dash_demo 的 data.py），只用於 /dev/data 資料檢查頁。

用途是評估觀光資料庫能否當作健康餐店家來源：以菜色代碼與關鍵字標記 is_healthy。
結論是不適合（台南、高雄被標記的店家多為誤判），地圖改用 data/places.py 的資料。
"""

import json
from functools import lru_cache
from typing import Any

import pandas as pd

from ..config import (
    CUISINE_LABELS,
    HEALTHY_CUISINE_CODES,
    HEALTHY_KEYWORDS,
    RESTAURANT_FILE,
    SERVICE_TIME_FILE,
)
from ..time_utils import parse_time_ranges


def _first_value(items: Any, key: str) -> str:
    """安全地取得物件陣列中第一筆指定欄位，缺值時回傳空字串。"""
    if not isinstance(items, list) or not items:
        return ""
    first_item = items[0]
    return str(first_item.get(key, "")) if isinstance(first_item, dict) else str(first_item)


def _load_service_times() -> dict[str, str]:
    """將結構化營業時間整理成「名稱 HH:MM-HH:MM；…」文字。"""
    with SERVICE_TIME_FILE.open("r", encoding="utf-8-sig") as file:
        payload = json.load(file)

    lookup: dict[str, str] = {}
    for record in payload.get("RestaurantServiceTimes", []):
        ranges = []
        for period in record.get("ServiceTimes", []):
            name = str(period.get("Name") or "營業時段")
            start = str(period.get("StartTime") or "")[:5]
            end = str(period.get("EndTime") or "")[:5]
            ranges.append(f"{name} {start}-{end}".strip(" -"))
        lookup[str(record.get("RestaurantID") or "")] = "；".join(ranges)
    return lookup


def _is_healthy(name: str, description: str, cuisine_codes: list[int]) -> bool:
    """菜色代碼含健康飲食，或店名／簡介出現健康餐關鍵字。"""
    if HEALTHY_CUISINE_CODES.intersection(cuisine_codes):
        return True
    text = f"{name} {description}"
    return any(keyword in text for keyword in HEALTHY_KEYWORDS)


@lru_cache(maxsize=1)
def load_restaurants() -> tuple[pd.DataFrame, str]:
    """回傳（店家 DataFrame, 資料更新時間）。"""
    # 原始檔含 UTF-8 BOM，因此使用 utf-8-sig。
    with RESTAURANT_FILE.open("r", encoding="utf-8-sig") as file:
        payload = json.load(file)
    service_times = _load_service_times()

    records: list[dict[str, Any]] = []
    for restaurant in payload.get("Restaurants", []):
        restaurant_id = str(restaurant.get("RestaurantID") or "")
        address = restaurant.get("PostalAddress") or {}
        city = str(address.get("City") or "未標示")
        town = str(address.get("Town") or "未標示")
        name = restaurant.get("RestaurantName") or "未命名餐廳"
        description = restaurant.get("Description") or ""
        cuisine_codes = restaurant.get("CuisineClasses") or []
        service_time = restaurant.get("ServiceTimeInfo") or service_times.get(restaurant_id, "")

        records.append(
            {
                "id": restaurant_id,
                "name": name,
                "description": description,
                "city": city,
                "town": town,
                "address": f"{city}{town}{address.get('StreetAddress') or ''}",
                "lat": restaurant.get("PositionLat"),
                "lon": restaurant.get("PositionLon"),
                "telephone": _first_value(restaurant.get("Telephones"), "Tel"),
                "service_time": service_time,
                "time_ranges": parse_time_ranges(service_time),
                "cuisine_codes": cuisine_codes,
                "cuisine_labels": [CUISINE_LABELS.get(code, f"代碼 {code}") for code in cuisine_codes],
                "is_open": restaurant.get("ServiceStatus") == 1,
                "is_healthy": _is_healthy(name, description, cuisine_codes),
                "website": str(restaurant.get("WebsiteURL") or "").strip(),
                "map_url": _first_value(restaurant.get("MapURLs"), "URL"),
                "source": "觀光資訊資料庫",
            }
        )

    frame = pd.DataFrame(records)
    frame["lat"] = pd.to_numeric(frame["lat"], errors="coerce")
    frame["lon"] = pd.to_numeric(frame["lon"], errors="coerce")
    frame["search_text"] = (
        frame[["name", "address", "description"]].fillna("").agg(" ".join, axis=1).str.lower()
    )
    return frame, str(payload.get("UpdateTime", "未知"))
