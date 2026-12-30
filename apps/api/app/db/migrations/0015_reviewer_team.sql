-- 28 Dec 2026: the team confirmed it has checked the main point of the remaining rule
-- records against their official pages. No single person is named for these records,
-- so the reviewer is the team itself. Never use this row for a record nobody checked.
INSERT INTO reviewers (name, role)
SELECT 'Team', 'team members matched main points to official pages'
 WHERE NOT EXISTS (SELECT 1 FROM reviewers WHERE name = 'Team');
