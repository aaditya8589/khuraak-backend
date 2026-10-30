-- 006: "My meals" (saved meals like "My usual breakfast") sync across devices.

CREATE TABLE IF NOT EXISTS saved_meals (
    id          uuid PRIMARY KEY,                               -- created on the phone
    user_id     uuid NOT NULL DEFAULT auth.uid() REFERENCES auth.users (id) ON DELETE CASCADE,
    name        text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 60),
    items       jsonb NOT NULL,                                 -- [{dish_id, dish_name, quantity, unit, grams, oil, kcal, ...}]
    updated_at  timestamptz NOT NULL DEFAULT now(),
    deleted_at  timestamptz                                      -- soft delete, so a removal reaches every device
);
CREATE INDEX IF NOT EXISTS saved_meals_user ON saved_meals (user_id);

ALTER TABLE saved_meals ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS "own saved meals" ON saved_meals;
CREATE POLICY "own saved meals" ON saved_meals
    FOR ALL
    USING (user_id = (SELECT auth.uid())) WITH CHECK (user_id = (SELECT auth.uid()));
