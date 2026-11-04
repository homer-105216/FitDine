"""飲食紀錄的存取（Wireflow 8 今日攝取、8.1 加入今日紀錄）。"""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from .db import transaction
from .nutrition import NUTRIENT_RULES

TAIPEI = ZoneInfo("Asia/Taipei")
MEALS = ["早餐", "午餐", "晚餐", "點心"]
NUTRIENT_KEYS = list(NUTRIENT_RULES)


def today() -> date:
    return datetime.now(TAIPEI).date()


def default_meal() -> str:
    """依目前時間猜測餐別，作為表單預設值。"""
    hour = datetime.now(TAIPEI).hour
    if 4 <= hour < 10:
        return "早餐"
    if 10 <= hour < 14:
        return "午餐"
    if 17 <= hour < 21:
        return "晚餐"
    return "點心"


def add_log(user_id: int, *, meal: str, name: str, nutrients: dict, source: str,
            food_id: str | None = None, grams: float | None = None, log_date: date | None = None) -> int:
    if meal not in MEALS:
        raise ValueError("餐別不正確")
    values = {key: float(nutrients.get(key) or 0) for key in NUTRIENT_KEYS}
    with transaction() as connection:
        cursor = connection.execute(
            f"""
            INSERT INTO intake_logs (user_id, log_date, meal, source, food_id, name, grams, {", ".join(NUTRIENT_KEYS)})
            VALUES (?, ?, ?, ?, ?, ?, ?, {", ".join("?" for _ in NUTRIENT_KEYS)})
            """,
            (user_id, (log_date or today()).isoformat(), meal, source, food_id, name.strip(), grams,
             *values.values()),
        )
        return cursor.lastrowid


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
