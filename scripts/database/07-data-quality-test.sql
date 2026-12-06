BEGIN;

CREATE SCHEMA IF NOT EXISTS quality_test;

CREATE TABLE IF NOT EXISTS quality_test.customers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT,
    city TEXT,
    "_mcp_occurrences" INTEGER
);

INSERT INTO quality_test.customers
    (id, name, email, city, "_mcp_occurrences")
VALUES
    (1, 'Amit', 'amit@example.com', 'Pune', 10),
    (2, 'Amit', 'amit@example.com', 'Pune', 10),
    (3, 'Amit', 'amit@example.com', 'Mumbai', 20),
    (4, 'Priya', 'priya@example.com', 'Pune', 20),
    (5, 'Priya', 'priya@example.com', 'Pune', 30),
    (6, 'Rahul', NULL, 'Mumbai', 30),
    (7, 'Neha', NULL, NULL, 40),
    (8, 'Karan', 'karan@example.com', NULL, 40)
ON CONFLICT (id) DO NOTHING;

GRANT USAGE ON SCHEMA quality_test TO mcp_reader;

GRANT SELECT ON ALL TABLES IN SCHEMA quality_test
TO mcp_reader;

COMMIT;