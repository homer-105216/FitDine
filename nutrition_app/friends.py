"""交友系統（Wireflow 9 社交、9.1 好友排名）。

- 加好友：輸入對方的好友代碼或註冊 Email，對方同意後成為好友
- 隱私：好友只看得到名字、本週達成分數與記錄天數，看不到飲食明細與身體資料
- 排名分數（0–100）：最近 7 天每日分數的平均，未記錄的日子為 0
    每日分數 = （熱量接近度 + 蛋白質達成度）÷ 2
    熱量接近度 = 100 − |實際 ÷ 目標 − 1| × 100（最低 0），越接近目標越高，吃太多或太少都扣分
    蛋白質達成度 = min(實際 ÷ 目標, 1) × 100
"""

import secrets
import sqlite3
from dataclasses import dataclass

from .auth import get_email, normalize_email
from .db import transaction
from .goals import logged_days
from .intake import daily_series
from .nutrition import summarize_intake
from .profiles import get_current_target, get_profile

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # 去掉易混淆的 0 O 1 I
CODE_LENGTH = 6
WEEK_DAYS = 7


@dataclass
class Member:
    user_id: int
    name: str
    code: str


@dataclass
class WeeklyStats:
    score: int            # 0–100
    achieved_days: int    # 熱量與蛋白質皆達標的天數
    logged_days: int


# --------------------------------------------------------------------------
# 好友代碼與使用者顯示名稱
# --------------------------------------------------------------------------
def get_friend_code(user_id: int) -> str:
    with transaction() as connection:
        row = connection.execute("SELECT friend_code FROM users WHERE id = ?", (user_id,)).fetchone()
        if row and row["friend_code"]:
            return row["friend_code"]
        while True:
            code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
            try:
                connection.execute("UPDATE users SET friend_code = ? WHERE id = ?", (code, user_id))
                return code
            except sqlite3.IntegrityError:   # 代碼重複，重新產生
                continue


def display_name(user_id: int) -> str:
    profile = get_profile(user_id)
    if profile and profile.name.strip():
        return profile.name
    email = get_email(user_id) or ""
    return email.split("@")[0][:3] + "…" if email else "使用者"


def member(user_id: int) -> Member:
    return Member(user_id, display_name(user_id), get_friend_code(user_id))


def find_user(query: str) -> int | None:
    """以好友代碼或 Email 尋找使用者（完全符合才算，不提供模糊搜尋以保護隱私）。"""
    text = (query or "").strip()
    if not text:
        return None
    with transaction() as connection:
        row = connection.execute(
            "SELECT id FROM users WHERE friend_code = ? OR email = ?", (text.upper(), normalize_email(text))
        ).fetchone()
    return row["id"] if row else None


# --------------------------------------------------------------------------
# 好友關係
# --------------------------------------------------------------------------
def _relation(connection, user_a: int, user_b: int):
    return connection.execute(
        """SELECT * FROM friendships
           WHERE (requester_id = ? AND addressee_id = ?) OR (requester_id = ? AND addressee_id = ?)""",
        (user_a, user_b, user_b, user_a),
    ).fetchone()


def send_request(user_id: int, query: str) -> tuple[bool, str]:
    """送出好友邀請；若對方已先邀請你，直接成為好友。回傳（是否成功, 訊息）。"""
    target = find_user(query)
    if target is None:
        return False, "找不到這個好友代碼或 Email"
    if target == user_id:
        return False, "不能加自己為好友"
    name = display_name(target)
    with transaction() as connection:
        relation = _relation(connection, user_id, target)
        if relation and relation["status"] == "accepted":
            return False, f"你和 {name} 已經是好友了"
        if relation and relation["requester_id"] == user_id:
            return False, f"已經邀請過 {name}，等待對方回覆"
        if relation:   # 對方先邀請了你
            connection.execute(
                "UPDATE friendships SET status = 'accepted', responded_at = datetime('now', 'localtime') WHERE id = ?",
                (relation["id"],),
            )
            return True, f"{name} 也邀請過你，你們已成為好友"
        connection.execute(
            "INSERT INTO friendships (requester_id, addressee_id, status) VALUES (?, ?, 'pending')", (user_id, target)
        )
    return True, f"已送出好友邀請給 {name}"


