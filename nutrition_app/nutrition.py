"""營養目標與攝取計算（商業邏輯層，不含介面、不存取資料庫）。

對應構想：
  1. 註冊時依身體資料、活動量與目標產生客製化每日營養目標
  3. 營養目標可自行調整；體重更新後可重新計算
  4. 計算各營養素已攝取量、剩餘量，以及上限型營養素是否超標

計算依據（數值集中在本檔上方，方便報告引用與日後調整）：
  - 基礎代謝率 BMR：Mifflin-St Jeor 公式（Mifflin et al., 1990）
  - 每日總消耗 TDEE：BMR × 活動係數
  - 蛋白質：一般成人 1.1 g/kg（衛福部「國人膳食營養素參考攝取量」）；
            增肌／減脂期 1.6 g/kg（運動營養文獻常用範圍 1.4–2.0 g/kg）；
            BMI ≥ 24（國健署過重標準）時以理想體重（BMI 22）計算，避免高估
  - 脂肪：總熱量 25%（巨量營養素分配範圍 20–30% 的中間值）
  - 碳水化合物：扣除蛋白質與脂肪後的剩餘熱量
  - 膳食纖維：每 1,000 kcal 14 g
  - 鈉：每日不超過 2,400 mg（衛福部建議，約等於鹽 6 g）
  - 添加糖：不超過總熱量 10%（國民飲食指標）
本系統的建議值以 18 歲以上、無特殊疾病的成人為對象，僅供參考，不取代醫師或營養師建議。
"""

import math
from dataclasses import asdict, dataclass, field, replace
from datetime import date

# --------------------------------------------------------------------------
# 參考值
# --------------------------------------------------------------------------
MIN_AGE = 18

# 活動量：代碼 → (顯示名稱, 說明, 活動係數)
ACTIVITY_LEVELS = {
    "sedentary": ("久坐", "辦公室工作、幾乎不運動", 1.2),
    "light": ("輕度活動", "每週運動 1–3 天", 1.375),
    "moderate": ("中度活動", "每週運動 3–5 天", 1.55),
    "active": ("高度活動", "每週運動 6–7 天或勞力工作", 1.725),
}

# 目標：代碼 → (顯示名稱, 熱量調整比例, 蛋白質 g/kg)
GOALS = {
    "lose_fat": ("減脂", -0.15, 1.6),
    "maintain": ("維持體態", 0.0, 1.1),
    "gain_muscle": ("增肌", 0.10, 1.6),
}

SEXES = {"male": "男", "female": "女"}

FAT_ENERGY_RATIO = 0.25
FIBER_G_PER_1000_KCAL = 14
SODIUM_MAX_MG = 2400
ADDED_SUGAR_MAX_RATIO = 0.10

OVERWEIGHT_BMI = 24
IDEAL_BMI = 22

KCAL_PER_G = {"protein_g": 4, "fat_g": 9, "carbs_g": 4}

# 營養素的判斷方式：
#   target  目標值：90–110% 視為達成，> 110% 視為超過
#   minimum 最低量：達到 100% 即達成，吃多不算超標
#   limit   上限：超過 100% 即超標
NUTRIENT_RULES = {
    "kcal": ("熱量", "kcal", "target"),
    "protein_g": ("蛋白質", "g", "minimum"),
    "fat_g": ("脂肪", "g", "target"),
    "carbs_g": ("碳水化合物", "g", "target"),
    "fiber_g": ("膳食纖維", "g", "minimum"),
    "sodium_mg": ("鈉", "mg", "limit"),
    "sugar_g": ("糖", "g", "limit"),
}
TARGET_TOLERANCE = 0.10


# --------------------------------------------------------------------------
# 資料結構
# --------------------------------------------------------------------------
@dataclass
class UserProfile:
    """註冊表單（Wireflow 3. 基本資料）收集的個人資料。"""

    name: str
    sex: str                 # SEXES 的代碼
    birth_date: date
    height_cm: float
    weight_kg: float
    activity_level: str      # ACTIVITY_LEVELS 的代碼
    goal: str                # GOALS 的代碼
    health_notes: list[str] = field(default_factory=list)

    @property
    def age(self) -> int:
        today = date.today()
        before_birthday = (today.month, today.day) < (self.birth_date.month, self.birth_date.day)
        return today.year - self.birth_date.year - before_birthday

    @property
    def bmi(self) -> float:
        return round(self.weight_kg / (self.height_cm / 100) ** 2, 1)

    @property
    def ideal_weight_kg(self) -> float:
        return round(IDEAL_BMI * (self.height_cm / 100) ** 2, 1)

    @property
    def protein_reference_weight_kg(self) -> float:
        """計算蛋白質用的體重：過重時改用理想體重。"""
        return self.ideal_weight_kg if self.bmi >= OVERWEIGHT_BMI else self.weight_kg


@dataclass
class NutritionTarget:
    """每日營養目標。sodium_mg、sugar_g 為上限，其餘為目標或最低量。"""

    kcal: float
    protein_g: float
    fat_g: float
    carbs_g: float
    fiber_g: float
    sodium_mg: float = SODIUM_MAX_MG
    sugar_g: float = 0

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "NutritionTarget":
        return cls(**{key: data[key] for key in cls.__dataclass_fields__ if key in data})


