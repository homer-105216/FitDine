"""F2 到店 QR Code 集點與優惠兌換。

QR Code 內容是一個網址：<網站>/stamps/claim?r=KH001&t=<簽章>
簽章＝HMAC-SHA256(session 金鑰, "stamp:KH001") 的前 16 碼，防止自行修改店家編號偽造 QR Code。
（每台電腦的 instance/secret_key 不同，QR Code 需由同一個網站的 /dev/qrcodes 產生。）

集點規則（依序檢查，任一不符就回傳原因）：
  1. 簽章正確，且店家存在
  2. 店家營業中、即將休息，或最後一段營業結束後 30 分鐘內；營業時間未提供的店家一律允許
  3. 同一使用者、同一店家、同一天只能集 1 點
  4. 同一使用者每天最多 3 點
  5. 有定位時，與店家距離須在 300 m 內；沒有定位仍可集點，但記為未驗證位置。
     開啟 Demo 時間（展示模式）時略過距離檢查，同樣記為未驗證位置。
點數 ＝ 集點筆數 − 已兌換花費的點數（即時計算，不另外存）。
"""

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

import pandas as pd

from .auth import load_secret_key
from .config import REWARD_FILE, TAIPEI
from . import demo_clock
from .demo_clock import store_now
from .data.restaurants import distance_m, get_restaurant, status_for
from .db import transaction

AFTER_CLOSE_GRACE_MIN = 30
DAILY_LIMIT = 3
MAX_DISTANCE_M = 300
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # 去掉容易看錯的 0、O、1、I


@dataclass
class ClaimResult:
    ok: bool
    message: str
    restaurant: dict | None = None


def stamp_token(restaurant_id: str) -> str:
    key = load_secret_key().encode()
    return hmac.new(key, f"stamp:{restaurant_id}".encode(), hashlib.sha256).hexdigest()[:16]


def claim_path(restaurant_id: str) -> str:
    return f"/stamps/claim?r={restaurant_id}&t={stamp_token(restaurant_id)}"


def short_code(restaurant_id: str) -> str:
    """手動輸入用的店家代碼：店家編號 + 簽章後 6 碼，例如 KH001-a1b2c3。"""
    return f"{restaurant_id}-{stamp_token(restaurant_id)[-6:]}"


def parse_short_code(code: str) -> tuple[str, str] | None:
    """店家代碼 → (店家編號, 完整簽章)；格式或簽章不符回傳 None。"""
    restaurant_id, _, tail = (code or "").strip().upper().partition("-")
    if not restaurant_id or len(tail) != 6:
        return None
    token = stamp_token(restaurant_id)
    return (restaurant_id, token) if hmac.compare_digest(token[-6:].upper(), tail) else None


def claim(user_id: int, restaurant_id: str, token: str, location: dict | None = None,
          now: datetime | None = None) -> ClaimResult:
    now_given = now is not None
    store_time = now or store_now()        # 營業時間判斷用（可被 Demo 時間調整）
    now = now or datetime.now(TAIPEI)      # 集點日期、每日上限用實際時間
    restaurant = get_restaurant(restaurant_id or "")
    if restaurant is None or not hmac.compare_digest(stamp_token(restaurant_id), token or ""):
        return ClaimResult(False, "這不是 FitDine 的店家 QR Code，或 QR Code 已失效。")

    status = status_for(restaurant, store_time)
    if status["status"] == "closed" and (status.get("minutes_since_close") or 10**9) > AFTER_CLOSE_GRACE_MIN:
        return ClaimResult(False, "店家目前不在營業時間，無法集點。", restaurant)

    verified = 0
    demo_mode = now_given is False and demo_clock.is_active()   # 展示時不受 300 m 限制
    if location and location.get("lat") is not None and not demo_mode:
        distance = float(distance_m(location["lat"], location["lon"], restaurant["lat"], restaurant["lon"]))
        if distance > MAX_DISTANCE_M:
            return ClaimResult(False, f"你距離店家約 {distance:,.0f} m，請到店內再掃描（需在 {MAX_DISTANCE_M} m 內）。",
                               restaurant)
        verified = 1

    day = now.date().isoformat()
    with transaction() as connection:
        same_store = connection.execute(
            "SELECT 1 FROM stamps WHERE user_id = ? AND restaurant_id = ? AND stamp_date = ?",
            (user_id, restaurant_id, day)).fetchone()
        if same_store:
            return ClaimResult(False, "今天已經在這家店集過點了，明天再來吧！", restaurant)
        today_count = connection.execute(
            "SELECT COUNT(*) FROM stamps WHERE user_id = ? AND stamp_date = ?", (user_id, day)).fetchone()[0]
        if today_count >= DAILY_LIMIT:
            return ClaimResult(False, f"每天最多集 {DAILY_LIMIT} 點，今天已經集滿了。", restaurant)
        connection.execute(
            "INSERT INTO stamps (user_id, restaurant_id, stamp_date, stamped_at, location_verified) VALUES (?, ?, ?, ?, ?)",
            (user_id, restaurant_id, day, now.strftime("%Y-%m-%d %H:%M:%S"), verified))
    return ClaimResult(True, "集點成功！獲得 1 點", restaurant)


