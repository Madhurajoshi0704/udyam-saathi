-- Ask sorts a question (rule, advice, mixed, off-topic) in its own call, beside the record pick.
ALTER TABLE ai_events DROP CONSTRAINT IF EXISTS ai_events_task_check;
ALTER TABLE ai_events ADD CONSTRAINT ai_events_task_check
    CHECK (task IN ('extract', 'ask', 'explain', 'catalogue', 'doc', 'intro', 'extract_costs', 'advice', 'interview', 'library', 'sort'));