# --------------------------------------------------------------------------
# 驗證與計算
# --------------------------------------------------------------------------
def validate_profile(profile: UserProfile) -> list[str]:
    """回傳錯誤訊息清單；空清單代表資料合理。"""
    errors = []
    if not profile.name.strip():
        errors.append("請輸入姓名或暱稱")
    if profile.sex not in SEXES:
        errors.append("請選擇性別")
    if profile.age < MIN_AGE:
        errors.append(f"本系統的營養建議以 {MIN_AGE} 歲以上成人為準")
    if profile.age > 120:
        errors.append("請確認生日是否正確")
    if not 100 <= profile.height_cm <= 250:
        errors.append("身高請輸入 100–250 公分")
    if not 30 <= profile.weight_kg <= 300:
        errors.append("體重請輸入 30–300 公斤")
    if profile.activity_level not in ACTIVITY_LEVELS:
        errors.append("請選擇活動量")
    if profile.goal not in GOALS:
        errors.append("請選擇目標")
    return errors


def calculate_bmr(profile: UserProfile) -> float:
    """Mifflin-St Jeor：男 +5、女 -161。"""
    base = 10 * profile.weight_kg + 6.25 * profile.height_cm - 5 * profile.age
    return base + (5 if profile.sex == "male" else -161)


def calculate_tdee(profile: UserProfile) -> float:
    return calculate_bmr(profile) * ACTIVITY_LEVELS[profile.activity_level][2]


def calculate_daily_target(profile: UserProfile) -> NutritionTarget:
    """依個人資料計算初始每日營養目標（數值四捨五入到整數）。"""
    errors = validate_profile(profile)
    if errors:
        raise ValueError("；".join(errors))

    bmr = calculate_bmr(profile)
    _, kcal_adjust, protein_per_kg = GOALS[profile.goal]
    # 減脂時熱量不低於基礎代謝率，避免建議過低的攝取量
    kcal = max(calculate_tdee(profile) * (1 + kcal_adjust), bmr)

    protein_g = profile.protein_reference_weight_kg * protein_per_kg
    fat_g = kcal * FAT_ENERGY_RATIO / KCAL_PER_G["fat_g"]
    carbs_kcal = kcal - protein_g * KCAL_PER_G["protein_g"] - fat_g * KCAL_PER_G["fat_g"]
    carbs_g = max(carbs_kcal, 0) / KCAL_PER_G["carbs_g"]

    return NutritionTarget(
        kcal=round(kcal),
        protein_g=round(protein_g),
        fat_g=round(fat_g),
        carbs_g=round(carbs_g),
        fiber_g=round(kcal / 1000 * FIBER_G_PER_1000_KCAL),
        sodium_mg=SODIUM_MAX_MG,
        sugar_g=round(kcal * ADDED_SUGAR_MAX_RATIO / 4),
    )


def adjust_target(target: NutritionTarget, **overrides: float) -> NutritionTarget:
    """使用者自行調整目標（Wireflow 7「調整目標」）；只接受正數。"""
    invalid = [key for key, value in overrides.items() if key not in NUTRIENT_RULES or value is None or value <= 0]
    if invalid:
        raise ValueError(f"無法調整：{', '.join(invalid)}")
    return replace(target, **overrides)


def macro_energy_ratio(target: NutritionTarget) -> dict[str, float]:
    """三大營養素占總熱量的比例（0–1），用於圖表與報告說明。"""
    total = sum(getattr(target, key) * kcal for key, kcal in KCAL_PER_G.items())
    return {key: getattr(target, key) * kcal / total for key, kcal in KCAL_PER_G.items()} if total else {}


def summarize_intake(records: list[dict], target: NutritionTarget) -> dict[str, dict]:
    """彙總當日飲食紀錄。

    records：每筆紀錄為 {營養素欄位: 數值}，欄位名稱與 NUTRIENT_RULES 相同（缺值視為 0）。
    回傳：{營養素: {label, unit, kind, consumed, target, remaining, percent, status}}
      status：remaining（尚未達成）／reached（達成）／over（超過目標或上限）
    """
    summary = {}
    for key, (label, unit, kind) in NUTRIENT_RULES.items():
        consumed = sum(float(record.get(key) or 0) for record in records)
        goal = float(getattr(target, key) or 0)
        ratio = consumed / goal if goal else 0.0

        if kind == "limit":
            status = "over" if ratio > 1 else "remaining"
        elif kind == "minimum":
            status = "reached" if ratio >= 1 else "remaining"
        elif ratio > 1 + TARGET_TOLERANCE:
            status = "over"
        elif ratio >= 1 - TARGET_TOLERANCE:
            status = "reached"
        else:
            status = "remaining"

        summary[key] = {
            "label": label,
            "unit": unit,
            "kind": kind,
            "consumed": round(consumed, 1),
            "target": goal,
            "remaining": round(max(goal - consumed, 0), 1),
            "percent": round(ratio * 100),
            "status": status,
        }
    return summary


def _number(value) -> float | None:
    """轉成數字；None、空字串、NaN 視為缺值。"""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(number) else number


def nutrients_for_portion(per_100g: dict, grams: float) -> dict:
    """將資料庫的每 100 克數值換算成實際份量（用於記錄飲食）。

    資料庫缺值的營養素以 0 計入，另可用 missing_nutrients() 提示使用者。
    """
    factor = grams / 100
    return {key: round((_number(per_100g.get(key)) or 0) * factor, 1) for key in NUTRIENT_RULES}


def missing_nutrients(per_100g: dict) -> list[str]:
    """資料庫中沒有數值的營養素（中文名稱）。"""
    return [label for key, (label, _unit, _kind) in NUTRIENT_RULES.items() if _number(per_100g.get(key)) is None]
