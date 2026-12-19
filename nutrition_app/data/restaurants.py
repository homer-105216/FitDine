"""高雄健康餐廳資料（datasets/curated/kaohsiung_healthy_restaurants.csv）。

由 scripts/build_restaurants.py 整理原始資料產生；欄位：
  id（KH001…）、name、district、category、address、phone、lat、lon、
  mon…sun（每天的營業時間文字）、rating、reviews、place_id（Google 地圖）
檔案修改後不需要重新啟動伺服器：讀取時會比對檔案修改時間，有變動才重新載入。
"""

from datetime import datetime
from urllib.parse import quote

import numpy as np
import pandas as pd

from ..config import RESTAURANT_FILE, TAIPEI
from ..time_utils import opening_status

DAY_COLUMNS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
DAY_LABELS = ["週一", "週二", "週三", "週四", "週五", "週六", "週日"]
WALK_M_PER_MIN = 80
_cache: dict[str, object] = {"mtime": None, "frame": pd.DataFrame()}


def load_restaurants() -> pd.DataFrame:
    path = RESTAURANT_FILE
    mtime = path.stat().st_mtime if path.exists() else None
    if mtime is None:
        return pd.DataFrame()
    if _cache["mtime"] != mtime:
        frame = pd.read_csv(path, encoding="utf-8-sig", dtype=str).fillna("")
        frame["lat"] = pd.to_numeric(frame["lat"], errors="coerce")
        frame["lon"] = pd.to_numeric(frame["lon"], errors="coerce")
        frame["rating"] = pd.to_numeric(frame["rating"], errors="coerce")
        frame["reviews"] = pd.to_numeric(frame["reviews"], errors="coerce").fillna(0).astype(int)
        frame["search_text"] = frame[["name", "district", "category"]].agg(" ".join, axis=1).str.lower()
        _cache.update(mtime=mtime, frame=frame.set_index("id", drop=False))
    return _cache["frame"]


def categories() -> list[str]:
    frame = load_restaurants()
    return frame["category"].value_counts().index.tolist() if len(frame) else []


def districts() -> list[str]:
    frame = load_restaurants()
    return frame["district"].value_counts().index.tolist() if len(frame) else []


def district_center(district: str) -> tuple[float, float] | None:
    frame = load_restaurants()
    group = frame[frame["district"] == district]
    return (float(group["lat"].mean()), float(group["lon"].mean())) if len(group) else None


def data_center() -> tuple[float, float]:
    frame = load_restaurants()
    return float(frame["lat"].mean()), float(frame["lon"].mean())


def week_hours(row) -> list[str]:
    return [row[column] for column in DAY_COLUMNS]


def status_for(row, now: datetime | None = None) -> dict:
    return opening_status(week_hours(row), now or datetime.now(TAIPEI))


def get_restaurant(restaurant_id: str) -> dict | None:
    frame = load_restaurants()
    return frame.loc[restaurant_id].to_dict() if restaurant_id in frame.index else None


def maps_url(row) -> str:
    """Google 地圖導航連結（以 Place ID 指定店家）。"""
    return ("https://www.google.com/maps/search/?api=1&query=" + quote(row["name"])
            + "&query_place_id=" + quote(row["place_id"]))


def distance_m(lat1, lon1, lat2, lon2):
    """Haversine 距離（公尺）；可傳入 pandas Series。"""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6_371_000 * 2 * np.arcsin(np.sqrt(a))


def bearing_deg(lat1, lon1, lat2, lon2):
    """從 (lat1, lon1) 指向 (lat2, lon2) 的方位角，0° 為正北、順時針。"""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    x = np.sin(lon2 - lon1) * np.cos(lat2)
    y = np.cos(lat1) * np.sin(lat2) - np.sin(lat1) * np.cos(lat2) * np.cos(lon2 - lon1)
    return (np.degrees(np.arctan2(x, y)) + 360) % 360


def nearby_open(lat: float, lon: float, radius_m: float, *, categories_: list[str] | None = None,
                sort_by: str = "distance", now: datetime | None = None) -> pd.DataFrame:
    """半徑內「現在營業中」的店家（含即將休息），依距離或評分排序。

    營業時間未提供或休息中的店家不列入。
    回傳欄位另含 distance_m、bearing_deg、walk_min、status、closes_at、minutes_left。
    """
    frame = load_restaurants()
    if frame.empty:
        return frame
    frame = frame.copy()
    if categories_:
        frame = frame[frame["category"].isin(categories_)]
    frame["distance_m"] = distance_m(lat, lon, frame["lat"], frame["lon"])
    frame = frame[frame["distance_m"] <= radius_m]
    now = now or datetime.now(TAIPEI)
    statuses = [status_for(row, now) for _, row in frame.iterrows()]
    frame["status"] = [s["status"] for s in statuses]
    frame["closes_at"] = [s.get("closes_at", "") for s in statuses]
    frame["minutes_left"] = [s.get("minutes_left", 0) for s in statuses]
    frame = frame[frame["status"].isin(["open", "closing"])].copy()
    frame["bearing_deg"] = bearing_deg(lat, lon, frame["lat"], frame["lon"])
    frame["walk_min"] = (frame["distance_m"] / WALK_M_PER_MIN).round().astype(int).clip(lower=1)
    if sort_by == "rating":
        # 評分高 → 評論數多 → 距離近；沒有評分的排最後
        return frame.sort_values(["rating", "reviews", "distance_m"], ascending=[False, False, True], na_position="last")
    return frame.sort_values("distance_m")


def next_opening(lat: float, lon: float, radius_m: float, now: datetime | None = None) -> dict | None:
    """半徑內最快開門的店（目前沒有營業中的店時提示用）。"""
    frame = load_restaurants()
    if frame.empty:
        return None
    now = now or datetime.now(TAIPEI)
    frame = frame[distance_m(lat, lon, frame["lat"], frame["lon"]) <= radius_m]
    best = None
    for _, row in frame.iterrows():
        status = status_for(row, now)
        if status["status"] == "closed" and status.get("opens_at"):
            if best is None or status["opens_in"] < best[1]["opens_in"]:
                best = (row, status)
    return {"name": best[0]["name"], **best[1]} if best else None


def format_distance(meters: float) -> str:
    return f"{meters:,.0f} m" if meters < 1000 else f"{meters / 1000:,.1f} km"
