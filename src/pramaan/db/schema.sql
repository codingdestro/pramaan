PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS documents (
  id TEXT PRIMARY KEY,
  tier TEXT NOT NULL,
  source TEXT NOT NULL,
  url TEXT,
  title TEXT NOT NULL,
  symbols TEXT NOT NULL,
  published_at TEXT NOT NULL,
  fetched_at TEXT NOT NULL,
  content_hash TEXT NOT NULL UNIQUE,
  mime TEXT NOT NULL,
  text TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS documents_published_idx ON documents(published_at);

CREATE TABLE IF NOT EXISTS quotes (
  id TEXT PRIMARY KEY,
  symbol TEXT NOT NULL,
  price TEXT NOT NULL,
  change_pct REAL,
  as_of TEXT NOT NULL,
  source TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS quotes_symbol_idx ON quotes(symbol, as_of);

CREATE TABLE IF NOT EXISTS passages (
  id TEXT PRIMARY KEY,
  doc_id TEXT NOT NULL REFERENCES documents(id),
  char_start INTEGER NOT NULL,
  char_end INTEGER NOT NULL,
  page INTEGER,
  text TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS passages_doc_idx ON passages(doc_id);

CREATE VIRTUAL TABLE IF NOT EXISTS passages_fts USING fts5(
  passage_id UNINDEXED,
  doc_id UNINDEXED,
  text
);

CREATE TABLE IF NOT EXISTS runs (
  id TEXT PRIMARY KEY,
  symbol TEXT NOT NULL,
  as_of TEXT NOT NULL,
  mode TEXT NOT NULL,
  parent_run_id TEXT,
  status TEXT NOT NULL,
  cost_usd REAL NOT NULL DEFAULT 0,
  latency_ms INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS claims (
  id TEXT PRIMARY KEY,
  run_id TEXT NOT NULL REFERENCES runs(id),
  subject TEXT NOT NULL,
  predicate TEXT NOT NULL,
  value TEXT NOT NULL,
  unit TEXT,
  as_of TEXT NOT NULL,
  tier TEXT NOT NULL,
  status TEXT NOT NULL,
  verification TEXT NOT NULL,
  passages TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS claims_subject_idx ON claims(subject, as_of);

CREATE TABLE IF NOT EXISTS conflicts (
  id TEXT PRIMARY KEY,
  subject TEXT NOT NULL,
  predicate TEXT NOT NULL,
  claim_ids TEXT NOT NULL,
  "values" TEXT NOT NULL,
  resolution TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS run_events (
  run_id TEXT NOT NULL REFERENCES runs(id),
  seq INTEGER NOT NULL,
  stage TEXT NOT NULL,
  payload TEXT NOT NULL,
  at TEXT NOT NULL,
  duration_ms INTEGER NOT NULL,
  cost_usd REAL NOT NULL,
  PRIMARY KEY (run_id, seq)
);

CREATE TABLE IF NOT EXISTS orders (
  id TEXT PRIMARY KEY,
  run_id TEXT NOT NULL REFERENCES runs(id),
  symbol TEXT NOT NULL,
  side TEXT NOT NULL,
  quantity INTEGER NOT NULL,
  limit_price TEXT NOT NULL,
  thesis_id TEXT NOT NULL,
  decision TEXT NOT NULL,
  policy_id TEXT NOT NULL,
  reasons TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS portfolio_snapshots (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id TEXT NOT NULL REFERENCES runs(id),
  nav TEXT NOT NULL,
  cash TEXT NOT NULL,
  positions TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS provider_payloads (
  hash TEXT PRIMARY KEY,
  source TEXT NOT NULL,
  url TEXT,
  fetched_at TEXT NOT NULL,
  body TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS embeddings (
  passage_id TEXT PRIMARY KEY REFERENCES passages(id),
  model TEXT NOT NULL,
  vector BLOB NOT NULL
);
