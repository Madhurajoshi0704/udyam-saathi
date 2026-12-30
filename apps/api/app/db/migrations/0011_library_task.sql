-- Ask can answer a rule question from an official document passage (app/library).
-- 'interview' is kept for loan interview practice (0010, separate branch).
ALTER TABLE ai_events DROP CONSTRAINT IF EXISTS ai_events_task_check;
ALTER TABLE ai_events ADD CONSTRAINT ai_events_task_check
    CHECK (task IN ('extract', 'ask', 'explain', 'catalogue', 'doc', 'intro', 'extract_costs', 'advice', 'interview', 'library'));
