"""帳號註冊、登入、登出（Wireflow 1–2.2、12）。

- 密碼以 werkzeug 的 scrypt／pbkdf2 雜湊後儲存，不保存明碼
- 登入狀態存在 Flask session（加密簽章的 cookie），Dash 回呼內可直接讀取
"""

import re
import secrets
import sqlite3

from flask import session
from werkzeug.security import check_password_hash, generate_password_hash

from .config import SECRET_KEY_FILE
from .db import transaction

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PASSWORD_MIN_LENGTH = 8


def load_secret_key() -> str:
    """session 簽章金鑰：優先使用環境變數，否則產生一次後存在 instance/。"""
    import os

    if os.environ.get("NUTRITION_APP_SECRET"):
        return os.environ["NUTRITION_APP_SECRET"]
    if SECRET_KEY_FILE.exists():
        return SECRET_KEY_FILE.read_text(encoding="utf-8").strip()
    SECRET_KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
    key = secrets.token_hex(32)
    SECRET_KEY_FILE.write_text(key, encoding="utf-8")
    return key


def normalize_email(email: str | None) -> str:
    return (email or "").strip().lower()


def validate_password(password: str, confirm: str) -> list[str]:
    errors = []
    if len(password) < PASSWORD_MIN_LENGTH:
        errors.append(f"密碼至少 {PASSWORD_MIN_LENGTH} 個字元")
    elif not (re.search(r"[A-Za-z]", password) and re.search(r"\d", password)):
        errors.append("密碼需同時包含英文字母與數字")
    if password != confirm:
        errors.append("兩次輸入的密碼不一致")
    return errors


def validate_signup(email: str, password: str, confirm: str) -> list[str]:
    errors = [] if EMAIL_PATTERN.match(email) else ["請輸入有效的電子郵件"]
    return errors + validate_password(password, confirm)


def register(email: str, password: str, confirm: str) -> tuple[int | None, list[str]]:
    """建立帳號；成功回傳 (user_id, [])，失敗回傳 (None, 錯誤訊息)。"""
    email = normalize_email(email)
    errors = validate_signup(email, password or "", confirm or "")
    if errors:
        return None, errors
    try:
        with transaction() as connection:
            cursor = connection.execute(
                "INSERT INTO users (email, password_hash) VALUES (?, ?)",
                (email, generate_password_hash(password)),
            )
            return cursor.lastrowid, []
    except sqlite3.IntegrityError:
        return None, ["這個電子郵件已經註冊過，請直接登入"]


def authenticate(email: str, password: str) -> int | None:
    """帳密正確回傳 user_id；錯誤一律回傳 None（不透露是帳號還是密碼錯）。"""
    with transaction() as connection:
        row = connection.execute(
            "SELECT id, password_hash FROM users WHERE email = ?", (normalize_email(email),)
        ).fetchone()
        if row is None or not check_password_hash(row["password_hash"], password or ""):
            return None
        connection.execute("UPDATE users SET last_login_at = datetime('now', 'localtime') WHERE id = ?", (row["id"],))
        return row["id"]


def email_exists(email: str) -> bool:
    with transaction() as connection:
        return connection.execute(
            "SELECT 1 FROM users WHERE email = ?", (normalize_email(email),)
        ).fetchone() is not None


def login_user(user_id: int) -> None:
    session.clear()  # 換發新的 session，避免沿用登入前的內容
    session["user_id"] = user_id
    session.permanent = True


def logout_user() -> None:
    session.clear()


def current_user_id() -> int | None:
    """目前登入的使用者；帳號已被刪除時視為未登入。"""
    user_id = session.get("user_id")
    if user_id is None:
        return None
    with transaction() as connection:
        exists = connection.execute("SELECT 1 FROM users WHERE id = ?", (user_id,)).fetchone()
    if not exists:
        session.clear()
        return None
    return user_id


def get_email(user_id: int) -> str | None:
    with transaction() as connection:
        row = connection.execute("SELECT email FROM users WHERE id = ?", (user_id,)).fetchone()
    return row["email"] if row else None


def change_password(user_id: int, current: str, new: str, confirm: str) -> list[str]:
    """修改密碼（Wireflow 11.2）；成功回傳空清單。"""
    with transaction() as connection:
        row = connection.execute("SELECT password_hash FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None or not check_password_hash(row["password_hash"], current or ""):
        return ["目前的密碼不正確"]
    errors = validate_password(new or "", confirm or "")
    if not errors and new == current:
        errors.append("新密碼不能與目前的密碼相同")
    if errors:
        return errors
    with transaction() as connection:
        connection.execute("UPDATE users SET password_hash = ? WHERE id = ?", (generate_password_hash(new), user_id))
    return []


def get_created_date(user_id: int) -> str:
    with transaction() as connection:
        row = connection.execute("SELECT created_at FROM users WHERE id = ?", (user_id,)).fetchone()
    return row["created_at"][:10] if row else ""
