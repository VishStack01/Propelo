-- What an account has used of Propelo's AI, as what it cost in millionths of a dollar. One row for each account and period:
-- 'free' for what comes free once, or a month such as '2026-12' while a pass is on. The row whose user_id is '*' is everyone
-- together in a month, for the ceiling on what Propelo spends. Nothing that was sent to the AI or came back is kept.
CREATE TABLE ai_use (
  user_id TEXT NOT NULL,
  period TEXT NOT NULL,
  micro INTEGER NOT NULL DEFAULT 0,
  calls INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (user_id, period)
) STRICT;
