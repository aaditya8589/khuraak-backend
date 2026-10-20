"""Compute nutrition for every dish in data/recipes.json.

Writes:
  data/dish_nutrition.csv            per 100 g and per serving, light/normal/rich
  data/north_indian_dishes.csv       fills grams_per_unit and per-100 g columns
  data/dietitian_review.xlsx         editable review workbook with live formulas

Usage:  python scripts/build_dish_nutrition.py
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from openpyxl import Workbook  # noqa: E402
from openpyxl.comments import Comment  # noqa: E402
from openpyxl.styles import Alignment, Font, PatternFill  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402

from app.nutrition import DATA, FATS, OIL_LEVELS, batch_weight, compute, load_ingredients, load_recipes  # noqa: E402

SOURCE = "Computed from IFCT 2017 ingredients x draft home recipe (data/recipes.json)"


def write_nutrition_csv(recipes, ingredients) -> list[dict]:
    rows = []
    for r in recipes:
        row = {"name": r["name"], "unit": r["unit"], "unit_g": r["unit_g"]}
        for level in OIL_LEVELS:
            n = compute(r, ingredients, level)
            row[f"{level}_kcal_per_unit"] = n.per_unit["kcal"]
            if level == "normal":
                row.update({f"{k}_per_100g": v for k, v in n.per_100g.items()})
                row.update({f"{k}_per_unit": v for k, v in n.per_unit.items() if k != "kcal"})
        row["note"] = r.get("note", "")
        rows.append(row)
    with open(DATA / "dish_nutrition.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return rows


def update_dish_list(recipes, ingredients) -> int:
    path = DATA / "north_indian_dishes.csv"
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
        fields = list(rows[0])
    by_name = {r["name"]: r for r in recipes}
    filled = 0
    for row in rows:
        r = by_name.get(row["name"])
        if not r:
            continue
        n = compute(r, ingredients)
        row["default_unit"] = r["unit"]
        row["grams_per_unit"] = r["unit_g"]
        row["kcal_per_100g"] = n.per_100g["kcal"]
        row["protein_g_per_100g"] = n.per_100g["protein_g"]
        row["carbs_g_per_100g"] = n.per_100g["carbs_g"]
        row["fat_g_per_100g"] = n.per_100g["fat_g"]
        row["fibre_g_per_100g"] = n.per_100g["fibre_g"]
        row["source"] = SOURCE
        filled += 1
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    return filled


# ---------------- review workbook ----------------

FONT = "Arial"
HEAD = Font(name=FONT, bold=True, color="FFFFFF")
HEAD_FILL = PatternFill("solid", fgColor="B4530A")
INPUT = Font(name=FONT, color="0000FF")          # hardcoded inputs the reviewer may change
CALC = Font(name=FONT, color="000000")
REVIEW_FILL = PatternFill("solid", fgColor="FFFF00")  # cells for the reviewer to fill
BODY = Font(name=FONT)


def header(ws, cols, widths):
    for i, (c, w) in enumerate(zip(cols, widths), 1):
        cell = ws.cell(row=1, column=i, value=c)
        cell.font, cell.fill = HEAD, HEAD_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    ws.row_dimensions[1].height = 32


def build_workbook(recipes, ingredients_csv: Path, out: Path) -> None:
    wb = Workbook()

    # --- How to review ---
    ws = wb.active
    ws.title = "How to review"
    lines = [
        ("Khuraak: dish nutrition review", True),
        ("Thank you for reviewing. These are draft values for an app that helps Indians track calories and protein using home food.", False),
        ("", False),
        ("How the numbers are built", True),
        ("1. Ingredients sheet: nutrition per 100 g RAW, from the Indian Food Composition Tables 2017 (NIN, Hyderabad); USDA SR28 only for items IFCT lacks (sugar, butter, cream, maida, bread, oats, soya chunks, curd, besan).", False),
        ("2. Recipes sheet: a typical North Indian home recipe for each dish, in raw grams (spices, salt and water left out).", False),
        ("3. Dishes sheet: totals / cooked weight = nutrition per 100 g, then per serving (katori, roti, piece, glass).", False),
        ("", False),
        ("What to edit", True),
        ("Blue numbers are assumptions you can change: ingredient grams, cooked weight, serving grams. Every total recalculates.", False),
        ("Yellow cells on the Dishes sheet are for you: mark Approved (Yes / No) and write any correction.", False),
        ("Ingredients marked REVIEW use a substitute or a computed value; please check those first.", False),
        ("", False),
        ("Questions we most want answered", True),
        ("- Are the oil and ghee amounts realistic for an average home? (The app also offers light x0.5 and rich x1.5.)", False),
        ("- Are the cooked weights (yield) and serving sizes reasonable?", False),
        ("- Are the fried-item oil absorption estimates (puri, samosa, pakora, gulab jamun) reasonable?", False),
        ("- Rows marked REVIEW use a substitute: please check those (for example fresh cream, toned milk, rasgulla).", False),
    ]
    for i, (text, bold) in enumerate(lines, 1):
        ws.cell(row=i, column=1, value=text).font = Font(name=FONT, bold=bold, size=14 if i == 1 else 11)
    ws.column_dimensions["A"].width = 120

    # --- Ingredients ---
    wi = wb.create_sheet("Ingredients")
    cols = ["Ingredient ID", "Name", "Source code", "Source food name", "kcal / 100 g", "Protein g", "Carbs g",
            "Fat g", "Fibre g", "Note", "Source"]
    header(wi, cols, [18, 30, 11, 36, 11, 10, 10, 10, 10, 70, 16])
    with open(ingredients_csv, encoding="utf-8") as f:
        ing_rows = list(csv.DictReader(f))
    for i, r in enumerate(ing_rows, 2):
        vals = [r["ingredient_id"], r["name"], r["source_code"], r["source_name"], float(r["kcal_per_100g"]),
                float(r["protein_g"]), float(r["carbs_g"]), float(r["fat_g"]), float(r["fibre_g"]), r["note"],
                r["source"]]
        for j, v in enumerate(vals, 1):
            c = wi.cell(row=i, column=j, value=v)
            c.font = INPUT if 5 <= j <= 9 else BODY
            if j == 10 and "REVIEW" in str(v):
                c.fill = PatternFill("solid", fgColor="FDE2C4")
    last_ing = len(ing_rows) + 1
    wi.cell(row=last_ing + 2, column=1,
            value="Sources: Indian Food Composition Tables 2017, National Institute of Nutrition, Hyderabad "
                  "(github.com/ifct2017/compositions); USDA National Nutrient Database for Standard Reference, "
                  "Release 28, only for items IFCT lacks. Per 100 g edible portion; carbs exclude fibre.").font = Font(name=FONT, italic=True)

    # --- Recipes (one row per ingredient) ---
    wr = wb.create_sheet("Recipes")
    header(wr, ["Dish", "Ingredient ID", "Ingredient", "Raw grams", "kcal", "Protein g", "Carbs g", "Fat g"],
           [24, 18, 30, 11, 10, 10, 10, 10])
    rng = lambda col: f"Ingredients!${col}$2:${col}${last_ing}"  # noqa: E731
    row = 2
    for r in recipes:
        for iid, grams in r["ingredients"].items():
            wr.cell(row=row, column=1, value=r["name"]).font = BODY
            wr.cell(row=row, column=2, value=iid).font = BODY
            wr.cell(row=row, column=3, value=f"=INDEX({rng('B')},MATCH(B{row},{rng('A')},0))").font = CALC
            wr.cell(row=row, column=4, value=grams).font = INPUT
            for j, col in zip(range(5, 9), "EFGH"):
                wr.cell(row=row, column=j,
                        value=f"=D{row}/100*INDEX({rng(col)},MATCH(B{row},{rng('A')},0))").font = CALC
                wr.cell(row=row, column=j).number_format = "0.0"
            row += 1
    last_rec = row - 1

    # --- Dishes ---
    wd = wb.create_sheet("Dishes", 1)
    header(wd, ["Dish", "Basis", "Cooked weight (g)", "Serving", "Serving (g)",
                "kcal / serving", "Protein g / serving", "Carbs g / serving", "Fat g / serving",
                "kcal / 100 g", "Protein g / 100 g", "Recipe note", "Approved? (Yes/No)", "Reviewer correction"],
           [24, 8, 12, 9, 10, 11, 11, 11, 11, 10, 11, 44, 12, 44])
    tot = lambda col, rw: f"SUMIFS(Recipes!${col}$2:${col}${last_rec},Recipes!$A$2:$A${last_rec},$A{rw})"  # noqa: E731
    for i, r in enumerate(recipes, 2):
        wd.cell(row=i, column=1, value=r["name"]).font = BODY
        wd.cell(row=i, column=2, value=r["basis"]).font = BODY
        c = wd.cell(row=i, column=3, value=batch_weight(r))
        c.font = INPUT
        if r["basis"] == "piece":
            c.comment = Comment("One piece: equals the serving weight.", "Khuraak")
        wd.cell(row=i, column=4, value=r["unit"]).font = BODY
        wd.cell(row=i, column=5, value=r["unit_g"]).font = INPUT
        for j, col in zip(range(6, 10), "EFGH"):
            wd.cell(row=i, column=j, value=f"={tot(col, i)}/$C{i}*$E{i}").font = CALC
            wd.cell(row=i, column=j).number_format = "0" if col == "E" else "0.0"
        for j, col in zip((10, 11), "EF"):
            wd.cell(row=i, column=j, value=f"={tot(col, i)}/$C{i}*100").font = CALC
            wd.cell(row=i, column=j).number_format = "0" if col == "E" else "0.0"
        wd.cell(row=i, column=12, value=r.get("note", "")).font = BODY
        for j in (13, 14):
            wd.cell(row=i, column=j).fill = REVIEW_FILL
    note_row = len(recipes) + 3
    wd.cell(row=note_row, column=1,
            value="Blue = editable assumptions. Black = formulas. Yellow = reviewer input. "
                  "Totals come from the Recipes sheet; nutrient values from the Ingredients sheet.").font = Font(name=FONT, italic=True)

    wb.save(out)


def write_app_dishes(recipes, ingredients) -> Path:
    """Dish data bundled into the Android app (assets/dishes.json)."""
    with open(DATA / "north_indian_dishes.csv", encoding="utf-8") as f:
        meta = {r["name"]: r for r in csv.DictReader(f)}
    dishes = []
    for r in recipes:
        m = meta[r["name"]]
        has_fat = any(i in FATS for i in r["ingredients"])
        dishes.append({
            "id": m["id"],
            "name": r["name"],
            "aliases": [a for a in m["aliases"].split("|") if a],
            "category": m["category"],
            "diet": m["diet"],
            "unit": r["unit"],
            "unit_g": r["unit_g"],
            "density": r.get("density"),
            "has_fat": has_fat,
            "per_100g": {
                level: compute(r, ingredients, level).per_100g
                for level in (OIL_LEVELS if has_fat else ["normal"])
            },
        })
    out = DATA / "app_dishes.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"source": SOURCE, "dishes": dishes}, f, ensure_ascii=False, indent=1)
    return out


def main() -> None:
    ingredients = load_ingredients()
    recipes = load_recipes()
    rows = write_nutrition_csv(recipes, ingredients)
    filled = update_dish_list(recipes, ingredients)
    write_app_dishes(recipes, ingredients)
    build_workbook(recipes, DATA / "ingredients.csv", DATA / "dietitian_review.xlsx")
    print(f"{len(rows)} dishes computed; {filled} filled in north_indian_dishes.csv; review workbook written")


if __name__ == "__main__":
    main()
