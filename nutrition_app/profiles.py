"""個人資料與營養目標的存取（資料庫 ↔ nutrition.py 的資料結構）。"""

import json
from datetime import date

from .db import transaction
from .nutrition import NutritionTarget, UserProfile


def save_profile(user_id: int, profile: UserProfile) -> None:
    with transaction() as connection:
        connection.execute(
            """
            INSERT INTO profiles (user_id, name, sex, birth_date, height_cm, weight_kg,
                                  activity_level, goal, health_notes, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now', 'localtime'))
            ON CONFLICT(user_id) DO UPDATE SET
                name = excluded.name, sex = excluded.sex, birth_date = excluded.birth_date,
                height_cm = excluded.height_cm, weight_kg = excluded.weight_kg,
                activity_level = excluded.activity_level, goal = excluded.goal,
                health_notes = excluded.health_notes, updated_at = excluded.updated_at
            """,
            (
                user_id, profile.name.strip(), profile.sex, profile.birth_date.isoformat(),
                profile.height_cm, profile.weight_kg, profile.activity_level, profile.goal,
                json.dumps(profile.health_notes, ensure_ascii=False),
            ),
        )


def get_profile(user_id: int) -> UserProfile | None:
    with transaction() as connection:
        row = connection.execute("SELECT * FROM profiles WHERE user_id = ?", (user_id,)).fetchone()
    if row is None:
        return None
    return UserProfile(
        name=row["name"],
        sex=row["sex"],
        birth_date=date.fromisoformat(row["birth_date"]),
        height_cm=row["height_cm"],
        weight_kg=row["weight_kg"],
        activity_level=row["activity_level"],
        goal=row["goal"],
        health_notes=json.loads(row["health_notes"] or "[]"),
    )


def has_profile(user_id: int) -> bool:
    with transaction() as connection:
        return connection.execute("SELECT 1 FROM profiles WHERE user_id = ?", (user_id,)).fetchone() is not None


def save_target(user_id: int, target: NutritionTarget, source: str = "auto") -> None:
    """新增一筆目標紀錄（不覆蓋舊的）；source：auto 系統計算、manual 使用者調整。"""
    values = target.to_dict()
    with transaction() as connection:
        connection.execute(
            """
            INSERT INTO targets (user_id, kcal, protein_g, fat_g, carbs_g, fiber_g, sodium_mg, sugar_g, source)
            VALUES (:user_id, :kcal, :protein_g, :fat_g, :carbs_g, :fiber_g, :sodium_mg, :sugar_g, :source)
            """,
            {**values, "user_id": user_id, "source": source},
        )


def get_current_target(user_id: int) -> NutritionTarget | None:
    with transaction() as connection:
        row = connection.execute(
            "SELECT * FROM targets WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user_id,)
        ).fetchone()
    return NutritionTarget.from_dict(dict(row)) if row else None


def get_target_history(user_id: int) -> list[dict]:
    with transaction() as connection:
        rows = connection.execute(
            "SELECT * FROM targets WHERE user_id = ? ORDER BY id", (user_id,)
        ).fetchall()
    return [dict(row) for row in rows]


def update_weight(user_id: int, weight_kg: float) -> UserProfile | None:
    """更新體重（構想 3：目標隨身體狀況調整），回傳更新後的個人資料。"""
    with transaction() as connection:
        connection.execute(
            "UPDATE profiles SET weight_kg = ?, updated_at = datetime('now', 'localtime') WHERE user_id = ?",
            (weight_kg, user_id),
        )
    return get_profile(user_id)
