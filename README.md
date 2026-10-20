# Khuraak backend

FastAPI backend for Khuraak, a fitness app for Indian home food. This starter covers
Week 1 of the build plan: the database schema, the target calculations with tests, and
the launch list of 150 North Indian dishes.

## What's here

| Path | What it is |
|---|---|
| `app/calculations.py` | BMR, maintenance, cut/bulk targets, protein, safety floors, adaptive maintenance, household-utensil grams |
| `app/main.py` | API: `GET /health`, `POST /targets/calculate` |
| `db/schema.sql` | Postgres schema, 10 tables (pgvector + trigram search) |
| `data/north_indian_dishes.csv` | 150 launch dishes with aliases, units, oil level; nutrition columns blank for the recipe step |
| `docs/user-interview-script.md` | Script for the 10 Week 1 interviews |
| `tests/` | 17 tests for the calculations and API |
| `.github/workflows/tests.yml` | Runs the tests on every push |

## Run it

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest                           # all 17 should pass
uvicorn app.main:app --reload    # then open http://127.0.0.1:8000/docs
```

Try the calculator in the `/docs` page with:

```json
{"weight_kg": 70, "height_cm": 175, "age": 20, "sex": "male", "activity": "moderate", "goal": "cut"}
```

## Database

Create a free Postgres database with the pgvector extension (Supabase and Neon both offer
it on free tiers; check their current limits), copy `.env.example` to `.env`, then:

```bash
psql "$DATABASE_URL" -f db/schema.sql
```

## The dish list

`data/north_indian_dishes.csv` opens directly in Excel or Google Sheets.

- `id`, `name`, `aliases` (pipe-separated, used for search and voice matching)
- `category`, `meal_slot`, `default_unit`, `oil_level` (none / low / medium / high), `diet`
- Blank columns to fill in Weeks 2–4: `grams_per_unit`, nutrition per 100 g, `source`
- `review_status` and `reviewer_notes` are for the dietitian

Fill the nutrition columns by building each dish from IFCT 2017 ingredient values, then
email the sheet to the reviewer with `review_status` and `reviewer_notes` as their columns.

## Dish nutrition (100 dishes)

| File | What it is |
|---|---|
| `data/ingredients.csv` | 64 raw ingredients per 100 g: IFCT 2017 (NIN) first, USDA SR28 for items IFCT lacks; built by `scripts/import_ingredients.py` |
| `data/recipes.json` | Draft home recipes for 100 dishes: raw grams, cooked weight, serving size |
| `app/nutrition.py` | Calculates per 100 g and per serving, with light/normal/rich oil levels |
| `data/dish_nutrition.csv` | Output for all 100 dishes |
| `data/app_dishes.json` | Dish data for the Android app (copy to `app/src/main/assets/dishes.json`) |
| `data/dietitian_review.xlsx` | Review workbook with live formulas: edit grams, totals recalculate |

To change a recipe, edit `data/recipes.json` and run `python scripts/build_dish_nutrition.py`
(needs `pip install openpyxl`). It refreshes the CSVs and the review workbook.

Sources: Indian Food Composition Tables 2017, National Institute of Nutrition, Hyderabad, via the
MIT-licensed transcription at github.com/ifct2017/compositions; and the USDA National Nutrient
Database for Standard Reference, Release 28 (public domain) for sugar, butter, cream, maida, bread,
oats, raisins, soya chunks, besan, kabuli chana, curd and toned milk. Rows marked REVIEW use a
substitute or an energy value recomputed from macros because the source value was missing or
inconsistent (oils, ghee, chicken leg).

## Android app (set up separately)

1. Install Android Studio (latest stable).
2. New Project → **Empty Activity** (Jetpack Compose).
3. Name `Khuraak`, package `com.khuraak.app`, language Kotlin, minimum SDK 26, build config Kotlin DSL.
4. Push it to its own repo, e.g. `khuraak-android`.
5. Later weeks add: Retrofit (API calls), Room (offline cache), ML Kit (barcode + text recognition).

## Week 1 checklist

- [x] App name: Khuraak
- [x] Backend repo with schema, calculations, tests
- [x] 150 North Indian launch dishes listed
- [ ] Interview 10 gym-goers (script in `docs/`)
- [ ] Create GitHub repos: `khuraak-backend`, `khuraak-android`
- [ ] Create the Android project (steps above)
- [ ] Set up a hosted Postgres with pgvector and run the schema
- [x] CI: GitHub Actions runs `pytest` on every push (`.github/workflows/tests.yml`)
