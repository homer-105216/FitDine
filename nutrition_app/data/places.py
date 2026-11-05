"""健康餐店家與菜單。

觀光資訊資料庫在台南、高雄幾乎沒有健康餐店家，因此地圖搜尋使用兩個來源：
  kind = "box"     datasets/curated/healthy_restaurants.csv
                   自行整理的健康餐盒店（台南、高雄），經緯度由 scripts/geocode_restaurants.py 補上
  kind = "bureau"  datasets/raw/TainanHealthBureauRestaurants.csv
                   臺南市政府衛生局「輔導推動健康餐飲店」，資料本身已有經緯度；
                   名單包含一般餐廳、飯店、火鍋店等，不等於健康餐盒，因此分開標示
菜單：datasets/curated/menu_items.csv（店家公開的營養標示，沒有公開就留空）

檔案修改後不需要重新啟動伺服器：讀取時會比對檔案修改時間，有變動才重新載入。
"""

import math

import pandas as pd

from ..config import BUREAU_DOWNLOADED, BUREAU_FILE, BUREAU_SOURCE_URL, MENU_FILE, PLACES_FILE

_cache: dict[str, tuple[float, pd.DataFrame]] = {}
NUTRIENT_COLUMNS = ["kcal", "protein_g", "fat_g", "carbs_g", "fiber_g", "sodium_mg", "sugar_g"]


def _read(path, prepare) -> pd.DataFrame:
    mtime = path.stat().st_mtime if path.exists() else 0
    cached = _cache.get(str(path))
    if cached and cached[0] == mtime:
        return cached[1]
    frame = prepare(pd.read_csv(path, encoding="utf-8-sig", dtype=str).fillna("")) if mtime else pd.DataFrame()
    _cache[str(path)] = (mtime, frame)
    return frame


def _finish(frame: pd.DataFrame) -> pd.DataFrame:
    """兩個來源共用的欄位整理。"""
    frame = frame.copy()
    frame["lat"] = pd.to_numeric(frame["lat"], errors="coerce")
    frame["lon"] = pd.to_numeric(frame["lon"], errors="coerce")
    frame["has_geo"] = frame["lat"].notna() & frame["lon"].notna()
    frame["tag_list"] = frame["tags"].apply(lambda text: [tag for tag in text.split(";") if tag])
    frame["search_text"] = frame[["name", "address", "district", "tags"]].agg(" ".join, axis=1).str.lower()
    return frame


def _prepare_places(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()
    frame["kind"] = "box"
    return _finish(frame)


def _bureau_address(row) -> str:
    """衛生局資料的地址分成行政區、村里、街路門牌；鄉間地址（沒有路、街）需加上村里才找得到。"""
    street = row["地址-街路門牌"].replace(" ", "")
    village = row["地址-村里"] if not any(word in street for word in ("路", "街", "道")) else ""
    return f"臺南市{row['區別']}{village}{street}"


def _bureau_phone(row) -> str:
    phone = row["市話"] or row["手機"]
    return f"{phone} 分機 {row['分機']}" if row["市話"] and row["分機"] else phone


def _prepare_bureau(frame: pd.DataFrame) -> pd.DataFrame:
    places = pd.DataFrame({
        "id": "TNHB" + frame["Seq"].str.zfill(3),
        "name": frame["餐廳名稱"].str.strip(),
        "city": "臺南市",
        "district": frame["區別"],
        "address": frame.apply(_bureau_address, axis=1),
        "phone": frame.apply(_bureau_phone, axis=1),
        "hours": "",
        "tags": frame["高齡友善餐廳"].map(lambda value: "衛生局輔導;高齡友善" if value == "是" else "衛生局輔導"),
        "lat": frame["緯度"],
        "lon": frame["經度"],
        "geo_precision": "資料提供",
        "source_name": "臺南市政府衛生局（政府資料開放平臺）",
        "source_url": BUREAU_SOURCE_URL,
        "checked_date": f"{BUREAU_DOWNLOADED} 下載",
        "kind": "bureau",
    })
    return _finish(places)


def _prepare_menu(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()
    for column in NUTRIENT_COLUMNS + ["price"]:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frame


def load_places() -> pd.DataFrame:
    """兩個來源合併；任一檔案不存在時略過。"""
    frames = [frame for frame in (_read(PLACES_FILE, _prepare_places), _read(BUREAU_FILE, _prepare_bureau))
              if not frame.empty]
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames).set_index("id", drop=False)


def load_menu() -> pd.DataFrame:
    return _read(MENU_FILE, _prepare_menu)


def get_place(place_id: str) -> dict | None:
    frame = load_places()
    return frame.loc[place_id].to_dict() if place_id in frame.index else None


def menu_for(place_id: str) -> list[dict]:
    menu = load_menu()
    if menu.empty:
        return []
    return menu[menu["restaurant_id"] == place_id].to_dict("records")


def haversine_km(lat1, lon1, lat2, lon2):
    """兩點球面距離（公里）；可傳入 pandas Series。"""
    import numpy as np

    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(a))


def query_places(city: str | None = None, keyword: str = "", location: dict | None = None,
                 sort: str = "distance", kind: str | None = None) -> pd.DataFrame:
    """篩選店家並計算距離。

    city：臺南市／高雄市，None 表示全部
    kind：box（健康餐盒）／bureau（衛生局輔導），None 表示全部
    location：使用者位置 {"lat": ..., "lon": ...}；有位置時新增 distance_km 欄位
    sort：distance（有位置時依距離，沒有則依行政區）／name
    """
    frame = load_places()
    if frame.empty:
        return frame
    if city:
        frame = frame[frame["city"] == city]
    if kind:
        frame = frame[frame["kind"] == kind]
    keyword = (keyword or "").strip().lower()
    if keyword:
        frame = frame[frame["search_text"].str.contains(keyword, regex=False)]
    frame = frame.copy()
    if location and location.get("lat") is not None:
        frame["distance_km"] = haversine_km(location["lat"], location["lon"], frame["lat"], frame["lon"])
    else:
        frame["distance_km"] = math.nan
    if sort == "distance" and frame["distance_km"].notna().any():
        return frame.sort_values("distance_km", na_position="last")
    if sort == "name":
        return frame.sort_values("name")
    return frame.sort_values(["city", "district", "name"])


def format_distance(km) -> str:
    if km is None or (isinstance(km, float) and math.isnan(km)):
        return ""
    return f"{km * 1000:,.0f} m" if km < 1 else f"{km:,.1f} km"
