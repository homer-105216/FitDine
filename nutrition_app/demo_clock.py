"""Demo 時間：展示時把「店家營業狀態」用的時間調到指定的星期與時刻。

- 只影響營業狀態的判斷（雷達、店家頁、到店集點是否在營業時間內）；
  飲食紀錄的日期、集點的每日上限等仍用實際時間。
- 存的是與實際時間的差距（秒），所以 Demo 時間會跟著往前走，
  「15 分鐘後休息」這類提醒一樣會倒數。
- 存在登入 session 裡，只影響目前這個瀏覽器；登出或按「恢復實際時間」就取消。
"""

import math
from datetime import datetime, timedelta

from flask import has_request_context, session

from .config import TAIPEI

SESSION_KEY = "demo_offset_s"
WEEKDAYS = ["一", "二", "三", "四", "五", "六", "日"]

# (代號, 按鈕文字, 星期 0=週一, 時刻)
PRESETS = [
    ("lunch", "平日午餐 12:00", 2, "12:00"),
    ("closing", "午休前 13:45", 2, "13:45"),
    ("dinner", "平日晚餐 18:30", 2, "18:30"),
    ("weekend", "週六午餐 12:00", 5, "12:00"),
    ("late", "深夜 23:50", 5, "23:50"),
]


def real_now() -> datetime:
    return datetime.now(TAIPEI)


def _offset() -> int:
    if not has_request_context():
        return 0
    try:
        return int(session.get(SESSION_KEY) or 0)
    except (TypeError, ValueError):
        return 0


def is_active() -> bool:
    return _offset() != 0


def store_now() -> datetime:
    """判斷店家營業狀態用的「現在」：有設定 Demo 時間就用 Demo 時間。"""
    return real_now() + timedelta(seconds=_offset())


def set_demo(weekday: int, hhmm: str) -> datetime:
    """把 Demo 時間設為本週的「星期 weekday 的 hhmm」，回傳設定後的時間。"""
    hour, minute = (int(part) for part in hhmm.split(":")[:2])
    now = real_now()
    target = (now + timedelta(days=int(weekday) - now.weekday())).replace(
        hour=hour, minute=minute, second=0, microsecond=0)
    offset = math.ceil((target - now).total_seconds())   # 無條件進位，避免顯示成前一分鐘
    session[SESSION_KEY] = offset or 1   # 0 代表沒有設定，至少差 1 秒
    return target


def set_preset(code: str) -> datetime | None:
    preset = next((p for p in PRESETS if p[0] == code), None)
    return set_demo(preset[2], preset[3]) if preset else None


def clear_demo() -> None:
    session.pop(SESSION_KEY, None)


def label(moment: datetime | None = None) -> str:
    moment = moment or store_now()
    return f"週{WEEKDAYS[moment.weekday()]} {moment:%H:%M}"
