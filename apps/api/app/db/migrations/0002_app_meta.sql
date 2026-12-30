-- Migration 0002: a small key/value table for facts about the database itself.
-- Used by app/bootstrap.py to remember which version of the ledger it last loaded,
-- so a fresh server only re-loads the ledger when the records actually changed.
CREATE TABLE IF NOT EXISTS app_meta (
    key        text PRIMARY KEY,
    value      text NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);
