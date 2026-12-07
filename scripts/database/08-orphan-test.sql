BEGIN;

CREATE SCHEMA IF NOT EXISTS orphan_test;

CREATE TABLE IF NOT EXISTS orphan_test.customers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS orphan_test.orders (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER
);

INSERT INTO orphan_test.customers
    (id, name)
VALUES
    (1, 'Amit'),
    (2, 'Priya'),
    (3, 'Rahul')
ON CONFLICT (id) DO NOTHING;

INSERT INTO orphan_test.orders
    (id, customer_id)
VALUES
    (101, 1),
    (102, 2),
    (103, 99),
    (104, 100),
    (105, NULL),
    (106, 1)
ON CONFLICT (id) DO NOTHING;

CREATE TABLE IF NOT EXISTS orphan_test.warehouses (
    region_id INTEGER NOT NULL,
    warehouse_id INTEGER NOT NULL,
    PRIMARY KEY (region_id, warehouse_id)
);

CREATE TABLE IF NOT EXISTS orphan_test.inventory (
    id INTEGER PRIMARY KEY,
    region_id INTEGER,
    warehouse_id INTEGER
);

INSERT INTO orphan_test.warehouses
    (region_id, warehouse_id)
VALUES
    (1, 10),
    (1, 20),
    (2, 10)
ON CONFLICT DO NOTHING;

INSERT INTO orphan_test.inventory
    (id, region_id, warehouse_id)
VALUES
    (1, 1, 10),
    (2, 1, 20),
    (3, 2, 10),
    (4, 2, 20),
    (5, 99, 99),
    (6, NULL, 10),
    (7, 1, NULL),
    (8, NULL, NULL)
ON CONFLICT (id) DO NOTHING;

GRANT USAGE ON SCHEMA orphan_test TO mcp_reader;

GRANT SELECT ON ALL TABLES IN SCHEMA orphan_test
TO mcp_reader;

COMMIT;