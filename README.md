# SQL traps: predict the output, then compare 6 databases

Short SQL queries that look obvious and often aren't. Read the query, guess the result, then open the answer.

**New: the same SQL on 6 databases.** We ran 39 queries on PostgreSQL, MySQL, SQLite, DuckDB, Spark and ClickHouse with the same data, and 20 of them don't behave the same everywhere. [See all 20, with a tested version that works on all 6 for 16 of them](DATABASES.md).

| Query | PostgreSQL | MySQL | SQLite | DuckDB | Spark | ClickHouse |
|---|---|---|---|---|---|---|
| Who has never ordered? (`LEFT JOIN ... IS NULL`) | Meera | Meera | Meera | Meera | Meera | nobody |
| Top row of `ORDER BY amount DESC` | the NULL | 2300 | 2300 | 2300 | 2300 | 2300 |
| `5 / 2` | 2 | 2.5 | 2 | 2.5 | 2.5 | 2.5 |
| `10 / 0` | error | NULL | NULL | infinity | error | infinity |
| `CONCAT('Sara', '-', NULL)` | Sara- | NULL | Sara- | Sara- | NULL | NULL |
| `city = 'pune'` when the row says Pune | no match | match | no match | no match | no match | no match |

Default settings, tested on 28 December 2026. Versions and limits are in [DATABASES.md](DATABASES.md).

**PySpark too:** [15 PySpark traps](PYSPARK.md), run on Spark 4.0.1. Three of them stop the job in Spark 4 where ANSI mode off gives you NULL or a wrong number.

**dbt and Delta Lake:** [8 dbt traps](dbt/README.md) where the run is green and the data is wrong, and [8 Delta Lake traps](delta/README.md) with MERGE, VACUUM and overwrite.

## The 21 traps

Everything runs on two tiny tables (7 customers, 12 orders), so you can check each answer by eye. The answers below are real PostgreSQL output, not typed by hand.

## Run it yourself

```bash
createdb sqltraps
psql -d sqltraps -f schema.sql
psql -d sqltraps
```

