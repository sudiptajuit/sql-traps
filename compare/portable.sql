-- 2p. Repeat the expression instead of using the alias in WHERE.
SELECT order_id, amount * 1.18 AS with_gst
FROM orders
WHERE amount * 1.18 > 1000
ORDER BY order_id;

-- 7p. Keep NULL out of the list.
SELECT name, city
FROM customers
WHERE city NOT IN ('Pune')
ORDER BY name;

-- 11p. Bring a real flag from the right table, then test the flag.
SELECT c.name, CASE WHEN o.found = 1 THEN o.order_id END AS order_id
FROM customers c
LEFT JOIN (SELECT order_id, customer_id, 1 AS found FROM orders) o ON o.customer_id = c.customer_id
ORDER BY c.name, order_id;

-- 13p. Use NOT EXISTS for "who has no match".
SELECT c.name
FROM customers c
WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id);

-- 17p. Don't name a column change: MySQL reserves the word.
SELECT order_id, amount - LAG(amount) OVER (ORDER BY order_date) AS diff
FROM orders
WHERE status = 'DELIVERED'
ORDER BY order_date;

-- 22p. Say where NULLs go. NULLS LAST isn't in MySQL; this form works everywhere.
SELECT order_id, amount
FROM orders
ORDER BY CASE WHEN amount IS NULL THEN 1 ELSE 0 END, amount DESC
LIMIT 1;

-- 23p. The same for low to high.
SELECT order_id, amount
FROM orders
ORDER BY CASE WHEN amount IS NULL THEN 1 ELSE 0 END, amount
LIMIT 1;

-- 24p. Make one side a decimal when you want 2.5.
SELECT 5 / 2.0 AS result;

-- 25p. Turn a zero divisor into NULL.
SELECT 10 / NULLIF(0, 0) AS result;

-- 26p. Replace the NULL before you join the text.
SELECT CONCAT(name, '-', COALESCE(city, '')) AS label
FROM customers
WHERE customer_id = 3;

-- 27p. Use CONCAT, not ||.
SELECT CONCAT(name, '-', city) AS label
FROM customers
WHERE customer_id = 1;

-- 28p. Lower both sides when case shouldn't matter.
SELECT name
FROM customers
WHERE LOWER(city) = LOWER('pune')
ORDER BY name;

-- 29p. Aggregate every column you don't group by.
SELECT city, MIN(name) AS first_name, COUNT(*) AS customers
FROM customers
WHERE city IS NOT NULL
GROUP BY city
ORDER BY city;

-- 34p. Give ROUND an exact decimal.
SELECT ROUND(CAST(2.5 AS DECIMAL(10, 1))) AS result;

-- 37p. Repeat the aggregate in HAVING.
SELECT city, COUNT(*) AS n
FROM customers
GROUP BY city
HAVING COUNT(*) >= 2
ORDER BY city;

-- 38p. Make one side a decimal here too.
SELECT -5 / 2.0 AS result;
