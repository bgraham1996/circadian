-- circadia schema v1. Times are UTC ISO-8601 strings with offset; dates are YYYY-MM-DD.

CREATE TABLE tasks (
    id               INTEGER PRIMARY KEY,
    template_id      TEXT    NOT NULL,
    name             TEXT    NOT NULL,
    period_key       TEXT    NOT NULL,              -- 2026-12-18 | 2026-W51 | 2026-12 | 2026-Q4 | 2026
    instance         INTEGER NOT NULL,              -- position of its `on` entry (0 if none)
    created_for      TEXT    NOT NULL,              -- the date it's for
    created_at_utc   TEXT    NOT NULL,              -- when the row was inserted
    expires_at_utc   TEXT    NOT NULL,              -- becomes missed from here if still open
    points           INTEGER NOT NULL,              -- snapshot (also inside `scoring`), for SUMs
    scoring          TEXT    NOT NULL,              -- JSON snapshot of the template's scoring
    template_hash    TEXT    NOT NULL DEFAULT '',   -- which version of the template made it
    status           TEXT    NOT NULL DEFAULT 'open'
                     CHECK (status IN ('open', 'done', 'missed', 'skipped')),
    completed_at_utc TEXT,
    bonus_awarded    INTEGER NOT NULL DEFAULT 0,
    sink             TEXT,
    sink_ref         TEXT,                          -- e.g. the note path
    UNIQUE (template_id, period_key, instance)      -- populate is idempotent
);

CREATE INDEX tasks_created_for ON tasks (created_for);
CREATE INDEX tasks_status_expires ON tasks (status, expires_at_utc);

CREATE TABLE score_entries (
    id      INTEGER PRIMARY KEY,
    at_utc  TEXT    NOT NULL,
    kind    TEXT    NOT NULL CHECK (kind IN ('used', 'adjust')),
    points  INTEGER NOT NULL,                       -- 'used' entries are negative
    note    TEXT    NOT NULL DEFAULT ''
);

CREATE TABLE runs (
    id              INTEGER PRIMARY KEY,
    kind            TEXT    NOT NULL,               -- populate | collect
    started_at_utc  TEXT    NOT NULL,
    finished_at_utc TEXT,
    created         INTEGER NOT NULL DEFAULT 0,
    sent            INTEGER NOT NULL DEFAULT 0,
    collected       INTEGER NOT NULL DEFAULT 0,
    missed          INTEGER NOT NULL DEFAULT 0,
    errors          TEXT    NOT NULL DEFAULT '[]'   -- JSON list of messages
);

CREATE INDEX runs_kind_started ON runs (kind, started_at_utc);
