-- 005: daily limit for AI recipe suggestions (keeps API costs predictable).
-- The recipe-ai Edge Function calls use_ai_quota() as the signed-in user.

CREATE TABLE IF NOT EXISTS ai_usage (
    user_id  uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
    day      date NOT NULL DEFAULT (now() AT TIME ZONE 'Asia/Kolkata')::date,
    count    int  NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, day)
);

ALTER TABLE ai_usage ENABLE ROW LEVEL SECURITY;

-- Users can see their own usage; only the function below changes it.
DROP POLICY IF EXISTS ai_usage_select_own ON ai_usage;
CREATE POLICY ai_usage_select_own ON ai_usage FOR SELECT USING (auth.uid() = user_id);

-- Counts one AI request for the calling user. Returns false once today's limit is used.
CREATE OR REPLACE FUNCTION use_ai_quota(daily_limit int)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    used int;
BEGIN
    IF auth.uid() IS NULL THEN
        RETURN false;
    END IF;
    INSERT INTO ai_usage (user_id, day, count)
    VALUES (auth.uid(), (now() AT TIME ZONE 'Asia/Kolkata')::date, 1)
    ON CONFLICT (user_id, day) DO UPDATE SET count = ai_usage.count + 1
    RETURNING count INTO used;
    RETURN used <= daily_limit;
END;
$$;

REVOKE ALL ON FUNCTION use_ai_quota(int) FROM public;
GRANT EXECUTE ON FUNCTION use_ai_quota(int) TO authenticated;
