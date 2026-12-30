-- Demo accounts moved from the 99999 prefix (real mobiles can start with it) to 50000000xx,
-- which no Indian mobile uses. No account made before this is a demo account.
UPDATE users SET is_demo = false WHERE is_demo;
