"""營業時間文字解析（沿用 BMSD_dash_demo 的 time_utils.py，只保留本專案用到的部分）。"""

import re


def parse_time_ranges(service_time: str) -> list[tuple[float, float]]:
    """從營業時間文字擷取開始與結束時間（小時，含小數）。"""
    if not service_time:
        return []
    if "24小時" in service_time:
        return [(0.0, 24.0)]

    # 統一全形冒號與各式連接符號，處理不同機關提供的文字格式。
    normalized = (
        service_time.replace("：", ":")
        .replace("–", "-")
        .replace("—", "-")
        .replace("~", "-")
        .replace("～", "-")
    )
    matches = re.findall(r"(?<!\d)(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})", normalized)
    ranges: list[tuple[float, float]] = []
    for start_hour, start_minute, end_hour, end_minute in matches:
        start = int(start_hour) + int(start_minute) / 60
        end = int(end_hour) + int(end_minute) / 60
        if start <= 24 and end <= 24 and start != end:
            ranges.append((start, end))
    return ranges
