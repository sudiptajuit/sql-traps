# Same SQL, different answer: 6 databases compared

We ran 39 short queries on 6 databases with the same data. **20 of them don't behave the same everywhere.** Some stop with an error. The risky ones run and return different rows.

Tested on 28 December 2026 with default settings: PostgreSQL 18.7, MySQL 8.4.13, SQLite 3.54.0, DuckDB 2.0.1, Spark 4.0.1, ClickHouse 26.12.9.19.

Every result below comes from the saved output in [compare/results](compare/results). [compare/run.py](compare/run.py) runs it all again, and this page is written from those files.

## All the differences

| # | Query | PostgreSQL | MySQL | SQLite | DuckDB | Spark | ClickHouse |
|---|---|---|---|---|---|---|---|
| [2](#query-2) | Alias in WHERE? | error | error | 5 rows | 5 rows | error | 5 rows |
| [7](#query-7) | NOT IN with a NULL | 0 rows | 0 rows | 0 rows | 0 rows | 0 rows | 4 rows |
| [11](#query-11) | LEFT JOIN, no match | order_id NULL | order_id NULL | order_id NULL | order_id NULL | order_id NULL | order_id 0 |
| [13](#query-13) | Anti join | Meera | Meera | Meera | Meera | Meera | nobody |
| [17](#query-17) | A column named change | 8 rows | error | 8 rows | 8 rows | 8 rows | 8 rows |
| [22](#query-22) | Top amount | 109 (NULL) | 104 (2300) | 104 (2300) | 104 (2300) | 104 (2300) | 104 (2300) |
| [23](#query-23) | Lowest amount | 105 (80) | 109 (NULL) | 109 (NULL) | 105 (80) | 109 (NULL) | 105 (80) |
| [24](#query-24) | Whole-number division | 2 | 2.5 | 2 | 2.5 | 2.5 | 2.5 |
| [25](#query-25) | Divide by zero | error | NULL | NULL | infinity | error | infinity |
| [26](#query-26) | CONCAT with a NULL | Sara- | NULL | Sara- | Sara- | NULL | NULL |
| [27](#query-27) | The \|\| operator | Asha-Pune | 0 | Asha-Pune | Asha-Pune | Asha-Pune | Asha-Pune |
| [28](#query-28) | Upper and lower case | 0 rows | 2 rows | 0 rows | 0 rows | 0 rows | 0 rows |
| [29](#query-29) | A column that isn't grouped | error | error | 5 rows | error | error | error |
| [31](#query-31) | GREATEST with a NULL | 5 | NULL | error | 5 | 5 | 5 |
| [32](#query-32) | Text plus a number | 6 | 6 | 6 | error | 6 | error |
| [33](#query-33) | Text that isn't a number | error | 1 | 1 | error | error | error |
| [34](#query-34) | Rounding a half | 3 | 3 | 3 | 3 | 3 | 2 |
| [35](#query-35) | LENGTH of an accented word | 4 | 5 | 4 | 4 | 4 | 5 |
| [37](#query-37) | HAVING with an alias | error | 2 rows | 2 rows | 2 rows | 2 rows | 2 rows |
| [38](#query-38) | Negative division | -2 | -2.5 | -2 | -2.5 | -2.5 | -2.5 |

"Error" means the database refused to run the query. For 22 and 23 the table shows the order that comes first, with its amount.

<a id="query-2"></a>

## 2. Alias in WHERE?

Does this run?

```sql
SELECT order_id, amount * 1.18 AS with_gst
FROM orders
WHERE with_gst > 1000;
```

- **error**: PostgreSQL, MySQL, Spark
- **5 rows**: SQLite, DuckDB, ClickHouse

WHERE runs before SELECT, so standard SQL can't see the alias. SQLite, DuckDB and ClickHouse allow it anyway.

**Same rows on all 6:** Repeat the expression instead of using the alias in WHERE.

```sql
SELECT order_id, amount * 1.18 AS with_gst
FROM orders
WHERE amount * 1.18 > 1000
ORDER BY order_id;
```

<a id="query-7"></a>

## 7. NOT IN with a NULL

How many customers are not in Pune?

```sql
SELECT name, city
FROM customers
WHERE city NOT IN ('Pune', NULL);
```

- **0 rows**: PostgreSQL, MySQL, SQLite, DuckDB, Spark
- **4 rows**: ClickHouse

`x NOT IN ('Pune', NULL)` is unknown, never true, so no row passes. ClickHouse ignores the NULL in the list by default.

**Same rows on all 6:** Keep NULL out of the list.

```sql
SELECT name, city
FROM customers
WHERE city NOT IN ('Pune')
ORDER BY name;
```

<a id="query-11"></a>

## 11. LEFT JOIN, no match

Meera has no orders. What is her `order_id`?

```sql
SELECT c.name, o.order_id, o.amount
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.customer_id;
```

- **order_id NULL**: PostgreSQL, MySQL, SQLite, DuckDB, Spark
- **order_id 0**: ClickHouse

Meera has no orders, so her `order_id` should be NULL. ClickHouse fills it with the column's default, 0, unless you set `join_use_nulls = 1`.

**Same rows on all 6:** Bring a real flag from the right table, then test the flag.

```sql
SELECT c.name, CASE WHEN o.found = 1 THEN o.order_id END AS order_id
FROM customers c
LEFT JOIN (SELECT order_id, customer_id, 1 AS found FROM orders) o ON o.customer_id = c.customer_id
ORDER BY c.name, order_id;
```

<a id="query-13"></a>

## 13. Anti join

Who has never ordered?

```sql
SELECT c.name
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL;
```

- **Meera**: PostgreSQL, MySQL, SQLite, DuckDB, Spark
- **nobody**: ClickHouse

`WHERE o.order_id IS NULL` finds unmatched rows only if they are NULL. In ClickHouse they are 0, so the query finds nobody and gives no error.

**Same rows on all 6:** Use NOT EXISTS for "who has no match".

```sql
SELECT c.name
FROM customers c
WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id);
```

<a id="query-17"></a>

## 17. A column named change

Does this run?

```sql
SELECT order_id, order_date, amount,
  LAG(amount) OVER (ORDER BY order_date) AS prev_amount,
  amount - LAG(amount) OVER (ORDER BY order_date) AS change
FROM orders
WHERE status = 'DELIVERED'
ORDER BY order_date;
```

- **8 rows**: PostgreSQL, SQLite, DuckDB, Spark, ClickHouse
- **error**: MySQL

`change` is a reserved word in MySQL. The window function itself is fine there.

**Same rows on all 6:** Don't name a column change: MySQL reserves the word.

```sql
SELECT order_id, amount - LAG(amount) OVER (ORDER BY order_date) AS diff
FROM orders
WHERE status = 'DELIVERED'
ORDER BY order_date;
```

<a id="query-22"></a>

## 22. Top amount

Which order comes first when you sort from high to low?

```sql
SELECT order_id, amount
FROM orders
ORDER BY amount DESC
LIMIT 1;
```

- **109 (NULL)**: PostgreSQL
- **104 (2300)**: MySQL, SQLite, DuckDB, Spark, ClickHouse

PostgreSQL treats NULL as the largest value, so it comes first from high to low.

**Same rows on all 6:** Say where NULLs go. NULLS LAST isn't in MySQL; this form works everywhere.

```sql
SELECT order_id, amount
FROM orders
ORDER BY CASE WHEN amount IS NULL THEN 1 ELSE 0 END, amount DESC
LIMIT 1;
```

<a id="query-23"></a>

## 23. Lowest amount

Which order comes first when you sort from low to high?

```sql
SELECT order_id, amount
FROM orders
ORDER BY amount
LIMIT 1;
```

- **105 (80)**: PostgreSQL, DuckDB, ClickHouse
- **109 (NULL)**: MySQL, SQLite, Spark

MySQL, SQLite and Spark treat NULL as the smallest value, so it comes first from low to high.

**Same rows on all 6:** The same for low to high.

```sql
SELECT order_id, amount
FROM orders
ORDER BY CASE WHEN amount IS NULL THEN 1 ELSE 0 END, amount
LIMIT 1;
```

<a id="query-24"></a>

## 24. Whole-number division

Is 5 / 2 equal to 2 or 2.5?

```sql
SELECT 5 / 2 AS result;
```

- **2**: PostgreSQL, SQLite
- **2.5**: MySQL, DuckDB, Spark, ClickHouse

PostgreSQL and SQLite keep whole numbers whole. The others return a decimal.

**Same rows on all 6:** Make one side a decimal when you want 2.5.

```sql
SELECT 5 / 2.0 AS result;
```

<a id="query-25"></a>

## 25. Divide by zero

Error, NULL or infinity?

```sql
SELECT 10 / 0 AS result;
```

- **error**: PostgreSQL, Spark
- **NULL**: MySQL, SQLite
- **infinity**: DuckDB, ClickHouse

Two stop with an error, two return NULL and two return infinity. NULL and infinity can go unnoticed.

**Same rows on all 6:** Turn a zero divisor into NULL.

```sql
SELECT 10 / NULLIF(0, 0) AS result;
```

<a id="query-26"></a>

## 26. CONCAT with a NULL

What does Sara's label say?

```sql
SELECT name, CONCAT(name, '-', city) AS label
FROM customers
WHERE customer_id = 3;
```

- **Sara-**: PostgreSQL, SQLite, DuckDB
- **NULL**: MySQL, Spark, ClickHouse

`CONCAT` skips the NULL in PostgreSQL, SQLite and DuckDB. In the others one NULL makes the whole text NULL.

**Same rows on all 6:** Replace the NULL before you join the text.

```sql
SELECT CONCAT(name, '-', COALESCE(city, '')) AS label
FROM customers
WHERE customer_id = 3;
```

<a id="query-27"></a>

## 27. The || operator

Does || join text?

```sql
SELECT name || '-' || city AS label
FROM customers
WHERE customer_id = 1;
```

- **Asha-Pune**: PostgreSQL, SQLite, DuckDB, Spark, ClickHouse
- **0**: MySQL

In MySQL `||` means OR by default, so it returns 0 instead of joining the text.

**Same rows on all 6:** Use CONCAT, not ||.

```sql
SELECT CONCAT(name, '-', city) AS label
FROM customers
WHERE customer_id = 1;
```

<a id="query-28"></a>

## 28. Upper and lower case

Does 'pune' find the 2 customers in Pune?

```sql
SELECT name
FROM customers
WHERE city = 'pune'
ORDER BY name;
```

- **0 rows**: PostgreSQL, SQLite, DuckDB, Spark, ClickHouse
- **2 rows**: MySQL

MySQL's default collation ignores case. The others compare text exactly.

**Same rows on all 6:** Lower both sides when case shouldn't matter.

```sql
SELECT name
FROM customers
WHERE LOWER(city) = LOWER('pune')
ORDER BY name;
```

<a id="query-29"></a>

## 29. A column that isn't grouped

Does this run?

```sql
SELECT city, name, COUNT(*) AS customers
FROM customers
GROUP BY city
ORDER BY city;
```

- **error**: PostgreSQL, MySQL, DuckDB, Spark, ClickHouse
- **5 rows**: SQLite

Which name should Pune show? SQLite picks one and doesn't warn you. The others refuse.

**Same rows on all 6:** Aggregate every column you don't group by.

```sql
SELECT city, MIN(name) AS first_name, COUNT(*) AS customers
FROM customers
WHERE city IS NOT NULL
GROUP BY city
ORDER BY city;
```

<a id="query-31"></a>

## 31. GREATEST with a NULL

5 or NULL?

```sql
SELECT GREATEST(5, NULL) AS result;
```

- **5**: PostgreSQL, DuckDB, Spark, ClickHouse
- **NULL**: MySQL
- **error**: SQLite

SQLite has no `GREATEST`. MySQL returns NULL if any value is NULL. The others skip the NULL.

<a id="query-32"></a>

## 32. Text plus a number

Does '5' + 1 work?

```sql
SELECT '5' + 1 AS result;
```

- **6**: PostgreSQL, MySQL, SQLite, Spark
- **error**: DuckDB, ClickHouse

DuckDB and ClickHouse won't add text to a number without a cast.

<a id="query-33"></a>

## 33. Text that isn't a number

And 'abc' + 1?

```sql
SELECT 'abc' + 1 AS result;
```

- **error**: PostgreSQL, DuckDB, Spark, ClickHouse
- **1**: MySQL, SQLite

MySQL and SQLite read 'abc' as 0. The others stop with an error.

<a id="query-34"></a>

## 34. Rounding a half

Is ROUND(2.5) 2 or 3?

```sql
SELECT ROUND(2.5) AS result;
```

- **3**: PostgreSQL, MySQL, SQLite, DuckDB, Spark
- **2**: ClickHouse

ClickHouse rounds a floating-point half to the nearest even number, so 2.5 becomes 2.

**Same rows on all 6:** Give ROUND an exact decimal.

```sql
SELECT ROUND(CAST(2.5 AS DECIMAL(10, 1))) AS result;
```

<a id="query-35"></a>

## 35. LENGTH of an accented word

How long is 'café'?

```sql
SELECT LENGTH('café') AS result;
```

- **4**: PostgreSQL, SQLite, DuckDB, Spark
- **5**: MySQL, ClickHouse

MySQL and ClickHouse count bytes, and é takes two. Use `CHAR_LENGTH` (MySQL) or `lengthUTF8` (ClickHouse).

<a id="query-37"></a>

## 37. HAVING with an alias

Does this run?

```sql
SELECT city, COUNT(*) AS n
FROM customers
GROUP BY city
HAVING n >= 2
ORDER BY city;
```

- **error**: PostgreSQL
- **2 rows**: MySQL, SQLite, DuckDB, Spark, ClickHouse

HAVING runs before SELECT, so PostgreSQL can't see the alias. The others allow it.

**Same rows on all 6:** Repeat the aggregate in HAVING.

```sql
SELECT city, COUNT(*) AS n
FROM customers
GROUP BY city
HAVING COUNT(*) >= 2
ORDER BY city;
```

<a id="query-38"></a>

## 38. Negative division

Is -5 / 2 equal to -2, -3 or -2.5?

```sql
SELECT -5 / 2 AS result;
```

- **-2**: PostgreSQL, SQLite
- **-2.5**: MySQL, DuckDB, Spark, ClickHouse

PostgreSQL and SQLite cut toward zero, so it's -2, not -3.

**Same rows on all 6:** Make one side a decimal here too.

```sql
SELECT -5 / 2.0 AS result;
```

## The same on all 6

Top 3 orders (1), GROUP BY + HAVING (3), WHERE vs HAVING (4), = NULL finds nothing (5), The NULL trap (6), COUNT(*) vs COUNT(col) (8), COALESCE (9), INNER JOIN (10), LEFT JOIN + WHERE trap (12), Fan-out (14), Running total (15), RANK vs DENSE_RANK (16), RANK in WHERE? (18), Top order per customer (19), Scalar subquery (20), CTE (21), SUM of no rows (30), Trailing space (36), Remainder of a negative number (39).

Query 18 is an error on all 6: a window function can't go in WHERE.

## Limits

- One version of each database, default settings. A setting such as `sql_mode` in MySQL or `join_use_nulls` in ClickHouse changes the answer.
- Small whole numbers, text and dates only. Money types and time zones aren't tested.
- We didn't test Snowflake, BigQuery, SQL Server, Oracle or Databricks. Spark here is open-source Apache Spark.

Found a mistake, or have a result from another database? Open an issue with the version and the output.

Made by [TeachTrails](https://teachtrails.com/), which also sells courses.
