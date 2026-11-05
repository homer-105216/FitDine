"""營養目標的判斷邏輯（Wireflow 7 營養目標、7.1 通知、7.1.1 目標達成）。

通知不另外儲存，每次依當天紀錄與時間即時產生，因此不會有過期或重複的通知。
"""

from dataclasses import dataclass
from datetime import datetime

from .intake import MEALS, TAIPEI, daily_series, list_logs
from .nutrition import NutritionTarget, summarize_intake

# 餐別提醒：超過這個時間還沒有該餐紀錄就提醒
MEAL_REMINDER_HOURS = {"早餐": 10, "午餐": 14, "晚餐": 20}
PROTEIN_REMINDER_HOUR = 17      # 傍晚之後蛋白質仍不足 70% 時提醒
PROTEIN_REMINDER_RATIO = 0.7


@dataclass
class Notification:
    kind: str        # achieved / warning / reminder / streak
    title: str
    body: str
    href: str


def is_achieved(summary: dict) -> bool:
    """今日目標達成：熱量落在目標 ±10%、蛋白質達標，且沒有營養素超過上限。"""
    return (
        summary["kcal"]["status"] == "reached"
        and summary["protein_g"]["status"] == "reached"
        and not any(item["kind"] == "limit" and item["status"] == "over" for item in summary.values())
    )


def logged_days(user_id: int, days: int = 7) -> int:
    return sum(1 for _day, _totals, count in daily_series(user_id, days) if count)


def build_notifications(user_id: int, target: NutritionTarget, now: datetime | None = None) -> list[Notification]:
    now = now or datetime.now(TAIPEI)
    logs = list_logs(user_id)
    summary = summarize_intake(logs, target)
    notes: list[Notification] = []

    if is_achieved(summary):
        notes.append(Notification("achieved", "營養目標達成！", "今天的熱量與蛋白質都達標了", "/goals/achieved"))

    # 只提醒熱量與上限型營養素（鈉、糖）；脂肪、碳水略超過目標不另外提醒，避免訊息過多
    for key, item in summary.items():
        if item["status"] == "over" and (item["kind"] == "limit" or key == "kcal"):
            what = "每日上限" if item["kind"] == "limit" else "目標"
            notes.append(Notification(
                "warning", f"{item['label']}已超過{what}",
                f"目前 {item['consumed']:,.0f} / {item['target']:,.0f} {item['unit']}，下一餐可以清淡一點", "/intake",
            ))

    logged_meals = {log["meal"] for log in logs}
    for meal in MEALS:
        hour = MEAL_REMINDER_HOURS.get(meal)
        if hour is not None and now.hour >= hour and meal not in logged_meals:
            notes.append(Notification("reminder", f"{meal}還沒記錄", "吃完記得記錄，才能掌握今天的營養", "/foods"))

    protein = summary["protein_g"]
    if now.hour >= PROTEIN_REMINDER_HOUR and protein["target"] and protein["consumed"] < protein["target"] * PROTEIN_REMINDER_RATIO:
        notes.append(Notification(
            "reminder", f"蛋白質還差 {protein['remaining']:,.0f} g",
            "晚餐可以選擇雞胸肉、魚、豆腐或蛋", "/foods",
        ))

    days = logged_days(user_id, 7)
    if days:
        notes.append(Notification("streak", f"這週已記錄 {days} / 7 天", "持續記錄，才看得出飲食的變化", "/goals"))
    return notes
