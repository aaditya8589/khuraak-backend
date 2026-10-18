-- Khuraak database schema (Postgres 15+)
-- Ten core tables. Run once on a fresh database:
--   psql "$DATABASE_URL" -f db/schema.sql

CREATE EXTENSION IF NOT EXISTS vector;   -- pgvector, for fuzzy matching
CREATE EXTENSION IF NOT EXISTS pg_trgm;  -- typo-tolerant name search

-- 1. users: minimal personal data, no exact birth date
CREATE TABLE users (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name            text,
    sex             text NOT NULL CHECK (sex IN ('male', 'female')),
    birth_year      int  NOT NULL,
    height_cm       numeric(5,1) NOT NULL,
    diet_type       text NOT NULL CHECK (diet_type IN ('veg', 'egg', 'nonveg', 'jain')),
    goal            text NOT NULL CHECK (goal IN ('cut', 'maintain', 'bulk')),
    activity_level  text NOT NULL CHECK (activity_level IN ('sedentary', 'light', 'moderate', 'very_active')),
    meal_source     text CHECK (meal_source IN ('home', 'mess', 'pg', 'outside')),
    created_at      timestamptz NOT NULL DEFAULT now()
);

-- 2. targets: one row per week, keeps history
CREATE TABLE targets (
    user_id         uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    week_start      date NOT NULL,
    tdee_kcal       int  NOT NULL,
    calorie_target  int  NOT NULL,
    protein_g       int  NOT NULL,
    source          text NOT NULL CHECK (source IN ('formula', 'adaptive')),
    PRIMARY KEY (user_id, week_start)
);

-- 3. weights: trend stored so charts and adaptive maths are cheap
CREATE TABLE weights (
    user_id    uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    date       date NOT NULL,
    weight_kg  numeric(5,2) NOT NULL,
    trend_kg   numeric(5,2),
    PRIMARY KEY (user_id, date)
);

-- 4. foods: ingredients and simple foods (per 100 g)
CREATE TABLE foods (
    id             serial PRIMARY KEY,
    name           text NOT NULL UNIQUE,
    aliases        text[] NOT NULL DEFAULT '{}',
    region         text,
    kcal_per_100g  numeric(6,1) NOT NULL,
    protein_g      numeric(5,1) NOT NULL,
    carbs_g        numeric(5,1) NOT NULL,
    fat_g          numeric(5,1) NOT NULL,
    fibre_g        numeric(5,1),
    source         text NOT NULL,           -- e.g. 'IFCT 2017'
    verified       boolean NOT NULL DEFAULT false
);

-- 5. dishes: base home-style recipes
CREATE TABLE dishes (
    id                text PRIMARY KEY,     -- e.g. 'NI001'
    name              text NOT NULL UNIQUE,
    aliases           text[] NOT NULL DEFAULT '{}',
    region            text NOT NULL DEFAULT 'north',
    category          text NOT NULL,
    diet              text NOT NULL CHECK (diet IN ('veg', 'egg', 'nonveg')),
    recipe            jsonb NOT NULL DEFAULT '[]',  -- [{"food_id": 1, "grams": 50}, ...]
    default_oil_g     numeric(5,1),
    density_g_per_ml  numeric(4,2),         -- converts household katori volume to grams
    review_status     text NOT NULL DEFAULT 'pending' CHECK (review_status IN ('pending', 'reviewed', 'rejected')),
    embedding         vector(384)
);

-- 6. portion_units: default grams per unit for each item
CREATE TABLE portion_units (
    item_type  text NOT NULL CHECK (item_type IN ('dish', 'food')),
    item_id    text NOT NULL,
    unit       text NOT NULL,               -- katori, roti, piece, glass, cup, spoon, handful, plate
    grams      numeric(6,1) NOT NULL,
    PRIMARY KEY (item_type, item_id, unit)
);

-- 7. user_utensils: each household's own katori, glass and spoon size
CREATE TABLE user_utensils (
    user_id    uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    unit       text NOT NULL CHECK (unit IN ('katori', 'glass', 'cup', 'spoon')),
    volume_ml  numeric(6,1) NOT NULL,
    PRIMARY KEY (user_id, unit)
);

-- 8. household_dishes: the family's own version of a dish
CREATE TABLE household_dishes (
    id               serial PRIMARY KEY,
    user_id          uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    base_dish_id     text NOT NULL REFERENCES dishes(id),
    name             text NOT NULL,
    recipe_override  jsonb,
    oil_g            numeric(5,1)
);

-- 9. products: packaged goods from barcodes
CREATE TABLE products (
    barcode    text PRIMARY KEY,
    name       text NOT NULL,
    brand      text,
    category   text,
    mrp        numeric(8,2),
    serving_g  numeric(6,1),
    kcal       numeric(6,1),                -- all nutrition per 100 g
    protein_g  numeric(5,1),
    sugar_g    numeric(5,1),
    sodium_mg  numeric(7,1),
    source     text NOT NULL CHECK (source IN ('openfoodfacts', 'manual', 'community')),
    status     text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'verified', 'rejected')),
    embedding  vector(384)
);

-- 10. meal_logs: every entry stores final grams, so maths never depends on the unit
CREATE TABLE meal_logs (
    id          bigserial PRIMARY KEY,
    user_id     uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    eaten_at    timestamptz NOT NULL,
    meal_slot   text NOT NULL CHECK (meal_slot IN ('breakfast', 'lunch', 'snack', 'dinner', 'night')),
    item_type   text NOT NULL CHECK (item_type IN ('dish', 'household_dish', 'food', 'product')),
    item_id     text NOT NULL,
    quantity    numeric(6,2) NOT NULL,
    unit        text NOT NULL,
    grams       numeric(7,1) NOT NULL,
    kcal        numeric(7,1) NOT NULL,
    protein_g   numeric(6,1) NOT NULL,
    log_method  text NOT NULL CHECK (log_method IN ('tap', 'voice', 'barcode', 'photo', 'search'))
);

CREATE INDEX meal_logs_user_time ON meal_logs (user_id, eaten_at DESC);
CREATE INDEX dishes_name_trgm    ON dishes   USING gin (name gin_trgm_ops);
CREATE INDEX foods_name_trgm     ON foods    USING gin (name gin_trgm_ops);
CREATE INDEX products_name_trgm  ON products USING gin (name gin_trgm_ops);
