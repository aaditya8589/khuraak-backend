"""Build data/ingredients.csv from two food composition databases.

1. IFCT 2017: Indian Food Composition Tables, National Institute of Nutrition (NIN),
   Hyderabad, as transcribed in the MIT-licensed @ifct2017/compositions package
   (https://github.com/ifct2017/compositions). Used first for anything Indian.
2. USDA SR28: USDA National Nutrient Database for Standard Reference, Release 28
   (public domain), from the fda-nutrient-database package (data/ABBREV.txt).
   Used only for items IFCT does not list (sugar, butter, cream, maida, bread...).

All values are per 100 g edible portion. Carbohydrate is *available* carbohydrate
(fibre excluded) in both, so the two sources are comparable.

Usage:
    python scripts/import_ingredients.py IFCT_index.csv SR28_ABBREV.txt
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

KJ_PER_KCAL = 4.184
OUT = Path(__file__).resolve().parent.parent / "data" / "ingredients.csv"

# ingredient_id -> (IFCT code, display name, note)
IFCT: dict[str, tuple[str, str, str]] = {
    "atta":            ("A019", "Wheat flour (atta)", ""),
    "rice":            ("A015", "Rice, raw, milled", ""),
    "poha":            ("A011", "Rice flakes (poha)", ""),
    "suji":            ("A022", "Semolina (suji/rava)", ""),
    "makki_atta":      ("A006", "Maize flour (makki ka atta)", "IFCT dry maize used for maize flour"),
    "bajra":           ("A003", "Bajra (pearl millet) flour", "IFCT whole bajra used for bajra flour"),
    "toor_dal":        ("B021", "Arhar/toor dal", ""),
    "moong_dal":       ("B010", "Moong dal (yellow, split)", ""),
    "moong_whole":     ("B011", "Moong, whole (green)", ""),
    "masoor_dal":      ("B013", "Masoor dal", ""),
    "chana_dal":       ("B001", "Chana dal", ""),
    "urad_dal":        ("B003", "Urad dal", ""),
    "urad_whole":      ("B004", "Urad, whole (black)", ""),
    "rajma":           ("B020", "Rajma, red (dry)", ""),
    "chana_whole":     ("B002", "Kala chana (whole Bengal gram, dry)", ""),
    "peanuts":         ("H012", "Groundnut (peanuts)", ""),
    "almonds":         ("H001", "Almonds", ""),
    "cashew":          ("H005", "Cashew nuts", ""),
    "potato":          ("F006", "Potato", ""),
    "cauliflower":     ("D036", "Cauliflower", ""),
    "peas":            ("D061", "Green peas, fresh", ""),
    "onion":           ("G017", "Onion", ""),
    "tomato":          ("D076", "Tomato, ripe", ""),
    "okra":            ("D056", "Bhindi (ladies finger)", ""),
    "spinach":         ("C033", "Spinach (palak)", ""),
    "methi":           ("C020", "Methi (fenugreek leaves)", ""),
    "sarson":          ("C026", "Sarson (mustard leaves)", ""),
    "bottle_gourd":    ("D007", "Lauki (bottle gourd)", ""),
    "karela":          ("D004", "Karela (bitter gourd)", ""),
    "kaddu":           ("D066", "Kaddu (pumpkin)", ""),
    "brinjal":         ("D010", "Baingan (brinjal)", "IFCT lists several varieties; Brinjal-1 used"),
    "cabbage":         ("C015", "Cabbage, green", ""),
    "carrot":          ("F002", "Carrot", ""),
    "capsicum":        ("D033", "Capsicum, green", ""),
    "french_beans":    ("D049", "French beans", ""),
    "cucumber":        ("D043", "Cucumber", ""),
    "mushroom":        ("J001", "Button mushroom", ""),
    "banana":          ("E012", "Banana, ripe", ""),
    "ginger":          ("G014", "Ginger, fresh", ""),
    "garlic":          ("G011", "Garlic", ""),
    "paneer":          ("L003", "Paneer", ""),
    "khoa":            ("L004", "Khoa (mawa)", ""),
    "milk_cow":        ("L002", "Milk, cow, whole", ""),
    "milk_full_cream": ("L001", "Milk, full cream",
                        "Uses IFCT buffalo milk (about 6.5% fat), close to packaged full cream milk (6%): REVIEW"),
    "egg_raw":         ("M001", "Egg, whole, raw", ""),
    "egg_boiled":      ("M004", "Egg, whole, boiled", ""),
    "chicken_curry_cut": ("N001", "Chicken, leg, skinless", "Curry cut approximated by leg meat (edible portion)"),
    "chicken_breast":  ("N003", "Chicken breast, skinless",
                        "IFCT fat (9 g) is much higher than most databases report for skinless breast: REVIEW"),
    "mutton":          ("O001", "Mutton (goat meat)", "IFCT goat shoulder meat"),
    "ghee":            ("T013", "Ghee", ""),
    "oil":             ("T012", "Cooking oil (refined sunflower)", "Most refined oils have near-identical energy"),
    "mustard_oil":     ("T006", "Mustard oil", ""),
    # added for dishes 101-150
    "mooli":           ("F010", "Mooli (radish, white)", ""),
    "tinda":           ("D073", "Tinda (apple gourd)", ""),
    "tori":            ("D068", "Tori (ridge gourd)", ""),
    "parwal":          ("D060", "Parwal (pointed gourd)", ""),
    "arbi":            ("F004", "Arbi (colocasia root)", ""),
    "lobia":           ("B006", "Lobia (cowpea, white, dry)", ""),
    "masoor_whole":    ("B014", "Sabut masoor (whole lentil, brown)", ""),
    "dalia":           ("A021", "Dalia (broken wheat)", "IFCT bulgur wheat used for dalia"),
    "vermicelli":      ("A024", "Sewaiyan (wheat vermicelli, roasted)", ""),
    "egg_white":       ("M002", "Egg white, raw", ""),
    "fish_rohu":       ("S006", "Fish, rohu", "Rohu, the most common curry fish in North India"),
    "mint":            ("G016", "Pudina (mint leaves)", ""),
    "coriander":       ("G009", "Dhania (coriander leaves)", ""),
    "tamarind":        ("E064", "Imli (tamarind pulp)", ""),
    "jaggery":         ("I001", "Gud (jaggery)", ""),
    "raw_mango":       ("D057", "Raw mango (kairi)", ""),
    # added for the recipe library
    "apple":           ("E001", "Apple", ""),
    "pomegranate":     ("E055", "Pomegranate (anar)", ""),
    "papaya":          ("E049", "Papaya, ripe", ""),
    "sweet_corn":      ("A008", "Sweet corn (bhutta)", ""),
    "dates":           ("E018", "Dates (khajoor), dry", ""),
}

# ingredient_id -> (USDA NDB number, display name, note). Only items IFCT lacks.
USDA: dict[str, tuple[str, str, str]] = {
    "sugar":        ("19335", "Sugar (white)", ""),
    "butter":       ("01001", "Butter, salted", ""),
    "cream":        ("01052", "Fresh cream", "USDA light whipping cream (about 31% fat); Indian fresh cream is often 25%: REVIEW"),
    "maida":        ("20081", "Maida (refined wheat flour)", ""),
    "bread_white":  ("18069", "White bread", ""),
    "oats":         ("08120", "Oats, rolled", ""),
    "raisins":      ("09298", "Raisins (kishmish)", ""),
    "soya_chunks":  ("16117", "Soya chunks (dry)", "USDA defatted soy flour; soya chunks are made from it"),
    "besan":        ("16157", "Besan (gram flour)", ""),
    "kabuli_chana": ("16056", "Kabuli chana (dry)", ""),
    "curd":         ("01116", "Curd (dahi), whole milk", "USDA plain whole-milk yogurt; IFCT has no curd entry"),
    "milk_toned":   ("01077", "Milk, toned", "USDA whole milk (3.25% fat) used for Indian toned milk (3% fat): REVIEW"),
    "lemon_juice":  ("09152", "Nimbu (lemon juice)", "IFCT lemon juice lists no carbohydrate, so USDA is used"),
    "papad":        ("42200", "Papad (urad, dry)", ""),
    "makhana":      ("12013", "Makhana (lotus seeds, dried)", "USDA lists no fibre for lotus seeds: REVIEW"),
    "cocoa":        ("19165", "Cocoa powder, unsweetened", ""),
}

# Items whose source energy is right even though it doesn't match 4/4/9 macros
# (cocoa: protein and fat are poorly digested, so USDA uses lower specific factors).
TRUST_SOURCE_ENERGY = {"cocoa"}

IFCT_FIELDS = {"enerc": "energy_kj", "protcnt": "protein_g", "choavldf": "carbs_g",
               "fatce": "fat_g", "fibtg": "fibre_g", "water": "water_g"}
# SR28 ABBREV.txt column positions (sr28_doc.pdf, Abbreviated file)
SR_WATER, SR_KCAL, SR_PROTEIN, SR_FAT, SR_CARB_TOTAL, SR_FIBRE = 2, 3, 4, 5, 7, 8


def num(s: str) -> float:
    try:
        return float(s)
    except ValueError:
        return 0.0


def atwater(v: dict) -> float:
    """Energy from macros: 4 kcal/g protein and carbs, 9 fat, 2 fibre (FAO factors)."""
    return 4 * v["protein_g"] + 4 * v["carbs_g"] + 9 * v["fat_g"] + 2 * v["fibre_g"]


def consistent(kcal: float, v: dict) -> bool:
    """False when energy is missing or clearly off its own macros (>15% and >10 kcal)."""
    calc = atwater(v)
    return kcal > 0 and abs(kcal - calc) <= max(0.15 * calc, 10)


def load_ifct(path: str) -> dict[str, dict]:
    with open(path, encoding="utf-8") as f:
        rows = list(csv.reader(f))
    header = [h.split("; ")[-1] for h in rows[0]]
    col = {h: i for i, h in enumerate(header)}
    out = {}
    for r in rows[1:]:
        v = {o: num(r[col[s]]) for s, o in IFCT_FIELDS.items()}
        v["kcal"] = v.pop("energy_kj") / KJ_PER_KCAL
        out[r[0]] = {"name": r[1], **v}
    return out


def load_sr28(path: str) -> dict[str, dict]:
    out = {}
    with open(path, encoding="latin-1") as f:
        for line in f:
            r = [c.strip("~") for c in line.rstrip("\r\n").split("^")]
            fibre = num(r[SR_FIBRE])
            out[r[0]] = {
                "name": r[1], "kcal": num(r[SR_KCAL]), "protein_g": num(r[SR_PROTEIN]),
                "carbs_g": max(num(r[SR_CARB_TOTAL]) - fibre, 0.0),   # total carbs include fibre in SR28
                "fat_g": num(r[SR_FAT]), "fibre_g": fibre, "water_g": num(r[SR_WATER]),
            }
    return out


def main(ifct_csv: str, sr28_txt: str) -> None:
    sources = [("IFCT 2017 (NIN)", IFCT, load_ifct(ifct_csv)),
               ("USDA SR28", USDA, load_sr28(sr28_txt))]
    OUT.parent.mkdir(exist_ok=True)
    count = 0
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ingredient_id", "name", "source_code", "source_name", "kcal_per_100g",
                    "protein_g", "carbs_g", "fat_g", "fibre_g", "water_g", "source", "note"])
        for source, mapping, table in sources:
            for iid, (code, name, note) in mapping.items():
                v = table[code]
                notes = [note] if note else []
                kcal = v["kcal"]
                if iid not in TRUST_SOURCE_ENERGY and not consistent(kcal, v):
                    kcal = atwater(v)
                    notes.append("Energy missing or inconsistent in source; computed from macros "
                                 "(Atwater 4/4/9/2): REVIEW")
                w.writerow([iid, name, code, v["name"], round(kcal, 1), round(v["protein_g"], 2),
                            round(v["carbs_g"], 2), round(v["fat_g"], 2), round(v["fibre_g"], 2),
                            round(v["water_g"], 2), source, " | ".join(notes)])
                count += 1
    print(f"wrote {count} ingredients to {OUT}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
