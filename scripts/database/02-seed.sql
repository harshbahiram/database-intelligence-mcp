BEGIN;

CREATE TABLE customers (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(255),
    city VARCHAR(100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE products (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    category VARCHAR(100) NOT NULL,
    price NUMERIC(10, 2) NOT NULL CHECK (price >= 0),
    stock INTEGER NOT NULL CHECK (stock >= 0)
);

CREATE TABLE orders (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    order_date TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    status VARCHAR(20) NOT NULL CHECK (
        status IN ('pending', 'completed', 'cancelled')
    )
);

CREATE TABLE order_items (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(10, 2) NOT NULL CHECK (unit_price >= 0)
);

INSERT INTO customers (name, email, city) VALUES
    ('Amit Sharma', 'amit@example.com', 'Pune'),
    ('Priya Patil', 'priya@example.com', 'Mumbai'),
    ('Rahul Deshmukh', 'rahul@example.com', 'Pune'),
    ('Sneha Joshi', NULL, 'Nashik'),
    ('Amit Sharma', 'amit@example.com', 'Pune');

INSERT INTO products (name, category, price, stock) VALUES
    ('Laptop', 'Electronics', 65000, 20),
    ('Keyboard', 'Accessories', 1500, 50),
    ('Mouse', 'Accessories', 800, 100),
    ('Monitor', 'Electronics', 12000, 15),
    ('Headphones', 'Accessories', 2500, 30);

INSERT INTO orders (customer_id, status) VALUES
    (1, 'completed'),
    (2, 'pending'),
    (3, 'completed'),
    (1, 'cancelled'),
    (4, 'completed');

INSERT INTO order_items (
    order_id, product_id, quantity, unit_price
) VALUES
    (1, 1, 1, 65000),
    (1, 2, 2, 1500),
    (2, 3, 1, 800),
    (3, 4, 1, 12000),
    (4, 5, 2, 2500),
    (5, 2, 1, 1500);

COMMIT;