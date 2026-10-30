"""Compute nutrition for the recipe library and export it for the app.

Reads data/recipe_library.json (raw grams per serving) and data/ingredients.csv, writes:
  data/recipe_library.csv              per-serving nutrition, for review
  data/app_recipes.json                copied into the app as assets/recipes.json
  supabase/functions/recipe-ai/ingredients.json   ingredient table the AI function computes calories from

Usage:  python scripts/build_recipe_library.py
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.nutrition import DATA, NUTRIENTS, load_ingredients  # noqa: E402

NONVEG = {"chicken_breast", "chicken_curry_cut", "fish_rohu", "mutton"}
EGG = {"egg_raw", "egg_boiled", "egg_white"}
# Jain cooking leaves out root vegetables, onion, garlic and mushrooms.
# Not offered to the AI: whole dishes or items that only make sense in their own recipe.
EXCLUDE_FROM_AI = {"bread_white", "papad", "khoa"}
NOT_JAIN = {"onion", "garlic", "potato", "carrot", "ginger", "mooli", "arbi", "mushroom"} | NONVEG | EGG


def ingredient_names(path: Path = DATA / "ingredients.csv") -> dict[str, str]:
    with open(path, encoding="utf-8") as f:
        return {r["ingredient_id"]: r["name"] for r in csv.DictReader(f)}


def nutrition(recipe: dict, ing: dict[str, dict[str, float]]) -> dict[str, float]:
    totals = dict.fromkeys(NUTRIENTS, 0.0)
    for iid, grams in recipe["ingredients"].items():
        for n in NUTRIENTS:
            totals[n] += ing[iid][n] * grams / 100
    return {n: round(v, 1) for n, v in totals.items()}


def diet(recipe: dict) -> str:
    ids = set(recipe["ingredients"])
    if ids & NONVEG:
        return "nonveg"
    if ids & EGG:
        return "egg"
    return "veg"


def build() -> list[dict]:
    lib = json.load(open(DATA / "recipe_library.json", encoding="utf-8"))["recipes"]
    ing = load_ingredients()
    names = ingredient_names()
    out = []
    for r in lib:
        n = nutrition(r, ing)
        out.append({
            "id": r["id"], "name": r["name"], "serving": r["serving"],
            "ingredients": [{"name": names[i], "grams": g} for i, g in r["ingredients"].items()],
            "extras": r["extras"], "tags": r["tags"], "tip": r["tip"],
            "diet": diet(r), "jain": not (set(r["ingredients"]) & NOT_JAIN),
            "nutrition": n,
        })
    return out


def main() -> None:
    recipes = build()
    with open(DATA / "app_recipes.json", "w", encoding="utf-8") as f:
        json.dump({"recipes": recipes}, f, ensure_ascii=False, indent=1)
    with open(DATA / "recipe_library.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "name", "serving", "diet", "kcal", "protein_g", "carbs_g", "fat_g", "fibre_g", "tags"])
        for r in recipes:
            n = r["nutrition"]
            w.writerow([r["id"], r["name"], r["serving"], r["diet"], n["kcal"], n["protein_g"], n["carbs_g"],
                        n["fat_g"], n["fibre_g"], "|".join(r["tags"])])
    # The AI function only lets the model pick from these, and does the calorie maths itself.
    ing = load_ingredients()
    names = ingredient_names()
    fn = DATA.parent / "supabase" / "functions" / "recipe-ai" / "ingredients.json"
    fn.parent.mkdir(parents=True, exist_ok=True)
    with open(fn, "w", encoding="utf-8") as f:
        json.dump({i: {"name": names[i], **v} for i, v in ing.items() if i not in EXCLUDE_FROM_AI}, f, ensure_ascii=False)
    print(f"{len(recipes)} recipes written; {len(ing) - len(EXCLUDE_FROM_AI)} ingredients for the AI function")


if __name__ == "__main__":
    main()
