-- Costs said by voice are a new AI task, logged like the others.
ALTER TABLE ai_events DROP CONSTRAINT ai_events_task_check;
ALTER TABLE ai_events ADD CONSTRAINT ai_events_task_check
    CHECK (task IN ('extract','extract_costs','ask','explain','catalogue','doc','intro'));
