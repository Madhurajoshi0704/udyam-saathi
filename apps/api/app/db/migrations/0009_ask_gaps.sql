-- Business questions Ask could not answer from a record, for reviewers to turn into new
-- checked rules. No user id, phone or name is kept: the question text is stored with
-- long numbers and e-mail addresses removed, and nothing links it to her account.
CREATE TABLE IF NOT EXISTS ask_gaps (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    question    text NOT NULL,
    lang        text NOT NULL,
    kind        text NOT NULL,        -- rule | mixed | advice
    sector      text,
    reason      text NOT NULL,        -- no_record | partial | advice_blocked
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ask_gaps_created ON ask_gaps (created_at DESC);
ALTER TABLE ai_events DROP CONSTRAINT IF EXISTS ai_events_task_check;
ALTER TABLE ai_events ADD CONSTRAINT ai_events_task_check
    CHECK (task IN ('extract', 'ask', 'explain', 'catalogue', 'doc', 'intro', 'extract_costs', 'advice'));
