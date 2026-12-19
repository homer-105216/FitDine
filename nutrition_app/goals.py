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
            notes.append(Notification("reminder", f"{meal}還沒記錄", "吃完記得記錄，才能掌握今天的營養", "/intake"))

    protein = summary["protein_g"]
    if now.hour >= PROTEIN_REMINDER_HOUR and protein["target"] and protein["consumed"] < protein["target"] * PROTEIN_REMINDER_RATIO:
        notes.append(Notification(
            "reminder", f"蛋白質還差 {protein['remaining']:,.0f} g",
            "晚餐可以選擇雞胸肉、魚、豆腐或蛋", "/intake",
        ))

    days = logged_days(user_id, 7)
    if days:
        notes.append(Notification("streak", f"這週已記錄 {days} / 7 天", "持續記錄，才看得出飲食的變化", "/goals"))
    return notes


# --------------------------------------------------------------------------
# F5 營養狀態吉祥物：只依「當天」判斷，不累積、不進化
# --------------------------------------------------------------------------
KCAL_OVER_RATIO = 1.10
MASCOTS = {
    "tired_pig": ("熱量過高", "/assets/mascot/tired_pig"),
    "evolved": ("目標達成", "/assets/mascot/evolved"),
    "baby": ("成長中", "/assets/mascot/baby"),
}


@dataclass
class MascotState:
    kind: str        # tired_pig／evolved／baby
    label: str
    message: str
    gif: str
    png: str


def mascot_state(summary: dict, has_logs: bool = True) -> MascotState:
    """依序判斷：熱量 > 目標 110% → 疲憊小豬；今日目標達成 → 進化怪獸；其餘 → 初階小怪獸。"""
    kcal = summary["kcal"]
    if kcal["target"] and kcal["consumed"] > kcal["target"] * KCAL_OVER_RATIO:
        kind = "tired_pig"
        message = f"小心啦！今天已超過熱量目標 {kcal['consumed'] - kcal['target']:,.0f} kcal"
    elif has_logs and is_achieved(summary):
        kind = "evolved"
        message = "太棒了！今天營養很均衡，怪獸進化了！"
    else:
        kind = "baby"
        over = [item["label"] for item in summary.values() if item["kind"] == "limit" and item["status"] == "over"]
        protein = summary["protein_g"]
        if not has_logs:
            message = "今天還沒有紀錄喔"
        elif over:
            message = f"{'、'.join(over)}已超過上限，下一餐清淡一點"
        elif protein["status"] != "reached" and protein["remaining"]:
            message = f"還差蛋白質 {protein['remaining']:,.0f} g"
        elif kcal["status"] == "remaining":
            message = f"還可以吃 {kcal['remaining']:,.0f} kcal"
        else:
            message = "繼續保持！"
    label, base = MASCOTS[kind]
    return MascotState(kind, label, message, f"{base}.gif", f"{base}.png")


def today_mascot(user_id: int, target: NutritionTarget) -> MascotState:
    logs = list_logs(user_id)
    return mascot_state(summarize_intake(logs, target), bool(logs))
