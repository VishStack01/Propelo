-- Accounts hold an email address and nothing else about a person. Jobs, resumes and answers stay on their computer.
CREATE TABLE users (
  id TEXT PRIMARY KEY,
  email TEXT NOT NULL UNIQUE,
  created_at INTEGER NOT NULL
) STRICT;

-- A sign-in code: kept only as a keyed hash, for ten minutes, for five tries.
CREATE TABLE codes (
  id TEXT PRIMARY KEY,
  email TEXT NOT NULL,
  hash TEXT NOT NULL,
  tries INTEGER NOT NULL DEFAULT 0,
  created_at INTEGER NOT NULL,
  expires_at INTEGER NOT NULL
) STRICT;
CREATE INDEX codes_email ON codes (email, created_at);

-- A signed-in browser or computer. The token itself is never stored, only its hash.
CREATE TABLE sessions (
  id TEXT PRIMARY KEY,
  hash TEXT NOT NULL UNIQUE,
  user_id TEXT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
  kind TEXT NOT NULL CHECK (kind IN ('web', 'app')),
  name TEXT NOT NULL,
  created_at INTEGER NOT NULL,
  seen_at INTEGER NOT NULL,
  expires_at INTEGER NOT NULL
) STRICT;
CREATE INDEX sessions_user ON sessions (user_id);

-- Connecting the app: it shows a short code, the person confirms it in their signed-in browser.
CREATE TABLE links (
  code TEXT PRIMARY KEY,
  secret_hash TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  user_id TEXT REFERENCES users (id) ON DELETE CASCADE,
  created_at INTEGER NOT NULL,
  expires_at INTEGER NOT NULL
) STRICT;

-- A pass bought once. A refund takes it back.
CREATE TABLE passes (
  payment_id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
  plan TEXT NOT NULL CHECK (plan IN ('pro', 'ultra')),
  starts_at INTEGER NOT NULL,
  ends_at INTEGER NOT NULL,
  refunded_at INTEGER
) STRICT;
CREATE INDEX passes_user ON passes (user_id, ends_at);

-- Payment messages already handled, so a repeat changes nothing. No personal data.
CREATE TABLE hooks (id TEXT PRIMARY KEY, kind TEXT NOT NULL, at INTEGER NOT NULL) STRICT;

-- Crashes the app reported because its owner turned reporting on. Grouped, with names, emails and paths removed.
CREATE TABLE errors (
  id TEXT PRIMARY KEY,
  version TEXT NOT NULL,
  system TEXT NOT NULL,
  message TEXT NOT NULL,
  trace TEXT NOT NULL,
  times INTEGER NOT NULL DEFAULT 1,
  first_at INTEGER NOT NULL,
  last_at INTEGER NOT NULL
) STRICT;
