-- 004: workouts are asked separately from daily movement.
-- activity_level now means movement outside workouts (sedentary / light / moderate);
-- old 'very_active' rows are read by the app as 'moderate'.
ALTER TABLE users
    ADD COLUMN IF NOT EXISTS training text NOT NULL DEFAULT 'none'
    CHECK (training IN ('none', 'some', 'regular'));
