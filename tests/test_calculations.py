import pytest

from app.calculations import (
    Activity, Goal, Sex, Training, bmr_mifflin_st_jeor, compute_targets, grams_for_portion,
    losing_too_fast, protein_target, update_maintenance, weight_trend,
)


def test_bmr_male():
    # 10*70 + 6.25*175 - 5*20 + 5 = 1698.75
    assert bmr_mifflin_st_jeor(70, 175, 20, Sex.male) == pytest.approx(1698.75)


def test_bmr_female():
    # 10*55 + 6.25*160 - 5*25 - 161 = 1264
    assert bmr_mifflin_st_jeor(55, 160, 25, Sex.female) == pytest.approx(1264)


def test_cut_targets_for_typical_gym_student():
    t = compute_targets(weight_kg=70, height_cm=175, age=20, sex=Sex.male,
                        activity=Activity.moderate, goal=Goal.cut)
    assert t.bmr == 1699
    assert t.maintenance_kcal == 2633
    assert t.calorie_target == 2133          # 500 kcal deficit
    assert t.protein_g == 112                # 1.6 g/kg
    assert t.fat_min_g == 47
    assert t.warnings == ()


def test_bulk_adds_lean_surplus():
    t = compute_targets(weight_kg=70, height_cm=175, age=20, sex=Sex.male,
                        activity=Activity.moderate, goal=Goal.bulk)
    assert t.calorie_target == t.maintenance_kcal + 250


def test_small_person_cut_hits_floor_with_warning():
    t = compute_targets(weight_kg=45, height_cm=150, age=30, sex=Sex.female,
                        activity=Activity.sedentary, goal=Goal.cut)
    assert t.calorie_target == 1200
    assert len(t.warnings) == 1


def test_deficit_capped_at_25_percent():
    t = compute_targets(weight_kg=55, height_cm=160, age=25, sex=Sex.female,
                        activity=Activity.sedentary, goal=Goal.cut)
    # maintenance 1516.8 -> max deficit 379.2 (< 500) -> 1137.6 -> floor 1200
    assert t.calorie_target >= 1200
    assert t.maintenance_kcal - t.calorie_target <= 0.25 * t.maintenance_kcal + 1


def test_minors_rejected():
    with pytest.raises(ValueError):
        compute_targets(weight_kg=60, height_cm=170, age=16, sex=Sex.male,
                        activity=Activity.light, goal=Goal.cut)


def test_protein_uses_goal_weight_and_clamps():
    assert protein_target(100, 1.6, goal_weight_kg=80) == 128
    assert protein_target(70, 3.0) == 154    # clamped to 2.2


def test_weight_trend_smooths_noise():
    trend = weight_trend([70, 71, 69, 70.5])
    assert trend[0] == 70
    assert all(69 < x < 71 for x in trend)


def test_adaptive_maintenance_blends_estimate():
    # intake 2300 while losing 0.5 kg in 14 days -> estimate 2575; blend 80/20 -> 2515
    assert update_maintenance(2500, 2300, 70.0, 69.5, 14) == 2515


def test_adaptive_maintenance_caps_weekly_change():
    assert update_maintenance(2500, 1500, 70.0, 70.0, 14) == 2350


def test_adaptive_waits_for_enough_data():
    assert update_maintenance(2500, 1500, 70.0, 70.0, 7) == 2500


def test_losing_too_fast():
    assert losing_too_fast(80, 78, 14) is True
    assert losing_too_fast(80, 79.5, 14) is False


def test_grams_use_household_katori_when_set():
    assert grams_for_portion(1.5, 180, 1.05, 150) == 283.5
    assert grams_for_portion(1.5, None, None, 150) == 225


def test_workouts_add_a_modest_amount():
    # Same case as the app's TargetCalculatorTest: 1718.75 x 1.2 + 5 x 3 x 72 / 7
    t = compute_targets(weight_kg=72, height_cm=175, age=20, sex=Sex.male,
                        activity=Activity.sedentary, goal=Goal.maintain, training=Training.regular)
    assert t.training_kcal == 154
    assert t.maintenance_kcal == 2217


def test_no_workouts_adds_nothing():
    t = compute_targets(weight_kg=72, height_cm=176, age=20, sex=Sex.male,
                        activity=Activity.sedentary, goal=Goal.maintain)
    assert t.training_kcal == 0
    assert t.maintenance_kcal == 2070
