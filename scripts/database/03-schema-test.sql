BEGIN;

CREATE SCHEMA IF NOT EXISTS schema_test;

CREATE TABLE IF NOT EXISTS schema_test.warehouses (
    region_id INTEGER NOT NULL,
    warehouse_id INTEGER NOT NULL,
    PRIMARY KEY (region_id, warehouse_id)
);

CREATE TABLE IF NOT EXISTS schema_test.inventory (
    id INTEGER PRIMARY KEY,
    region_id INTEGER NOT NULL,
    warehouse_id INTEGER NOT NULL,
    FOREIGN KEY (region_id, warehouse_id)
        REFERENCES schema_test.warehouses (
            region_id, warehouse_id
        )
);

GRANT USAGE ON SCHEMA schema_test TO mcp_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA schema_test TO mcp_reader;

COMMIT;