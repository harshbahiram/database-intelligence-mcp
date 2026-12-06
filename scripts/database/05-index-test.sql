BEGIN;

CREATE SCHEMA IF NOT EXISTS performance_test;

CREATE TABLE IF NOT EXISTS performance_test.events (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id INTEGER NOT NULL,
    event_type TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE INDEX IF NOT EXISTS events_user_idx
ON performance_test.events (user_id);

CREATE INDEX IF NOT EXISTS events_composite_idx
ON performance_test.events (user_id, created_at);

CREATE INDEX IF NOT EXISTS events_covering_idx
ON performance_test.events (event_type)
INCLUDE (created_at, active);

CREATE INDEX IF NOT EXISTS events_partial_idx
ON performance_test.events (user_id)
WHERE active = TRUE;

CREATE INDEX IF NOT EXISTS events_expression_idx
ON performance_test.events (LOWER(event_type));

CREATE INDEX IF NOT EXISTS events_hash_idx
ON performance_test.events USING HASH (event_type);

GRANT USAGE ON SCHEMA performance_test TO mcp_reader;

GRANT SELECT ON ALL TABLES IN SCHEMA performance_test
TO mcp_reader;

COMMIT;