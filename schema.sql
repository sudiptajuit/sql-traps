-- Sample shop: 7 customers, 12 orders. Tested on PostgreSQL.
-- The awkward rows are on purpose: Sara has no city, Meera has no orders,
-- order 109 has no amount, and order 110 belongs to a customer who doesn't exist.

DROP TABLE IF EXISTS customers;
CREATE TABLE customers (
  customer_id INT PRIMARY KEY,
  name TEXT NOT NULL,
  city TEXT,
  joined DATE NOT NULL
);
INSERT INTO customers VALUES
  (1, 'Asha', 'Pune', '2025-01-10'),
  (2, 'Ravi', 'Delhi', '2025-02-03'),
  (3, 'Sara', NULL, '2025-03-15'),
  (4, 'Imran', 'Mumbai', '2025-04-20'),
  (5, 'Priya', 'Pune', '2025-06-01'),
  (6, 'Kenji', 'Delhi', '2025-07-12'),
  (7, 'Meera', 'Goa', '2025-09-09');

DROP TABLE IF EXISTS orders;
CREATE TABLE orders (
  order_id INT PRIMARY KEY,
  customer_id INT NOT NULL,
  amount INT,
  status TEXT NOT NULL,
  order_date DATE NOT NULL
);
INSERT INTO orders VALUES
  (101, 1, 1200, 'DELIVERED', '2026-11-02'),
  (102, 1, 450, 'DELIVERED', '2026-11-05'),
  (103, 2, 999, 'CANCELLED', '2026-11-06'),
  (104, 4, 2300, 'DELIVERED', '2026-11-08'),
  (105, 5, 80, 'RETURNED', '2026-11-09'),
  (106, 2, 640, 'DELIVERED', '2026-11-12'),
  (107, 6, 1750, 'DELIVERED', '2026-11-15'),
  (108, 3, 300, 'DELIVERED', '2026-11-18'),
  (109, 1, NULL, 'PENDING', '2026-11-20'),
  (110, 9, 500, 'DELIVERED', '2026-11-21'),
  (111, 5, 1500, 'DELIVERED', '2026-11-25'),
  (112, 4, 210, 'CANCELLED', '2026-11-28');
