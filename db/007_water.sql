-- 007: water intake per day, synced across devices.
CREATE TABLE IF NOT EXISTS water_logs (
    user_id     uuid NOT NULL DEFAULT auth.uid() REFERENCES auth.users (id) ON DELETE CASCADE,
    date        date NOT NULL,
    ml          int  NOT NULL CHECK (ml BETWEEN 0 AND 10000),
    updated_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, date)
);

ALTER TABLE water_logs ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS "own water" ON water_logs;
CREATE POLICY "own water" ON water_logs
    FOR ALL
    USING (user_id = (SELECT auth.uid())) WITH CHECK (user_id = (SELECT auth.uid()));
