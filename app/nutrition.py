"""Dish nutrition from ingredient recipes.

A recipe lists RAW ingredient grams for either one piece (roti, chilla) or a
whole batch (a pot of dal) along with the batch's cooked weight. Nutrition per
100 g of the cooked dish = batch totals / cooked weight. Oil-variant factors
let the app offer light / normal / rich versions of the same dish.
"""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
NUTRIENTS = ("kcal", "protein_g", "carbs_g", "fat_g", "fibre_g")
FATS = {"oil", "ghee", "mustard_oil"}
OIL_LEVELS = {"light": 0.5, "normal": 1.0, "rich": 1.5}


@dataclass(frozen=True)
class DishNutrition:
    name: str
    unit: str
    unit_g: float
    batch_weight_g: float
    per_100g: dict[str, float]
    per_unit: dict[str, float]


def load_ingredients(path: Path = DATA / "ingredients.csv") -> dict[str, dict[str, float]]:
    with open(path, encoding="utf-8") as f:
        return {
            r["ingredient_id"]: {
                "kcal": float(r["kcal_per_100g"]), "protein_g": float(r["protein_g"]),
                "carbs_g": float(r["carbs_g"]), "fat_g": float(r["fat_g"]), "fibre_g": float(r["fibre_g"]),
            }
            for r in csv.DictReader(f)
        }


def load_recipes(path: Path = DATA / "recipes.json") -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return json.load(f)["dishes"]


def batch_weight(recipe: dict) -> float:
    """Cooked weight the totals are spread over: the pot for a batch, one piece otherwise."""
    return recipe["yield_g"] if recipe["basis"] == "batch" else recipe["unit_g"]


def compute(recipe: dict, ingredients: dict[str, dict[str, float]],
            oil_level: str = "normal") -> DishNutrition:
    factor = OIL_LEVELS[oil_level]
    totals = dict.fromkeys(NUTRIENTS, 0.0)
    fat_change_g = 0.0
    for iid, grams in recipe["ingredients"].items():
        if iid in FATS:
            fat_change_g += grams * (factor - 1)
            grams *= factor
        for n in NUTRIENTS:
            totals[n] += ingredients[iid][n] * grams / 100

    weight = batch_weight(recipe) + fat_change_g   # more oil = slightly heavier dish
    per_100g = {n: round(totals[n] / weight * 100, 1) for n in NUTRIENTS}
    per_unit = {n: round(totals[n] / weight * recipe["unit_g"], 1) for n in NUTRIENTS}
    return DishNutrition(recipe["name"], recipe["unit"], recipe["unit_g"], weight, per_100g, per_unit)
