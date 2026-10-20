-- Khuraak migration 003: packaged products for the barcode scanner.
-- Run once in the Supabase SQL Editor after 002.
--
-- products            shared catalog, readable by everyone, VERIFIED rows only;
--                     only the service role (you / a reviewer) adds or verifies rows.
-- product_submissions what each user scanned or typed in from a label; private to them.
--                     Review these to grow the verified catalog.

BEGIN;

ALTER TABLE products
    ADD COLUMN IF NOT EXISTS carbs_g    numeric(5,1),
    ADD COLUMN IF NOT EXISTS fat_g      numeric(5,1),
    ADD COLUMN IF NOT EXISTS fibre_g    numeric(5,1),
    ADD COLUMN IF NOT EXISTS pack_g     numeric(7,1),
    ADD COLUMN IF NOT EXISTS updated_at timestamptz NOT NULL DEFAULT now();

DROP POLICY IF EXISTS "read products" ON products;
CREATE POLICY "read verified products" ON products
    FOR SELECT TO anon, authenticated USING (status = 'verified');

CREATE TABLE IF NOT EXISTS product_submissions (
    id           bigserial PRIMARY KEY,
    barcode      text NOT NULL,
    submitted_by uuid NOT NULL DEFAULT auth.uid() REFERENCES auth.users (id) ON DELETE CASCADE,
    source       text NOT NULL CHECK (source IN ('label', 'openfoodfacts')),
    name         text NOT NULL,
    brand        text,
    serving_g    numeric(6,1),
    pack_g       numeric(7,1),
    kcal         numeric(6,1) NOT NULL,      -- all nutrition per 100 g
    protein_g    numeric(5,1) NOT NULL,
    carbs_g      numeric(5,1),
    fat_g        numeric(5,1),
    fibre_g      numeric(5,1),
    sugar_g      numeric(5,1),
    created_at   timestamptz NOT NULL DEFAULT now(),
    UNIQUE (barcode, submitted_by)
);
CREATE INDEX IF NOT EXISTS product_submissions_barcode ON product_submissions (barcode);

ALTER TABLE product_submissions ENABLE ROW LEVEL SECURITY;
CREATE POLICY "own submissions" ON product_submissions
    FOR ALL TO authenticated
    USING (submitted_by = (SELECT auth.uid())) WITH CHECK (submitted_by = (SELECT auth.uid()));

COMMIT;
