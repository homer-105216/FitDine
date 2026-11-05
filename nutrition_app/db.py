"""SQLite 資料庫：連線與資料表定義。

資料表：
  users     帳號（email、密碼雜湊）
  profiles  個人基本資料（Wireflow 3. 基本資料、11.1 個人設定）
  targets   每日營養目標的歷史紀錄；最新一筆為目前目標
            保留歷史，才能呈現「目標隨時間調整」（構想 3）
  intake_logs 飲食紀錄（Wireflow 8）：來自營養資料庫或手動輸入
            營養數值在新增當下就換算好存起來，日後資料庫更新也不影響舊紀錄
  friendships 好友關係（Wireflow 9）：pending 邀請中、accepted 已成為好友
            婉拒、取消、移除好友時直接刪除該列
"""

import sqlite3
from contextlib import contextmanager

from .config import DB_FILE

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    email         TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT    NOT NULL,
    created_at    TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    last_login_at TEXT
);

CREATE TABLE IF NOT EXISTS profiles (
    user_id        INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    name           TEXT    NOT NULL,
    sex            TEXT    NOT NULL,
    birth_date     TEXT    NOT NULL,
    height_cm      REAL    NOT NULL,
    weight_kg      REAL    NOT NULL,
    activity_level TEXT    NOT NULL,
    goal           TEXT    NOT NULL,
    health_notes   TEXT    NOT NULL DEFAULT '[]',
    updated_at     TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS targets (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kcal       REAL    NOT NULL,
    protein_g  REAL    NOT NULL,
    fat_g      REAL    NOT NULL,
    carbs_g    REAL    NOT NULL,
    fiber_g    REAL    NOT NULL,
    sodium_mg  REAL    NOT NULL,
    sugar_g    REAL    NOT NULL,
    source     TEXT    NOT NULL CHECK (source IN ('auto', 'manual')),
    created_at TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS idx_targets_user ON targets(user_id, id);

CREATE TABLE IF NOT EXISTS intake_logs (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    log_date   TEXT    NOT NULL,
    meal       TEXT    NOT NULL,
    source     TEXT    NOT NULL CHECK (source IN ('food', 'manual')),
    food_id    TEXT,
    name       TEXT    NOT NULL,
    grams      REAL,
    kcal       REAL    NOT NULL DEFAULT 0,
    protein_g  REAL    NOT NULL DEFAULT 0,
    fat_g      REAL    NOT NULL DEFAULT 0,
    carbs_g    REAL    NOT NULL DEFAULT 0,
    fiber_g    REAL    NOT NULL DEFAULT 0,
    sodium_mg  REAL    NOT NULL DEFAULT 0,
    sugar_g    REAL    NOT NULL DEFAULT 0,
    created_at TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS idx_intake_user_date ON intake_logs(user_id, log_date);

CREATE TABLE IF NOT EXISTS friendships (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    requester_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    addressee_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status       TEXT    NOT NULL CHECK (status IN ('pending', 'accepted')),
    created_at   TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    responded_at TEXT,
    UNIQUE (requester_id, addressee_id),
    CHECK (requester_id <> addressee_id)
);
CREATE INDEX IF NOT EXISTS idx_friendships_addressee ON friendships(addressee_id, status);
"""


def connect() -> sqlite3.Connection:
    DB_FILE.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_FILE)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def transaction():
    """with transaction() as conn: ...；成功自動 commit，發生例外則 rollback。"""
    connection = connect()
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db() -> None:
    with transaction() as connection:
        connection.executescript(SCHEMA)
        _migrate(connection)


def _migrate(connection: sqlite3.Connection) -> None:
    """為既有資料庫補上新欄位（之前建立的 app.db 不需要刪除）。"""
    user_columns = {row["name"] for row in connection.execute("PRAGMA table_info(users)")}
    if "friend_code" not in user_columns:
        # 好友代碼：分享給朋友用來加好友；第一次使用時才產生（friends.get_friend_code）
        connection.execute("ALTER TABLE users ADD COLUMN friend_code TEXT")
    connection.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_friend_code ON users(friend_code)")
