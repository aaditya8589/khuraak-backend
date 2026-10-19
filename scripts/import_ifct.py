"""Build data/ingredients.csv from the Indian Food Composition Tables 2017 (IFCT).

Source data: IFCT 2017, National Institute of Nutrition (NIN), Hyderabad,
as transcribed in the MIT-licensed @ifct2017/compositions package
(https://github.com/ifct2017/compositions). Values are per 100 g edible portion, raw.

Usage:
    python scripts/import_ifct.py path/to/ifct2017-compositions/index.csv
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

KJ_PER_KCAL = 4.184
OUT = Path(__file__).resolve().parent.parent / "data" / "ingredients.csv"

# ingredient_id -> (IFCT code, display name, note). Items IFCT lacks are
# derived from the closest IFCT food; every derivation is flagged for review.
INGREDIENTS: dict[str, tuple[str, str, str]] = {
    "atta":            ("A019", "Wheat flour (atta)", ""),
    "rice":            ("A015", "Rice, raw, milled", ""),
    "poha":            ("A011", "Rice flakes (poha)", ""),
    "suji":            ("A022", "Semolina (suji/rava)", ""),
    "toor_dal":        ("B021", "Arhar/toor dal", ""),
    "moong_dal":       ("B010", "Moong dal (yellow, split)", ""),
    "moong_whole":     ("B011", "Moong, whole (green)", ""),
    "masoor_dal":      ("B013", "Masoor dal", ""),
    "chana_dal":       ("B001", "Chana dal", ""),
    "urad_dal":        ("B003", "Urad dal", ""),
    "rajma":           ("B020", "Rajma, red (dry)", ""),
    "chana_whole":     ("B002", "Chana, whole (dry)",
                        "IFCT has only whole Bengal gram; used for both kala chana and kabuli chana (chole). Kabuli has less fibre: REVIEW"),
    "besan":           ("B001", "Besan (gram flour)",
                        "DERIVED: besan is ground chana dal; uses IFCT chana dal values: REVIEW"),
    "peanuts":         ("H012", "Groundnut (peanuts)", ""),
    "potato":          ("F006", "Potato", ""),
    "cauliflower":     ("D036", "Cauliflower", ""),
    "peas":            ("D061", "Green peas, fresh", ""),
    "onion":           ("G017", "Onion", ""),
    "tomato":          ("D076", "Tomato, ripe", ""),
    "okra":            ("D056", "Bhindi (ladies finger)", ""),
    "spinach":         ("C033", "Spinach (palak)", ""),
    "bottle_gourd":    ("D007", "Lauki (bottle gourd)", ""),
    "brinjal":         ("D010", "Baingan (brinjal)", "IFCT lists several varieties; Brinjal-1 used"),
    "cabbage":         ("C015", "Cabbage, green", ""),
    "carrot":          ("F002", "Carrot", ""),
    "capsicum":        ("D033", "Capsicum, green", ""),
    "french_beans":    ("D049", "French beans", ""),
    "cucumber":        ("D043", "Cucumber", ""),
    "ginger":          ("G014", "Ginger, fresh", ""),
    "garlic":          ("G011", "Garlic", ""),
    "paneer":          ("L003", "Paneer", ""),
    "milk_cow":        ("L002", "Milk, cow, whole", ""),
    "milk_full_cream": ("L001", "Milk, full cream",
                        "Uses IFCT buffalo milk (about 6.5% fat), close to packaged full cream milk (6%): REVIEW"),
    "curd":            ("L002", "Curd (dahi)",
                        "DERIVED: home curd from whole cow milk; IFCT has no curd entry, so milk values used: REVIEW"),
    "egg_raw":         ("M001", "Egg, whole, raw", ""),
    "egg_boiled":      ("M004", "Egg, whole, boiled", ""),
    "chicken_curry_cut": ("N001", "Chicken, leg, skinless", "Curry cut approximated by leg meat (edible portion)"),
    "chicken_breast":  ("N003", "Chicken breast, skinless",
                        "IFCT fat (9 g) is much higher than most databases report for skinless breast: REVIEW"),
    "ghee":            ("T013", "Ghee", ""),
    "oil":             ("T012", "Cooking oil (refined sunflower)", "Most refined oils have near-identical energy"),
    "mustard_oil":     ("T006", "Mustard oil", ""),
}

FIELDS = {"enerc": "energy_kj", "protcnt": "protein_g", "choavldf": "carbs_g",
          "fatce": "fat_g", "fibtg": "fibre_g", "water": "water_g"}


def num(s: str) -> float:
    try:
        return float(s)
    except ValueError:
        return 0.0


def atwater(v: dict) -> float:
    """Energy from macros: 4 kcal/g protein and carbs, 9 fat, 2 fibre (FAO factors)."""
    return 4 * v["protein_g"] + 4 * v["carbs_g"] + 9 * v["fat_g"] + 2 * v["fibre_g"]


def energy_kcal(v: dict) -> float | None:
    """Source energy, or None when it is missing or clearly off its own macros
    (more than 15% and more than 10 kcal apart)."""
    kcal = v["energy_kj"] / KJ_PER_KCAL
    calc = atwater(v)
    if kcal <= 0 or abs(kcal - calc) > max(0.15 * calc, 10):
        return None
    return kcal


def main(ifct_csv: str) -> None:
    with open(ifct_csv, encoding="utf-8") as f:
        rows = list(csv.reader(f))
    header = [h.split("; ")[-1] for h in rows[0]]
    col = {h: i for i, h in enumerate(header)}
    by_code = {r[0]: r for r in rows[1:]}

    OUT.parent.mkdir(exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ingredient_id", "name", "ifct_code", "ifct_name", "kcal_per_100g",
                    "protein_g", "carbs_g", "fat_g", "fibre_g", "water_g", "source", "note"])
        for iid, (code, name, note) in INGREDIENTS.items():
            r = by_code[code]
            v = {out: num(r[col[src]]) for src, out in FIELDS.items()}
            kcal, notes = energy_kcal(v), [note] if note else []
            if kcal is None:
                kcal = atwater(v)
                notes.append("Energy missing or inconsistent in source; computed from macros "
                             "(Atwater 4/4/9/2): REVIEW")
            w.writerow([iid, name, code, r[1], round(kcal, 1),
                        v["protein_g"], v["carbs_g"], v["fat_g"], v["fibre_g"], v["water_g"],
                        "IFCT 2017 (NIN)", " | ".join(notes)])
    print(f"wrote {len(INGREDIENTS)} ingredients to {OUT}")


if __name__ == "__main__":
    main(sys.argv[1])
