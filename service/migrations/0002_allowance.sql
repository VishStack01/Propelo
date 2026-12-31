-- What an account has used of what comes free. One row for each thing used, so the same application is never counted twice.
-- `ref` is a hash made on the person's computer: it says nothing about the job or the employer.
CREATE TABLE uses (
  user_id TEXT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
  kind TEXT NOT NULL CHECK (kind IN ('application')),
  ref TEXT NOT NULL,
  at INTEGER NOT NULL,
  PRIMARY KEY (user_id, kind, ref)
) STRICT;
