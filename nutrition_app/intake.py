"""飲食紀錄的存取：單項食物（營養資料庫、手動輸入）與一整餐（便當、其它、AI）。"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import json

from .db import transaction
from .nutrition import NUTRIENT_RULES

TAIPEI = ZoneInfo("Asia/Taipei")
MEALS = ["早餐", "午餐", "晚餐", "點心"]
NUTRIENT_KEYS = list(NUTRIENT_RULES)


def today() -> date:
    return datetime.now(TAIPEI).date()


def default_meal() -> str:
    """依目前時間預選最接近的正餐（早餐 7:30、午餐 12:30、晚餐 18:30），使用者仍可自行改選。

    使用 Demo 時間（若有設定），展示時切到中午就會預選午餐。點心只在使用者手動選擇時使用。
    """
    from .demo_clock import store_now

    now = store_now()
    minutes = now.hour * 60 + now.minute
    centers = {"早餐": 7 * 60 + 30, "午餐": 12 * 60 + 30, "晚餐": 18 * 60 + 30}

    def distance(center: int) -> int:
        gap = abs(minutes - center)
        return min(gap, 24 * 60 - gap)      # 跨午夜也算距離（例如 23:00 最接近晚餐）

    return min(centers, key=lambda meal: distance(centers[meal]))


def add_log(user_id: int, *, meal: str, name: str, nutrients: dict, source: str,
            food_id: str | None = None, grams: float | None = None, log_date: date | None = None,
            restaurant_id: str | None = None, items: list[dict] | None = None) -> int:
    """新增一筆紀錄；items 為一餐的明細（見 save_meal），會一起寫入 intake_items。"""
    if meal not in MEALS:
        raise ValueError("餐別不正確")
    values = {key: float(nutrients.get(key) or 0) for key in NUTRIENT_KEYS}
    with transaction() as connection:
        cursor = connection.execute(
            f"""
            INSERT INTO intake_logs (user_id, log_date, meal, source, food_id, restaurant_id, name, grams,
                                     {", ".join(NUTRIENT_KEYS)})
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, {", ".join("?" for _ in NUTRIENT_KEYS)})
            """,
            (user_id, (log_date or today()).isoformat(), meal, source, food_id, restaurant_id, name.strip(), grams,
             *values.values()),
        )
        log_id = cursor.lastrowid
        for item in items or []:
            connection.execute(
                f"""
                INSERT INTO intake_items (log_id, grp, slot, dish_id, food_id, name, portion, unit, grams, overrides,
                                          {", ".join(NUTRIENT_KEYS)})
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, {", ".join("?" for _ in NUTRIENT_KEYS)})
                """,
                (log_id, item["group"], item.get("slot"), item["id"] if item["kind"] == "dish" else None,
                 item["id"] if item["kind"] == "food" else None, item["name"], item["portion"], item["unit"],
                 item["grams"], json.dumps(item.get("overrides") or {}, ensure_ascii=False),
                 *[float(item["nutrients"].get(key) or 0) for key in NUTRIENT_KEYS]),
            )
        return log_id


def save_meal(user_id: int, draft: dict, meal: str, name: str | None = None) -> int:
    """把「這一餐」草稿存成一筆紀錄＋明細；份數為 0 的項目不存。"""
    from .data.restaurants import get_restaurant
    from .meal_draft import counted_items, totals
    from .data.dishes import item_info

    items = []
    for item in counted_items(draft):
        info = item_info(item)
        if info:
            items.append({**item, **info})
    if not items:
        raise ValueError("這一餐還沒有任何餐點")
    restaurant = get_restaurant(draft.get("restaurant_id") or "")
    route = draft.get("route_label") or draft.get("route")
    route_label = {"bento": "便當", "other": "餐點", "ai": "AI 辨識"}.get(route, "餐點")
    names = "、".join(item["name"] for item in items[:3]) + ("等" if len(items) > 3 else "")
    title = name or (f"{restaurant['name']} {route_label}" if restaurant else f"{route_label}：{names}")
    source = route if route in {"bento", "other", "ai"} else "other"
    return add_log(user_id, meal=meal, name=title, nutrients=totals({"items": [i for i in draft["items"] if float(i.get("portion", 0)) > 0]}),
                   source=source, grams=round(sum(item["grams"] for item in items), 1),
                   restaurant_id=draft.get("restaurant_id"), items=items)


def log_items(log_id: int) -> list[dict]:
    with transaction() as connection:
        rows = connection.execute("SELECT * FROM intake_items WHERE log_id = ? ORDER BY id", (log_id,)).fetchall()
    return [dict(row) for row in rows]


def list_logs(user_id: int, log_date: date | None = None) -> list[dict]:
    with transaction() as connection:
        rows = connection.execute(
            "SELECT * FROM intake_logs WHERE user_id = ? AND log_date = ? ORDER BY id",
            (user_id, (log_date or today()).isoformat()),
        ).fetchall()
    return [dict(row) for row in rows]


def delete_log(user_id: int, log_id: int) -> bool:
    """只能刪除自己的紀錄；成功回傳 True。"""
    with transaction() as connection:
        cursor = connection.execute("DELETE FROM intake_logs WHERE id = ? AND user_id = ?", (log_id, user_id))
        return cursor.rowcount > 0


def daily_totals(user_id: int, log_date: date | None = None) -> dict:
    totals = {key: 0.0 for key in NUTRIENT_KEYS}
    for log in list_logs(user_id, log_date):
        for key in NUTRIENT_KEYS:
            totals[key] += log[key] or 0
    return totals


def daily_series(user_id: int, days: int = 7, end: date | None = None) -> list[tuple[date, dict, int]]:
    """最近 N 天每天的營養加總：[(日期, 加總, 紀錄筆數), ...]，由舊到新。"""
    end = end or today()
    start = end - timedelta(days=days - 1)
    with transaction() as connection:
        rows = connection.execute(
            f"""
            SELECT log_date, COUNT(*) AS n, {", ".join(f"SUM({key}) AS {key}" for key in NUTRIENT_KEYS)}
            FROM intake_logs WHERE user_id = ? AND log_date BETWEEN ? AND ?
            GROUP BY log_date
            """,
            (user_id, start.isoformat(), end.isoformat()),
        ).fetchall()
    by_date = {row["log_date"]: row for row in rows}
    series = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        row = by_date.get(day.isoformat())
        totals = {key: (row[key] or 0.0) if row else 0.0 for key in NUTRIENT_KEYS}
        series.append((day, totals, row["n"] if row else 0))
    return series
