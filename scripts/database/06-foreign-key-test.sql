BEGIN;

CREATE SCHEMA IF NOT EXISTS fk_test;

CREATE TABLE IF NOT EXISTS fk_test.parent (
    region_id INTEGER NOT NULL,
    warehouse_id INTEGER NOT NULL,
    PRIMARY KEY (region_id, warehouse_id)
);

CREATE TABLE IF NOT EXISTS fk_test.covered (
    id INTEGER PRIMARY KEY,
    region_id INTEGER NOT NULL,
    warehouse_id INTEGER NOT NULL,
    FOREIGN KEY (region_id, warehouse_id)
        REFERENCES fk_test.parent (region_id, warehouse_id)
);

CREATE TABLE IF NOT EXISTS fk_test.uncovered (
    id INTEGER PRIMARY KEY,
    region_id INTEGER NOT NULL,
    warehouse_id INTEGER NOT NULL,
    FOREIGN KEY (region_id, warehouse_id)
        REFERENCES fk_test.parent (region_id, warehouse_id)
);

CREATE INDEX IF NOT EXISTS covered_fk_idx
ON fk_test.covered (warehouse_id, region_id);

CREATE INDEX IF NOT EXISTS uncovered_partial_key_idx
ON fk_test.uncovered (region_id);

GRANT USAGE ON SCHEMA fk_test TO mcp_reader;

GRANT SELECT ON ALL TABLES IN SCHEMA fk_test
TO mcp_reader;

COMMIT;