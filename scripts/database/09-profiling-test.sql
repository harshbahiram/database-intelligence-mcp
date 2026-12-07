BEGIN;

CREATE SCHEMA IF NOT EXISTS profiling_test;

CREATE TABLE IF NOT EXISTS profiling_test.records (
    id INTEGER PRIMARY KEY,
    amount NUMERIC(10, 2),
    category TEXT,
    description TEXT,
    recorded_date DATE,
    active BOOLEAN,
    metadata JSON
);

INSERT INTO profiling_test.records
VALUES
    (1, 100, 'A', 'Hello', '2026-01-01', TRUE, '{}'),
    (2, 200, 'A', 'World', '2026-01-02', TRUE, '{}'),
    (3, 300, 'B', '', '2026-01-03', FALSE, '{}'),
    (4, 400, 'B', '   ', '2026-01-04', FALSE, '{}'),
    (5, 500, 'C', 'Database', '2026-01-05', TRUE, '{}'),
    (6, NULL, NULL, NULL, NULL, NULL, NULL)
ON CONFLICT (id) DO NOTHING;

CREATE TABLE IF NOT EXISTS profiling_test.empty_records (
    id INTEGER PRIMARY KEY,
    amount NUMERIC(10, 2),
    description TEXT
);

GRANT USAGE ON SCHEMA profiling_test TO mcp_reader;

GRANT SELECT ON ALL TABLES IN SCHEMA profiling_test
TO mcp_reader;

COMMIT;