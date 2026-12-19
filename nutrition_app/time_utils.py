"""營業時間解析與營業狀態判斷。

每家店有 7 欄營業時間（週一到週日），每欄的寫法：
  "11:00–19:30"                    單一時段
  "11:00–13:00, 17:00–19:00"       多個時段（逗號分隔）
  "公休"                           當天不營業
  ""                               未提供（原資料為「（未提供）」）
連接符號可能是 en dash「–」或一般「-」。

判斷方式：把一整週的時段攤成「從週一 00:00 起算的分鐘數」，
  - 結束時間 ≤ 開始時間視為跨夜（例如 11:00–00:30 延伸到隔天 00:30）
  - 前後相連的時段合併（例如週六 11:00–00:00 接週日 00:00–07:00 視為同一段）
  - 週日深夜跨到週一的時段也會被算進去（一週頭尾相接）
"""

import re
from datetime import datetime

WEEK_MINUTES = 7 * 24 * 60
DAY_MINUTES = 24 * 60
CLOSING_SOON_MINUTES = 30      # 離休息 30 分鐘內顯示「即將休息」

_RANGE = re.compile(r"(\d{1,2}):(\d{2})\s*[-–—~～]\s*(\d{1,2}):(\d{2})")


def parse_day(text: str | None) -> list[tuple[int, int]] | None:
    """解析一天的營業時間，回傳 [(開始分鐘, 結束分鐘), ...]。

    公休回傳空清單；未提供回傳 None。結束分鐘可能大於 1440（跨夜）。
    """
    text = (text or "").strip()
    if not text or text in {"（未提供）", "未提供"}:
        return None
    if "公休" in text or "休息" in text:
        return []
    if "24 小時" in text or "24小時" in text:
        return [(0, DAY_MINUTES)]
    ranges = []
    for start_h, start_m, end_h, end_m in _RANGE.findall(text.replace("：", ":")):
        start = int(start_h) * 60 + int(start_m)
        end = int(end_h) * 60 + int(end_m)
        if end <= start:
            end += DAY_MINUTES
        ranges.append((start, end))
    return ranges


def week_intervals(days: list[str | None]) -> list[tuple[int, int]] | None:
    """7 天的文字 → 一週的營業區間（分鐘，已排序、相連者合併）。

    只要有任何一天未提供就回傳 None（無法確認是否營業）。
    """
    parsed = [parse_day(text) for text in days]
    if any(day is None for day in parsed):
        return None
    intervals = sorted((index * DAY_MINUTES + start, index * DAY_MINUTES + end)
                       for index, day in enumerate(parsed) for start, end in day)
    merged: list[list[int]] = []
    for start, end in intervals:
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    # 週日深夜延伸到週一 00:00 之後、且與週一第一段相接時合併
    if len(merged) > 1 and merged[-1][1] >= WEEK_MINUTES + merged[0][0]:
        last = merged.pop()
        merged[0] = [last[0] - WEEK_MINUTES, max(merged[0][1], last[1] - WEEK_MINUTES)]
        merged.sort()
    return [(start, end) for start, end in merged]


def week_minute(now: datetime) -> int:
    return now.weekday() * DAY_MINUTES + now.hour * 60 + now.minute


def _clock(minutes: int) -> str:
    minutes %= DAY_MINUTES
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def opening_status(days: list[str | None], now: datetime) -> dict:
    """回傳營業狀態。

    status：open（營業中）／closing（30 分鐘內休息）／closed（休息中）／unknown（時間未提供）
    closes_at：今天這段營業的結束時間（"HH:MM"）；minutes_left：距離休息幾分鐘
    opens_at：下一次開始營業的時間（"HH:MM"）；opens_in：還要幾分鐘；opens_day_offset：0 今天、1 明天…
    minutes_since_close：最近一次休息到現在幾分鐘（集點時判斷「剛用完餐」用）
    """
    intervals = week_intervals(days)
    if intervals is None:
        return {"status": "unknown"}
    if not intervals:
        return {"status": "closed", "opens_at": None}
    current = week_minute(now)
    for start, end in intervals:
        for shift in (0, WEEK_MINUTES, -WEEK_MINUTES):
            if start + shift <= current < end + shift:
                left = end + shift - current
                return {
                    "status": "closing" if left <= CLOSING_SOON_MINUTES else "open",
                    "closes_at": _clock(end), "minutes_left": left,
                }
    # 休息中：找下一段開始、上一段結束
    upcoming = min(((start - current) % WEEK_MINUTES, start) for start, _ in intervals)
    since = min((current - end) % WEEK_MINUTES for _, end in intervals)
    opens_in, start = upcoming
    return {
        "status": "closed",
        "opens_at": _clock(start), "opens_in": opens_in,
        "opens_day_offset": (current % DAY_MINUTES + opens_in) // DAY_MINUTES,
        "minutes_since_close": since,
    }
