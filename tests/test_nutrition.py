import pytest

from app.nutrition import compute, load_ingredients, load_recipes

INGREDIENTS = load_ingredients()
RECIPES = {r["name"]: r for r in load_recipes()}


def test_hundred_launch_dishes():
    assert len(RECIPES) == 150


@pytest.mark.parametrize("name", sorted(RECIPES))
def test_every_dish_computes_and_is_plausible(name):
    n = compute(RECIPES[name], INGREDIENTS)
    assert 10 <= n.per_100g["kcal"] <= 600
    # energy should roughly match macros (4/4/9 kcal per g, plus fibre)
    p = n.per_100g
    atwater = 4 * p["protein_g"] + 4 * p["carbs_g"] + 9 * p["fat_g"] + 2 * p["fibre_g"]
    assert abs(p["kcal"] - atwater) <= max(0.15 * atwater, 10)


def test_roti_is_thirty_grams_of_atta():
    n = compute(RECIPES["Roti"], INGREDIENTS)
    assert n.per_unit["kcal"] == pytest.approx(96, abs=1)


def test_oil_levels_change_only_dishes_with_fat():
    rich = compute(RECIPES["Arhar dal tadka"], INGREDIENTS, "rich").per_unit["kcal"]
    light = compute(RECIPES["Arhar dal tadka"], INGREDIENTS, "light").per_unit["kcal"]
    assert light < rich
    roti = [compute(RECIPES["Roti"], INGREDIENTS, lvl).per_unit["kcal"] for lvl in ("light", "rich")]
    assert roti[0] == roti[1]


def test_every_recipe_ingredient_exists():
    for r in RECIPES.values():
        assert set(r["ingredients"]) <= set(INGREDIENTS), r["name"]
