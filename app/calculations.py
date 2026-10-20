"""Calorie and protein target calculations for Khuraak.

All numbers here are starting defaults. Have them reviewed by a registered
dietitian before launch.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Sex(str, Enum):
    male = "male"
    female = "female"


class Activity(str, Enum):
    """Daily movement outside workouts (workouts are counted in Training)."""
    sedentary = "sedentary"      # mostly sitting, under ~5k steps
    light = "light"              # on feet some of the day, 5-10k steps
    moderate = "moderate"        # on feet most of the day / physical job, 10k+ steps


class Training(str, Enum):
    none = "none"                # no regular workouts
    some = "some"                # 1-3 days a week
    regular = "regular"          # 4-6 days a week


class Goal(str, Enum):
    cut = "cut"
    maintain = "maintain"
    bulk = "bulk"


ACTIVITY_FACTORS = {
    Activity.sedentary: 1.2,
    Activity.light: 1.375,
    Activity.moderate: 1.55,
}

TRAINING_SESSIONS_PER_WEEK = {Training.none: 0, Training.some: 2, Training.regular: 5}
WORKOUT_KCAL_PER_KG = 3.0     # net extra burn of one workout (about an hour of lifting)

CALORIE_FLOOR = {Sex.male: 1500, Sex.female: 1200}
CUT_DEFICIT_KCAL = 500        # default deficit
MAX_DEFICIT_FRACTION = 0.25   # never more than 25% below TDEE
BULK_SURPLUS_KCAL = 250       # lean bulk
PROTEIN_G_PER_KG_DEFAULT = 1.6
PROTEIN_G_PER_KG_MIN = 1.4
PROTEIN_G_PER_KG_MAX = 2.2
MIN_FAT_FRACTION = 0.20
KCAL_PER_KG = 7700            # approximate energy in 1 kg of body weight change
ADAPTIVE_MIN_DAYS = 14
ADAPTIVE_BLEND_NEW = 0.2      # weight given to the new estimate
ADAPTIVE_MAX_WEEKLY_CHANGE = 150


def bmr_mifflin_st_jeor(weight_kg: float, height_cm: float, age: int, sex: Sex) -> float:
    """Basal metabolic rate in kcal/day (Mifflin-St Jeor)."""
    s = 5 if sex == Sex.male else -161
    return 10 * weight_kg + 6.25 * height_cm - 5 * age + s


def tdee(bmr: float, activity: Activity) -> float:
    """Total daily energy expenditure (starting maintenance) in kcal/day."""
    return bmr * ACTIVITY_FACTORS[activity]


def training_kcal(weight_kg: float, training: Training) -> float:
    """Workout calories averaged over the week, kcal/day. Kept modest on purpose."""
    return TRAINING_SESSIONS_PER_WEEK[training] * WORKOUT_KCAL_PER_KG * weight_kg / 7


@dataclass(frozen=True)
class Targets:
    bmr: int
    maintenance_kcal: int
    calorie_target: int
    protein_g: int
    fat_min_g: int
    warnings: tuple[str, ...]
    training_kcal: int = 0


def calorie_target(maintenance: float, goal: Goal, sex: Sex) -> tuple[int, list[str]]:
    warnings: list[str] = []
    if goal == Goal.cut:
        deficit = min(CUT_DEFICIT_KCAL, maintenance * MAX_DEFICIT_FRACTION)
        target = maintenance - deficit
    elif goal == Goal.bulk:
        target = maintenance + BULK_SURPLUS_KCAL
    else:
        target = maintenance

    floor = CALORIE_FLOOR[sex]
    if target < floor:
        warnings.append(
            f"Target raised to the safety floor of {floor} kcal. "
            "Cut more slowly by staying active rather than eating less."
        )
        target = floor
    return round(target), warnings


def protein_target(weight_kg: float, g_per_kg: float = PROTEIN_G_PER_KG_DEFAULT,
                   goal_weight_kg: float | None = None) -> int:
    """Daily protein in grams. Uses goal weight when given (for high body fat users)."""
    g_per_kg = max(PROTEIN_G_PER_KG_MIN, min(PROTEIN_G_PER_KG_MAX, g_per_kg))
    basis = goal_weight_kg if goal_weight_kg else weight_kg
    return round(basis * g_per_kg)


def compute_targets(*, weight_kg: float, height_cm: float, age: int, sex: Sex,
                    activity: Activity, goal: Goal,
                    training: Training = Training.none,
                    protein_g_per_kg: float = PROTEIN_G_PER_KG_DEFAULT,
                    goal_weight_kg: float | None = None) -> Targets:
    if age < 18:
        raise ValueError("Khuraak gives targets only to adults (18+).")
    b = bmr_mifflin_st_jeor(weight_kg, height_cm, age, sex)
    extra = training_kcal(weight_kg, training)
    m = tdee(b, activity) + extra
    cal, warnings = calorie_target(m, goal, sex)
    protein = protein_target(weight_kg, protein_g_per_kg, goal_weight_kg)
    fat_min = round(cal * MIN_FAT_FRACTION / 9)
    return Targets(round(b), round(m), cal, protein, fat_min, tuple(warnings), round(extra))


# ---------- adaptive maintenance ----------

def weight_trend(weights_kg: list[float], alpha: float = 0.1) -> list[float]:
    """Exponential moving average of daily weigh-ins (oldest first)."""
    if not weights_kg:
        return []
    trend = [weights_kg[0]]
    for w in weights_kg[1:]:
        trend.append(trend[-1] + alpha * (w - trend[-1]))
    return trend


def estimate_maintenance(avg_intake_kcal: float, trend_start_kg: float,
                         trend_end_kg: float, days: int) -> float:
    """Energy balance: maintenance = intake - (weight change x 7700) / days."""
    return avg_intake_kcal - (trend_end_kg - trend_start_kg) * KCAL_PER_KG / days


def update_maintenance(current: float, avg_intake_kcal: float,
                       trend_start_kg: float, trend_end_kg: float, days: int) -> int:
    """Blend a new estimate into the current maintenance, with a weekly change cap.

    Returns the current value unchanged until there are enough days of data.
    """
    if days < ADAPTIVE_MIN_DAYS:
        return round(current)
    estimate = estimate_maintenance(avg_intake_kcal, trend_start_kg, trend_end_kg, days)
    blended = (1 - ADAPTIVE_BLEND_NEW) * current + ADAPTIVE_BLEND_NEW * estimate
    change = max(-ADAPTIVE_MAX_WEEKLY_CHANGE, min(ADAPTIVE_MAX_WEEKLY_CHANGE, blended - current))
    return round(current + change)


def losing_too_fast(trend_start_kg: float, trend_end_kg: float, days: int) -> bool:
    """True when the trend drops faster than 1% of body weight per week."""
    if days <= 0 or trend_start_kg <= 0:
        return False
    weekly_loss_fraction = (trend_start_kg - trend_end_kg) / trend_start_kg * 7 / days
    return weekly_loss_fraction > 0.01


# ---------- portions ----------

def grams_for_portion(count: float, household_volume_ml: float | None,
                      density_g_per_ml: float | None, default_grams_per_unit: float) -> float:
    """Grams eaten for a portion like '1.5 katori'.

    Uses the household's own utensil size when set, else the database default.
    """
    if household_volume_ml and density_g_per_ml:
        return round(count * household_volume_ml * density_g_per_ml, 1)
    return round(count * default_grams_per_unit, 1)
