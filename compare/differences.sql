-- 22. Top amount: Which order comes first when you sort from high to low?
SELECT order_id, amount
FROM orders
ORDER BY amount DESC
LIMIT 1;

-- 23. Lowest amount: Which order comes first when you sort from low to high?
SELECT order_id, amount
FROM orders
ORDER BY amount
LIMIT 1;

-- 24. Whole-number division: Is 5 / 2 equal to 2 or 2.5?
SELECT 5 / 2 AS result;

-- 25. Divide by zero: Error, NULL or infinity?
SELECT 10 / 0 AS result;

-- 26. CONCAT with a NULL: What does Sara's label say?
SELECT name, CONCAT(name, '-', city) AS label
FROM customers
WHERE customer_id = 3;

-- 27. The || operator: Does || join text?
SELECT name || '-' || city AS label
FROM customers
WHERE customer_id = 1;

-- 28. Upper and lower case: Does 'pune' find the 2 customers in Pune?
SELECT name
FROM customers
WHERE city = 'pune'
ORDER BY name;

-- 29. A column that isn't grouped: Does this run?
SELECT city, name, COUNT(*) AS customers
FROM customers
GROUP BY city
ORDER BY city;

-- 30. SUM of no rows: 0 or NULL?
SELECT SUM(amount) AS total
FROM orders
WHERE status = 'LOST';

-- 31. GREATEST with a NULL: 5 or NULL?
SELECT GREATEST(5, NULL) AS result;

-- 32. Text plus a number: Does '5' + 1 work?
SELECT '5' + 1 AS result;

-- 33. Text that isn't a number: And 'abc' + 1?
SELECT 'abc' + 1 AS result;

-- 34. Rounding a half: Is ROUND(2.5) 2 or 3?
SELECT ROUND(2.5) AS result;

-- 35. LENGTH of an accented word: How long is 'café'?
SELECT LENGTH('café') AS result;

-- 36. Trailing space: Is 'Pune' equal to 'Pune '?
SELECT COUNT(*) AS matches
FROM customers
WHERE city = 'Pune ';

-- 37. HAVING with an alias: Does this run?
SELECT city, COUNT(*) AS n
FROM customers
GROUP BY city
HAVING n >= 2
ORDER BY city;

-- 38. Negative division: Is -5 / 2 equal to -2, -3 or -2.5?
SELECT -5 / 2 AS result;

-- 39. Remainder of a negative number: 1 or -1?
SELECT -5 % 2 AS result;
