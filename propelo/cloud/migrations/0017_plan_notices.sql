-- Which notices an account has already had about its plan (a renewal coming, a pass ending), one tag per end date,
-- so each is sent once.
ALTER TABLE subscriptions ADD COLUMN reminded TEXT NOT NULL DEFAULT '';