# --------------------------------------------------------------------------
# 查詢
# --------------------------------------------------------------------------
def points_balance(user_id: int) -> int:
    with transaction() as connection:
        earned = connection.execute("SELECT COUNT(*) FROM stamps WHERE user_id = ?", (user_id,)).fetchone()[0]
        spent = connection.execute("SELECT COALESCE(SUM(points_spent), 0) FROM coupons WHERE user_id = ?",
                                   (user_id,)).fetchone()[0]
    return earned - spent


def month_count(user_id: int, now: datetime | None = None) -> int:
    now = now or datetime.now(TAIPEI)
    with transaction() as connection:
        return connection.execute("SELECT COUNT(*) FROM stamps WHERE user_id = ? AND stamp_date LIKE ?",
                                  (user_id, now.strftime("%Y-%m") + "%")).fetchone()[0]


def recent_stamps(user_id: int, limit: int = 20) -> list[dict]:
    with transaction() as connection:
        rows = connection.execute("SELECT * FROM stamps WHERE user_id = ? ORDER BY stamped_at DESC LIMIT ?",
                                  (user_id, limit)).fetchall()
    result = []
    for row in rows:
        restaurant = get_restaurant(row["restaurant_id"]) or {"name": row["restaurant_id"]}
        result.append({**dict(row), "name": restaurant["name"]})
    return result


def store_summary(user_id: int, restaurant_id: str) -> dict:
    with transaction() as connection:
        row = connection.execute(
            "SELECT COUNT(*) AS n, MAX(stamp_date) AS last FROM stamps WHERE user_id = ? AND restaurant_id = ?",
            (user_id, restaurant_id)).fetchone()
    return {"count": row["n"], "last": row["last"]}


# --------------------------------------------------------------------------
# 優惠
# --------------------------------------------------------------------------
def load_rewards() -> list[dict]:
    if not REWARD_FILE.exists():
        return []
    frame = pd.read_csv(REWARD_FILE, encoding="utf-8-sig", dtype=str).fillna("")
    frame["points"] = frame["points"].astype(int)
    frame["valid_days"] = frame["valid_days"].astype(int)
    return frame.sort_values("points").to_dict("records")


def get_reward(reward_id: str) -> dict | None:
    return next((reward for reward in load_rewards() if reward["reward_id"] == reward_id), None)


def redeem(user_id: int, reward_id: str, now: datetime | None = None) -> int:
    """兌換優惠：扣點並產生 8 碼優惠碼，回傳優惠券 id；點數不足時丟出 ValueError。"""
    reward = get_reward(reward_id)
    if reward is None:
        raise ValueError("找不到這個優惠")
    if points_balance(user_id) < reward["points"]:
        raise ValueError("點數不足")
    now = now or datetime.now(TAIPEI)
    expires = (now + timedelta(days=reward["valid_days"])).strftime("%Y-%m-%d")
    with transaction() as connection:
        while True:
            code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))
            if not connection.execute("SELECT 1 FROM coupons WHERE code = ?", (code,)).fetchone():
                break
        cursor = connection.execute(
            "INSERT INTO coupons (user_id, reward_id, code, points_spent, created_at, expires_at) VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, reward_id, code, reward["points"], now.strftime("%Y-%m-%d %H:%M:%S"), expires))
        return cursor.lastrowid


def coupon_status(coupon: dict, now: datetime | None = None) -> str:
    """unused 未使用／used 已使用／expired 已過期。"""
    if coupon["used_at"]:
        return "used"
    today = (now or datetime.now(TAIPEI)).strftime("%Y-%m-%d")
    return "expired" if coupon["expires_at"] < today else "unused"


def list_coupons(user_id: int) -> list[dict]:
    with transaction() as connection:
        rows = connection.execute("SELECT * FROM coupons WHERE user_id = ? ORDER BY id DESC", (user_id,)).fetchall()
    coupons = []
    for row in rows:
        coupon = dict(row)
        coupon["reward"] = get_reward(coupon["reward_id"]) or {"name": coupon["reward_id"], "note": ""}
        coupon["status"] = coupon_status(coupon)
        coupons.append(coupon)
    return coupons


def get_coupon(user_id: int, coupon_id: int) -> dict | None:
    return next((coupon for coupon in list_coupons(user_id) if coupon["id"] == coupon_id), None)


def use_coupon(user_id: int, coupon_id: int, now: datetime | None = None) -> bool:
    coupon = get_coupon(user_id, coupon_id)
    if coupon is None or coupon["status"] != "unused":
        return False
    now = now or datetime.now(TAIPEI)
    with transaction() as connection:
        connection.execute("UPDATE coupons SET used_at = ? WHERE id = ? AND user_id = ? AND used_at IS NULL",
                           (now.strftime("%Y-%m-%d %H:%M:%S"), coupon_id, user_id))
    return True
