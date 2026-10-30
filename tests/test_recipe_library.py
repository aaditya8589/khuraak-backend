import json

from app.nutrition import DATA, load_ingredients
from scripts.build_recipe_library import build, diet

LIB = json.load(open(DATA / "recipe_library.json", encoding="utf-8"))["recipes"]
ING = load_ingredients()
TAGS = {"chatpata", "spicy", "tangy", "sweet", "chocolate", "crunchy", "creamy", "comfort", "refreshing", "savory",
        "breakfast", "lunch", "dinner", "snack", "dessert", "drink", "no_cook", "quick", "light"}


def test_every_ingredient_is_known():
    for r in LIB:
        for iid, grams in r["ingredients"].items():
            assert iid in ING, (r["id"], iid)
            assert 0 < grams <= 300, (r["id"], iid, grams)


def test_ids_unique_and_tags_known():
    assert len({r["id"] for r in LIB}) == len(LIB)
    for r in LIB:
        assert set(r["tags"]) <= TAGS, (r["id"], set(r["tags"]) - TAGS)


def test_servings_are_sensible():
    for r in build():
        n = r["nutrition"]
        assert 20 <= n["kcal"] <= 800, (r["id"], n["kcal"])   # drinks can be very light
        # energy roughly matches macros (catches a typo in grams)
        calc = 4 * n["protein_g"] + 4 * n["carbs_g"] + 9 * n["fat_g"] + 2 * n["fibre_g"]
        assert abs(calc - n["kcal"]) <= max(0.2 * n["kcal"], 25), (r["id"], calc, n["kcal"])


def test_chickpea_chaat_is_a_light_high_protein_option():
    r = next(x for x in build() if x["id"] == "chickpea_chaat")
    assert r["nutrition"]["kcal"] < 250
    assert r["nutrition"]["protein_g"] >= 9
    assert r["diet"] == "veg"


def test_diet_detection():
    assert diet({"ingredients": {"chicken_breast": 100}}) == "nonveg"
    assert diet({"ingredients": {"egg_white": 100, "onion": 10}}) == "egg"
    assert diet({"ingredients": {"paneer": 100}}) == "veg"