No database? Step through queries like these in the browser with the free [SQL Query Visualizer](https://teachtrails.com/tools/sql-visualizer/): it shows which rows each clause keeps or drops. No sign-up.

## The data

`customers`

```text
 customer_id | name  |  city  |   joined   
-------------+-------+--------+------------
           1 | Asha  | Pune   | 2025-01-10
           2 | Ravi  | Delhi  | 2025-02-03
           3 | Sara  | NULL   | 2025-03-15
           4 | Imran | Mumbai | 2025-04-20
           5 | Priya | Pune   | 2025-06-01
           6 | Kenji | Delhi  | 2025-07-12
           7 | Meera | Goa    | 2025-09-09
(7 rows)
```

`orders`

```text
 order_id | customer_id | amount |  status   | order_date 
----------+-------------+--------+-----------+------------
      101 |           1 |   1200 | DELIVERED | 2026-11-02
      102 |           1 |    450 | DELIVERED | 2026-11-05
      103 |           2 |    999 | CANCELLED | 2026-11-06
      104 |           4 |   2300 | DELIVERED | 2026-11-08
      105 |           5 |     80 | RETURNED  | 2026-11-09
      106 |           2 |    640 | DELIVERED | 2026-11-12
      107 |           6 |   1750 | DELIVERED | 2026-11-15
      108 |           3 |    300 | DELIVERED | 2026-11-18
      109 |           1 |   NULL | PENDING   | 2026-11-20
      110 |           9 |    500 | DELIVERED | 2026-11-21
      111 |           5 |   1500 | DELIVERED | 2026-11-25
      112 |           4 |    210 | CANCELLED | 2026-11-28
(12 rows)
```

Awkward on purpose: Sara has no city, Meera has no orders, order 109 has no amount, and order 110 belongs to a customer who doesn't exist.

## Order of execution

### 1. Top 3 orders

Which 3 orders come back?

```sql
SELECT order_id, amount
FROM orders
WHERE status = 'DELIVERED'
ORDER BY amount DESC
LIMIT 3;
```

<details><summary>Answer</summary>

```text
 order_id | amount 
----------+--------
      104 |   2300
      107 |   1750
      111 |   1500
(3 rows)
```

- Execution order: FROM → WHERE → SELECT → ORDER BY → LIMIT.
- LIMIT only means “top 3” together with ORDER BY.

</details>

### 2. Alias in WHERE?

Does this run?

```sql
SELECT order_id, amount * 1.18 AS with_gst
FROM orders
WHERE with_gst > 1000;
```

<details><summary>Answer</summary>

```text
ERROR:  column "with_gst" does not exist
LINE 3: WHERE with_gst > 1000;
              ^
```

- WHERE runs before SELECT, so SELECT's aliases don't exist there yet.
- Repeat the expression (WHERE amount * 1.18 > 1000) or use a CTE.
- ORDER BY runs after SELECT, so it can use aliases.

What you probably meant:

```sql
SELECT order_id, amount * 1.18 AS with_gst
FROM orders
WHERE amount * 1.18 > 1000;
```

```text
 order_id | with_gst 
----------+----------
      101 |  1416.00
      103 |  1178.82
      104 |  2714.00
      107 |  2065.00
      111 |  1770.00
(5 rows)
```

</details>

### 3. GROUP BY + HAVING

Which cities appear, and where did the customer without a city go?

```sql
SELECT city, COUNT(*) AS customers
FROM customers
WHERE city IS NOT NULL
GROUP BY city
HAVING COUNT(*) >= 2
ORDER BY customers DESC, city;
```

<details><summary>Answer</summary>

```text
 city  | customers 
-------+-----------
 Delhi |         2
 Pune  |         2
(2 rows)
```

- WHERE filters rows before grouping; HAVING filters groups after.
- Full order: FROM → WHERE → GROUP BY → HAVING → SELECT → ORDER BY → LIMIT.

</details>

### 4. WHERE vs HAVING

Which statuses survive both filters?

```sql
SELECT status, SUM(amount) AS total
FROM orders
WHERE amount > 500
GROUP BY status
HAVING SUM(amount) > 2000
ORDER BY total DESC;
```

<details><summary>Answer</summary>

```text
  status   | total 
-----------+-------
 DELIVERED |  7390
(1 row)
```

- WHERE drops small orders before grouping; HAVING drops small groups after.
- You can't write WHERE SUM(amount) > 2000: groups don't exist yet in WHERE.

</details>

More on this: [SQL order of execution](https://teachtrails.com/sql-order-of-execution/)

## NULL

### 5. = NULL finds nothing

Sara has no city. Does this find her?

```sql
SELECT name, city
FROM customers
WHERE city = NULL;
```

<details><summary>Answer</summary>

```text
 name | city 
------+------
(0 rows)
```

- Anything = NULL is NULL (unknown), never true, so no row passes.
- Use WHERE city IS NULL.

What you probably meant:

```sql
SELECT name, city
FROM customers
WHERE city IS NULL;
```

```text
 name | city 
------+------
 Sara | NULL
(1 row)
```

</details>

### 6. The NULL trap

Two of the 7 customers live in Pune. Do the other five come back?

```sql
SELECT name, city
FROM customers
WHERE city <> 'Pune';
```

<details><summary>Answer</summary>

```text
 name  |  city  
-------+--------
 Ravi  | Delhi
 Imran | Mumbai
 Kenji | Delhi
 Meera | Goa
(4 rows)
```

- Comparing with NULL gives NULL (unknown), not true, so the row is dropped.
- To keep it: WHERE city <> 'Pune' OR city IS NULL (or city IS DISTINCT FROM 'Pune').

What you probably meant:

```sql
SELECT name, city
FROM customers
WHERE city IS DISTINCT FROM 'Pune';
```

```text
 name  |  city  
-------+--------
 Ravi  | Delhi
 Sara  | NULL
 Imran | Mumbai
 Kenji | Delhi
 Meera | Goa
(5 rows)
```

</details>

### 7. NOT IN with a NULL

How many customers are not in Pune?

```sql
SELECT name, city
FROM customers
WHERE city NOT IN ('Pune', NULL);
```

<details><summary>Answer</summary>

```text
 name | city 
------+------
(0 rows)
```

- x NOT IN ('Pune', NULL) means x <> 'Pune' AND x <> NULL, and x <> NULL is always NULL.
- One NULL in a NOT IN list (often from a subquery) returns nothing. Use NOT EXISTS or filter the NULLs out.

What you probably meant:

```sql
SELECT name, city
FROM customers
WHERE city NOT IN ('Pune');
```

```text
 name  |  city  
-------+--------
 Ravi  | Delhi
 Imran | Mumbai
 Kenji | Delhi
 Meera | Goa
(4 rows)
```

</details>

### 8. COUNT(*) vs COUNT(col)

When do the two counts differ?

```sql
SELECT status, COUNT(*) AS all_rows, COUNT(amount) AS with_amount
FROM orders
GROUP BY status
ORDER BY status;
```

<details><summary>Answer</summary>

```text
  status   | all_rows | with_amount 
-----------+----------+-------------
 CANCELLED |        2 |           2
 DELIVERED |        8 |           8
 PENDING   |        1 |           0
 RETURNED  |        1 |           1
(4 rows)
```

- COUNT(*) counts rows; COUNT(amount) counts only non-NULL amounts.
- PENDING has 1 row but 0 amounts.

</details>

### 9. COALESCE

What does COALESCE change?

```sql
SELECT order_id, amount, COALESCE(amount, 0) AS amount_or_0
FROM orders
WHERE status IN ('PENDING', 'RETURNED');
```

<details><summary>Answer</summary>

```text
 order_id | amount | amount_or_0 
----------+--------+-------------
      105 |     80 |          80
      109 |   NULL |           0
(2 rows)
```

- COALESCE returns the first value that isn't NULL.
- Use it in SELECT to show a default; think twice before using 0 in averages.

</details>

More on this: [NULL in SQL](https://teachtrails.com/guides/sql-null-handling/)

## Joins

### 10. INNER JOIN

Which customer and which order are missing?

```sql
SELECT c.name, o.order_id, o.amount
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
ORDER BY o.order_id;
```

<details><summary>Answer</summary>

```text
 name  | order_id | amount 
-------+----------+--------
 Asha  |      101 |   1200
 Asha  |      102 |    450
 Ravi  |      103 |    999
 Imran |      104 |   2300
 Priya |      105 |     80
 Ravi  |      106 |    640
 Kenji |      107 |   1750
 Sara  |      108 |    300
 Asha  |      109 |   NULL
 Priya |      111 |   1500
 Imran |      112 |    210
(11 rows)
```

- JOIN keeps only rows that match on both sides: Meera (no orders) and order 110 (no customer) are gone.
- A customer with 3 orders appears 3 times.

</details>

### 11. LEFT JOIN

Who is in this result but not in the previous one?

```sql
SELECT c.name, o.order_id, o.amount
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.customer_id;
```

<details><summary>Answer</summary>

```text
 name  | order_id | amount 
-------+----------+--------
 Asha  |      101 |   1200
 Asha  |      102 |    450
 Ravi  |      103 |    999
 Imran |      104 |   2300
 Priya |      105 |     80
 Ravi  |      106 |    640
 Kenji |      107 |   1750
 Sara  |      108 |    300
 Asha  |      109 |   NULL
 Priya |      111 |   1500
 Imran |      112 |    210
 Meera |     NULL |   NULL
(12 rows)
```

- LEFT JOIN keeps every row on the left, with NULLs where nothing matched (Meera).
- Order 110 (customer 9) has no customer, so it isn't here.

</details>

### 12. LEFT JOIN + WHERE trap

It's a LEFT JOIN, so is Meera here?

```sql
SELECT c.name, o.order_id, o.status
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.customer_id
WHERE o.status = 'DELIVERED';
```

<details><summary>Answer</summary>

```text
 name  | order_id |  status   
-------+----------+-----------
 Asha  |      102 | DELIVERED
 Asha  |      101 | DELIVERED
 Ravi  |      106 | DELIVERED
 Sara  |      108 | DELIVERED
 Imran |      104 | DELIVERED
 Priya |      111 | DELIVERED
 Kenji |      107 | DELIVERED
(7 rows)
```

- A WHERE on the right table removes the NULL rows, so the LEFT JOIN acts like an INNER JOIN.
- Put the condition in ON instead: LEFT JOIN orders o ON … AND o.status = 'DELIVERED'.

What you probably meant:

```sql
SELECT c.name, o.order_id, o.status
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.customer_id
 AND o.status = 'DELIVERED';
```

```text
 name  | order_id |  status   
-------+----------+-----------
 Asha  |      102 | DELIVERED
 Asha  |      101 | DELIVERED
 Ravi  |      106 | DELIVERED
 Sara  |      108 | DELIVERED
 Imran |      104 | DELIVERED
 Priya |      111 | DELIVERED
 Kenji |      107 | DELIVERED
 Meera |     NULL | NULL
(8 rows)
```

</details>

### 13. Anti join

Who has never ordered?

```sql
SELECT c.name
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL;
```

<details><summary>Answer</summary>

```text
 name  
-------
 Meera
(1 row)
```

- LEFT JOIN, then keep rows where the right side is NULL: that's “in A but not in B”.
- NOT EXISTS does the same and is often clearer.

</details>

### 14. Fan-out

Pune has 2 customers. What does COUNT(*) say?

```sql
SELECT c.city, COUNT(*) AS orders, SUM(o.amount) AS spend
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
GROUP BY c.city
ORDER BY spend DESC;
```

<details><summary>Answer</summary>

```text
  city  | orders | spend 
--------+--------+-------
 Delhi  |      3 |  3389
 Pune   |      5 |  3230
 Mumbai |      2 |  2510
 NULL   |      1 |   300
(4 rows)
```

- Each customer appears once per order after the JOIN, so COUNT(*) counts orders, not customers.
- SUM ignores NULL amounts; COUNT(*) still counts those rows.

What you probably meant:

```sql
SELECT c.city, COUNT(DISTINCT c.customer_id) AS customers, SUM(o.amount) AS spend
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
GROUP BY c.city
ORDER BY spend DESC;
```

```text
  city  | customers | spend 
--------+-----------+-------
 Delhi  |         2 |  3389
 Pune   |         2 |  3230
 Mumbai |         1 |  2510
 NULL   |         1 |   300
(4 rows)
```

</details>

More on this: [LEFT JOIN vs INNER JOIN](https://teachtrails.com/guides/left-join-vs-inner-join/)

## Window functions

### 15. Running total

Where does the running total restart?

```sql
SELECT customer_id, order_date, amount,
  SUM(amount) OVER (PARTITION BY customer_id ORDER BY order_date) AS running
FROM orders
WHERE amount IS NOT NULL
ORDER BY customer_id, order_date;
```

<details><summary>Answer</summary>

```text
 customer_id | order_date | amount | running 
-------------+------------+--------+---------
           1 | 2026-11-02 |   1200 |    1200
           1 | 2026-11-05 |    450 |    1650
           2 | 2026-11-06 |    999 |     999
           2 | 2026-11-12 |    640 |    1639
           3 | 2026-11-18 |    300 |     300
           4 | 2026-11-08 |   2300 |    2300
           4 | 2026-11-28 |    210 |    2510
           5 | 2026-11-09 |     80 |      80
           5 | 2026-11-25 |   1500 |    1580
           6 | 2026-11-15 |   1750 |    1750
           9 | 2026-11-21 |    500 |     500
(11 rows)
```

- PARTITION BY restarts the total for each customer; ORDER BY makes it run row by row.
- Every row stays, unlike GROUP BY.

</details>

### 16. RANK vs DENSE_RANK

How do the three functions number the ties?

```sql
SELECT customer_id, COUNT(*) AS orders,
  ROW_NUMBER() OVER (ORDER BY COUNT(*) DESC, customer_id) AS row_num,
  RANK() OVER (ORDER BY COUNT(*) DESC) AS rnk,
  DENSE_RANK() OVER (ORDER BY COUNT(*) DESC) AS dense
FROM orders
GROUP BY customer_id
ORDER BY row_num;
```

<details><summary>Answer</summary>

```text
 customer_id | orders | row_num | rnk | dense 
-------------+--------+---------+-----+-------
           1 |      3 |       1 |   1 |     1
           2 |      2 |       2 |   2 |     2
           4 |      2 |       3 |   2 |     2
           5 |      2 |       4 |   2 |     2
           3 |      1 |       5 |   5 |     3
           6 |      1 |       6 |   5 |     3
           9 |      1 |       7 |   5 |     3
(7 rows)
```

- Window functions run after GROUP BY, so they can rank groups.
- Ties: RANK skips numbers (1, 2, 2, 2, 5), DENSE_RANK doesn't (1, 2, 2, 2, 3), ROW_NUMBER never ties.

</details>

### 17. LAG: the previous row

What is prev_amount on the first row?

```sql
SELECT order_id, order_date, amount,
  LAG(amount) OVER (ORDER BY order_date) AS prev_amount,
  amount - LAG(amount) OVER (ORDER BY order_date) AS change
FROM orders
WHERE status = 'DELIVERED'
ORDER BY order_date;
```

<details><summary>Answer</summary>

```text
 order_id | order_date | amount | prev_amount | change 
----------+------------+--------+-------------+--------
      101 | 2026-11-02 |   1200 |        NULL |   NULL
      102 | 2026-11-05 |    450 |        1200 |   -750
      104 | 2026-11-08 |   2300 |         450 |   1850
      106 | 2026-11-12 |    640 |        2300 |  -1660
      107 | 2026-11-15 |   1750 |         640 |   1110
      108 | 2026-11-18 |    300 |        1750 |  -1450
      110 | 2026-11-21 |    500 |         300 |    200
      111 | 2026-11-25 |   1500 |         500 |   1000
(8 rows)
```

- LAG reads the row before in the window's order; the first row has none (NULL).
- LEAD reads the row after.

</details>

### 18. RANK in WHERE?

Does this run?

```sql
SELECT order_id, amount
FROM orders
WHERE RANK() OVER (ORDER BY amount DESC) <= 3;
```

<details><summary>Answer</summary>

```text
ERROR:  window functions are not allowed in WHERE
LINE 3: WHERE RANK() OVER (ORDER BY amount DESC) <= 3;
              ^
```

- Window functions run in SELECT, after WHERE, so WHERE can't use them.
- Compute the rank in a CTE, then filter: WITH r AS (…) SELECT * FROM r WHERE rnk <= 3 (or QUALIFY in Snowflake/DuckDB).

What you probably meant:

```sql
WITH ranked AS (
  SELECT order_id, amount, RANK() OVER (ORDER BY amount DESC NULLS LAST) AS rnk
  FROM orders
)
SELECT order_id, amount
FROM ranked
WHERE rnk <= 3;
```

```text
 order_id | amount 
----------+--------
      104 |   2300
      107 |   1750
      111 |   1500
(3 rows)
```

</details>

### 19. Top order per customer

What is each customer's biggest order?

```sql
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
```

<details><summary>Answer</summary>

```text
 customer_id | order_id | amount 
-------------+----------+--------
           1 |      101 |   1200
           2 |      103 |    999
           3 |      108 |    300
           4 |      104 |   2300
           5 |      111 |   1500
           6 |      107 |   1750
           9 |      110 |    500
(7 rows)
```

- The classic “top N per group”: number the rows per group, then keep rn = 1.
- WHERE rn = 1 works only outside the CTE, because WHERE runs before window functions.

</details>

More on this: [SQL window functions](https://teachtrails.com/guides/sql-window-functions/)

## Subqueries and CTEs

### 20. Scalar subquery

Does the order with no amount pull the average down?

```sql
SELECT order_id, amount
FROM orders
WHERE amount > (SELECT AVG(amount) FROM orders)
ORDER BY amount DESC;
```

<details><summary>Answer</summary>

```text
 order_id | amount 
----------+--------
      104 |   2300
      107 |   1750
      111 |   1500
      101 |   1200
      103 |    999
(5 rows)
```

- The inner query runs first, once, and becomes one number.
- AVG skips the NULL amount, so it's the average of 11 orders.

</details>

### 21. CTE: one step at a time

Who spent more than 1500? (Cancelled orders are counted. Should they be?)

```sql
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
```

<details><summary>Answer</summary>

```text
 name  | spent 
-------+-------
 Imran |  2510
 Kenji |  1750
 Asha  |  1650
 Ravi  |  1639
 Priya |  1580
(5 rows)
```

- The CTE runs first and becomes a table called spend.
- Each step is small and readable; the database treats it like a subquery.

</details>

More on this: [SQL Query Visualizer](https://teachtrails.com/tools/sql-visualizer/)

## Run it on 6 databases

```bash
python3 compare/run.py postgresql   # also: mysql, clickhouse (Docker), sqlite, duckdb, spark
python3 compare/report.py           # checks the results and writes DATABASES.md
```

The rows each database returned are saved in [compare/results](compare/results).

## Spotted a mistake?

Open an issue with the query, your database and version, and what you got.

## About

Made by [TeachTrails](https://teachtrails.com/), which sells hands-on [data engineering](https://teachtrails.com/data-engineering/zero-to-hero/), full-stack, AI and interview courses. Everything in this repo is free to use (MIT).
