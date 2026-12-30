-- Loan interview practice.
-- 1. Judging a practice answer is a new AI task, logged like the others. Her answer itself
--    is not stored: the log keeps a hash of it and which points it covered.
-- 'library' is listed too, because 0011 reached the live database before this file.
ALTER TABLE ai_events DROP CONSTRAINT IF EXISTS ai_events_task_check;
ALTER TABLE ai_events ADD CONSTRAINT ai_events_task_check
    CHECK (task IN ('extract', 'ask', 'explain', 'catalogue', 'doc', 'intro', 'extract_costs', 'advice', 'library', 'interview'));

-- 2. The officer's questions are fixed sentences, so each is turned into speech once and
--    kept. Only those sentences are ever stored here, never anything she says.
CREATE TABLE IF NOT EXISTS spoken_lines (
    key        text PRIMARY KEY,      -- hash of voice, language and sentence
    audio      bytea NOT NULL,
    mime       text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
