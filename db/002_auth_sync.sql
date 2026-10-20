-- Khuraak migration 002: Supabase Auth, row-level security, and food-log sync.
-- Run once in the Supabase SQL Editor after 001 (db/schema.sql).
--
-- 1. Each row in public.users is now the profile of one Supabase Auth user.
-- 2. Row-level security (RLS) on every table: people can only read and write
--    their own rows; reference tables (foods, dishes, products) are read-only.
-- 3. meal_logs gains the columns the app needs to sync safely.

BEGIN;

-- ---------- users: one profile per auth user ----------
ALTER TABLE users ALTER COLUMN id SET DEFAULT auth.uid();
ALTER TABLE users
    ADD CONSTRAINT users_auth_fk FOREIGN KEY (id) REFERENCES auth.users (id) ON DELETE CASCADE;
ALTER TABLE users ADD COLUMN IF NOT EXISTS updated_at timestamptz NOT NULL DEFAULT now();

-- Other per-user tables default to the signed-in user, so the app never has to send user_id.
ALTER TABLE targets          ALTER COLUMN user_id SET DEFAULT auth.uid();
ALTER TABLE weights          ALTER COLUMN user_id SET DEFAULT auth.uid();
ALTER TABLE user_utensils    ALTER COLUMN user_id SET DEFAULT auth.uid();
ALTER TABLE household_dishes ALTER COLUMN user_id SET DEFAULT auth.uid();
ALTER TABLE meal_logs        ALTER COLUMN user_id SET DEFAULT auth.uid();

-- ---------- meal_logs: sync columns ----------
ALTER TABLE meal_logs
    ADD COLUMN IF NOT EXISTS client_id  uuid,          -- id created on the phone; makes uploads safe to repeat
    ADD COLUMN IF NOT EXISTS log_date   date,          -- the day the entry belongs to (phone's local date)
    ADD COLUMN IF NOT EXISTS dish_name  text,
    ADD COLUMN IF NOT EXISTS oil_level  text CHECK (oil_level IN ('light', 'normal', 'rich')),
    ADD COLUMN IF NOT EXISTS carbs_g    numeric(6,1),
    ADD COLUMN IF NOT EXISTS fat_g      numeric(6,1),
    ADD COLUMN IF NOT EXISTS fibre_g    numeric(6,1),
    ADD COLUMN IF NOT EXISTS deleted_at timestamptz,   -- soft delete, so a removal reaches every device
    ADD COLUMN IF NOT EXISTS updated_at timestamptz NOT NULL DEFAULT now();

ALTER TABLE meal_logs ADD CONSTRAINT meal_logs_client_id_key UNIQUE (client_id);
CREATE INDEX IF NOT EXISTS meal_logs_user_date ON meal_logs (user_id, log_date);

-- Keep updated_at current on every change.
CREATE OR REPLACE FUNCTION set_updated_at() RETURNS trigger
LANGUAGE plpgsql SET search_path = '' AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END $$;

CREATE TRIGGER users_updated_at     BEFORE UPDATE ON users     FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER meal_logs_updated_at BEFORE UPDATE ON meal_logs FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ---------- row-level security ----------
ALTER TABLE users            ENABLE ROW LEVEL SECURITY;
ALTER TABLE targets          ENABLE ROW LEVEL SECURITY;
ALTER TABLE weights          ENABLE ROW LEVEL SECURITY;
ALTER TABLE user_utensils    ENABLE ROW LEVEL SECURITY;
ALTER TABLE household_dishes ENABLE ROW LEVEL SECURITY;
ALTER TABLE meal_logs        ENABLE ROW LEVEL SECURITY;
ALTER TABLE foods            ENABLE ROW LEVEL SECURITY;
ALTER TABLE dishes           ENABLE ROW LEVEL SECURITY;
ALTER TABLE portion_units    ENABLE ROW LEVEL SECURITY;
ALTER TABLE products         ENABLE ROW LEVEL SECURITY;

-- Own rows only. (select auth.uid()) is evaluated once per query, which is faster.
CREATE POLICY "own profile" ON users
    FOR ALL TO authenticated
    USING (id = (SELECT auth.uid())) WITH CHECK (id = (SELECT auth.uid()));

CREATE POLICY "own targets" ON targets
    FOR ALL TO authenticated
    USING (user_id = (SELECT auth.uid())) WITH CHECK (user_id = (SELECT auth.uid()));

CREATE POLICY "own weights" ON weights
    FOR ALL TO authenticated
    USING (user_id = (SELECT auth.uid())) WITH CHECK (user_id = (SELECT auth.uid()));

CREATE POLICY "own utensils" ON user_utensils
    FOR ALL TO authenticated
    USING (user_id = (SELECT auth.uid())) WITH CHECK (user_id = (SELECT auth.uid()));

CREATE POLICY "own household dishes" ON household_dishes
    FOR ALL TO authenticated
    USING (user_id = (SELECT auth.uid())) WITH CHECK (user_id = (SELECT auth.uid()));

CREATE POLICY "own meal logs" ON meal_logs
    FOR ALL TO authenticated
    USING (user_id = (SELECT auth.uid())) WITH CHECK (user_id = (SELECT auth.uid()));

-- Reference data: anyone can read; only the service role (your backend) can change it.
CREATE POLICY "read foods"         ON foods         FOR SELECT TO anon, authenticated USING (true);
CREATE POLICY "read dishes"        ON dishes        FOR SELECT TO anon, authenticated USING (true);
CREATE POLICY "read portion units" ON portion_units FOR SELECT TO anon, authenticated USING (true);
CREATE POLICY "read products"      ON products      FOR SELECT TO anon, authenticated USING (true);

COMMIT;
