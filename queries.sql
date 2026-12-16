-- 1. Top 3 orders: Which 3 orders come back?
SELECT order_id, amount
FROM orders
WHERE status = 'DELIVERED'
ORDER BY amount DESC
LIMIT 3;

-- 2. Alias in WHERE?: Does this run?  (meant to fail)
SELECT order_id, amount * 1.18 AS with_gst
FROM orders
WHERE with_gst > 1000;

-- 3. GROUP BY + HAVING: Which cities appear, and where did the customer without a city go?
SELECT city, COUNT(*) AS customers
FROM customers
WHERE city IS NOT NULL
GROUP BY city
HAVING COUNT(*) >= 2
ORDER BY customers DESC, city;

-- 4. WHERE vs HAVING: Which statuses survive both filters?
SELECT status, SUM(amount) AS total
FROM orders
WHERE amount > 500
GROUP BY status
HAVING SUM(amount) > 2000
ORDER BY total DESC;

-- 5. = NULL finds nothing: Sara has no city. Does this find her?
SELECT name, city
FROM customers
WHERE city = NULL;

-- 6. The NULL trap: Two of the 7 customers live in Pune. Do the other five come back?
SELECT name, city
FROM customers
WHERE city <> 'Pune';

-- 7. NOT IN with a NULL: How many customers are not in Pune?
SELECT name, city
FROM customers
WHERE city NOT IN ('Pune', NULL);

-- 8. COUNT(*) vs COUNT(col): When do the two counts differ?
SELECT status, COUNT(*) AS all_rows, COUNT(amount) AS with_amount
FROM orders
GROUP BY status
ORDER BY status;

-- 9. COALESCE: What does COALESCE change?
SELECT order_id, amount, COALESCE(amount, 0) AS amount_or_0
FROM orders
WHERE status IN ('PENDING', 'RETURNED');

-- 10. INNER JOIN: Which customer and which order are missing?
SELECT c.name, o.order_id, o.amount
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
ORDER BY o.order_id;

-- 11. LEFT JOIN: Who is in this result but not in the previous one?
SELECT c.name, o.order_id, o.amount
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.customer_id;

-- 12. LEFT JOIN + WHERE trap: It's a LEFT JOIN, so is Meera here?
SELECT c.name, o.order_id, o.status
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.customer_id
WHERE o.status = 'DELIVERED';

-- 13. Anti join: Who has never ordered?
SELECT c.name
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL;

-- 14. Fan-out: Pune has 2 customers. What does COUNT(*) say?
SELECT c.city, COUNT(*) AS orders, SUM(o.amount) AS spend
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
GROUP BY c.city
ORDER BY spend DESC;

-- 15. Running total: Where does the running total restart?
SELECT customer_id, order_date, amount,
  SUM(amount) OVER (PARTITION BY customer_id ORDER BY order_date) AS running
FROM orders
WHERE amount IS NOT NULL
ORDER BY customer_id, order_date;

-- 16. RANK vs DENSE_RANK: How do the three functions number the ties?
SELECT customer_id, COUNT(*) AS orders,
  ROW_NUMBER() OVER (ORDER BY COUNT(*) DESC, customer_id) AS row_num,
  RANK() OVER (ORDER BY COUNT(*) DESC) AS rnk,
  DENSE_RANK() OVER (ORDER BY COUNT(*) DESC) AS dense
FROM orders
GROUP BY customer_id
ORDER BY row_num;

-- 17. LAG: the previous row: What is prev_amount on the first row?
SELECT order_id, order_date, amount,
  LAG(amount) OVER (ORDER BY order_date) AS prev_amount,
  amount - LAG(amount) OVER (ORDER BY order_date) AS change
FROM orders
WHERE status = 'DELIVERED'
ORDER BY order_date;

-- 18. RANK in WHERE?: Does this run?  (meant to fail)
SELECT order_id, amount
FROM orders
WHERE RANK() OVER (ORDER BY amount DESC) <= 3;

-- 19. Top order per customer: What is each customer's biggest order?
WITH ranked AS (
  SELECT customer_id, order_id, amount,
    ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY amount DESC) AS rn
  FROM orders
  WHERE amount IS NOT NULL
)
SELECT customer_id, order_id, amount
FROM ranked
WHERE rn = 1
ORDER BY customer_id;

-- 20. Scalar subquery: Does the order with no amount pull the average down?
SELECT order_id, amount
FROM orders
WHERE amount > (SELECT AVG(amount) FROM orders)
ORDER BY amount DESC;

-- 21. CTE: one step at a time: Who spent more than 1500? (Cancelled orders are counted. Should they be?)
WITH spend AS (
  SELECT customer_id, SUM(amount) AS spent
  FROM orders
  GROUP BY customer_id
)
SELECT c.name, s.spent
FROM spend s
JOIN customers c ON c.customer_id = s.customer_id
WHERE s.spent > 1500
ORDER BY s.spent DESC;