def respond_request(user_id: int, request_id: int, accept: bool) -> bool:
    """回覆別人送給我的邀請；只能回覆自己收到的。"""
    with transaction() as connection:
        if accept:
            cursor = connection.execute(
                """UPDATE friendships SET status = 'accepted', responded_at = datetime('now', 'localtime')
                   WHERE id = ? AND addressee_id = ? AND status = 'pending'""",
                (request_id, user_id),
            )
        else:
            cursor = connection.execute(
                "DELETE FROM friendships WHERE id = ? AND addressee_id = ? AND status = 'pending'", (request_id, user_id)
            )
        return cursor.rowcount > 0


def cancel_request(user_id: int, request_id: int) -> bool:
    with transaction() as connection:
        cursor = connection.execute(
            "DELETE FROM friendships WHERE id = ? AND requester_id = ? AND status = 'pending'", (request_id, user_id)
        )
        return cursor.rowcount > 0


def remove_friend(user_id: int, friend_id: int) -> bool:
    with transaction() as connection:
        relation = _relation(connection, user_id, friend_id)
        if not relation or relation["status"] != "accepted":
            return False
        connection.execute("DELETE FROM friendships WHERE id = ?", (relation["id"],))
        return True


def list_friends(user_id: int) -> list[Member]:
    with transaction() as connection:
        rows = connection.execute(
            """SELECT CASE WHEN requester_id = ? THEN addressee_id ELSE requester_id END AS friend_id
               FROM friendships WHERE status = 'accepted' AND (requester_id = ? OR addressee_id = ?)""",
            (user_id, user_id, user_id),
        ).fetchall()
    return sorted((member(row["friend_id"]) for row in rows), key=lambda m: m.name)


def incoming_requests(user_id: int) -> list[tuple[int, Member]]:
    """別人送給我的邀請：[(邀請 id, 對方), ...]"""
    with transaction() as connection:
        rows = connection.execute(
            "SELECT id, requester_id FROM friendships WHERE addressee_id = ? AND status = 'pending' ORDER BY id DESC",
            (user_id,),
        ).fetchall()
    return [(row["id"], member(row["requester_id"])) for row in rows]


def outgoing_requests(user_id: int) -> list[tuple[int, Member]]:
    with transaction() as connection:
        rows = connection.execute(
            "SELECT id, addressee_id FROM friendships WHERE requester_id = ? AND status = 'pending' ORDER BY id DESC",
            (user_id,),
        ).fetchall()
    return [(row["id"], member(row["addressee_id"])) for row in rows]


# --------------------------------------------------------------------------
# 9.1 好友排名
# --------------------------------------------------------------------------
def weekly_stats(user_id: int) -> WeeklyStats:
    target = get_current_target(user_id)
    if target is None:
        return WeeklyStats(0, 0, 0)
    total, achieved = 0.0, 0
    for _day, totals, count in daily_series(user_id, WEEK_DAYS):
        if not count:
            continue
        kcal_ratio = totals["kcal"] / target.kcal if target.kcal else 0
        protein_ratio = totals["protein_g"] / target.protein_g if target.protein_g else 0
        kcal_score = max(0.0, 100 - abs(kcal_ratio - 1) * 100)
        protein_score = min(protein_ratio, 1) * 100
        total += (kcal_score + protein_score) / 2
        summary = summarize_intake([totals], target)
        if summary["kcal"]["status"] == "reached" and summary["protein_g"]["status"] == "reached":
            achieved += 1
    return WeeklyStats(round(total / WEEK_DAYS), achieved, logged_days(user_id, WEEK_DAYS))


def ranking(user_id: int) -> list[tuple[Member, WeeklyStats, bool]]:
    """我與好友的本週排名：[(成員, 統計, 是否為自己), ...]，依分數、達標天數排序。"""
    members = [member(user_id)] + list_friends(user_id)
    rows = [(m, weekly_stats(m.user_id), m.user_id == user_id) for m in members]
    return sorted(rows, key=lambda row: (row[1].score, row[1].achieved_days, row[1].logged_days), reverse=True)
