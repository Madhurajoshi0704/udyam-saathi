-- Madhura matched the main point of 17 ledger records to their official pages on
-- 23 Dec 2026 (sheet "Simple check"). This was not a legal review of the whole rule.
INSERT INTO reviewers (name, role)
SELECT 'Madhura', 'matched main points to official pages'
 WHERE NOT EXISTS (SELECT 1 FROM reviewers WHERE name = 'Madhura');
