# 15 PySpark traps: predict the output

Read the code, guess what comes back, then open the answer. Every result is what Spark 4.0.1 returned on one computer (local mode, 29 December 2026), saved in [spark/results.json](spark/results.json). Settings are the defaults, with two exceptions: 4 shuffle partitions, and automatic broadcast switched off for trap 15 so the hint decides.

**New in Spark 4:** ANSI mode is on by default. A bad cast, a division by zero and an integer overflow now stop the job. With ANSI mode off, the first two return NULL and the third returns a wrong number.

## The data

| people | id | name | city |
|---|---|---|---|
| | 1 | Asha | Pune |
| | 2 | Ravi | Delhi |
| | 3 | Sara | NULL |
| | 4 | Imran | Mumbai |

`orders` has 4 rows (id 1: 500 and 700, id 2: NULL, id 9: 300). `sales` has 100 on 1 December, 50 and 70 on 2 December, and 30 on 3 December. The rest is in [spark/traps.py](spark/traps.py).

## 1. Does != keep the NULL row?

```python
people.filter(F.col("city") != "Pune")
```

<details><summary>Answer</summary>

**Ravi, Imran. Sara (NULL city) is gone.**

NULL != 'Pune' is unknown, and filter keeps only true.

**Fix:** `~F.col("city").eqNullSafe("Pune")`. Result: Ravi, Sara, Imran.

</details>

## 2. NOT isin with None in the list

```python
~F.col("city").isin("Pune", None)
```

<details><summary>Answer</summary>

**0 rows.**

Nothing can be proved to be outside a list that holds an unknown value.

**Fix:** take None out of the list. Result: 2 rows.

</details>

## 3. Filter after a left join

```python
people.join(orders, "id", "left").filter("amount > 600")
```

<details><summary>Answer</summary>

**1 person, not 4.**

People without a matching order have a NULL amount, so the filter drops them. The left join now acts like an inner join.

**Fix:** filter orders before the join. Result: 4 people.

</details>

## 4. Running total with two rows on one day

```python
F.sum("amount").over(Window.orderBy("day"))
```

<details><summary>Answer</summary>

**Both 2 December rows show 220.**

The default frame is RANGE, so rows with the same sort value are added together.

**Fix:** add rowsBetween(Window.unboundedPreceding, 0) and a tie-breaker to orderBy. Result: 150, then 220.

</details>

## 5. last() over an ordered window

```python
F.last("amount").over(Window.orderBy("day"))
```

<details><summary>Answer</summary>

**100 on the first day: its own value, not the last one.**

The default frame stops at the current row.

**Fix:** use rowsBetween(Window.unboundedPreceding, Window.unboundedFollowing). Result: 30.

</details>

## 6. union with columns in another order

```python
a.union(b)
```

<details><summary>Answer</summary>

**name = Delhi, city = Ravi.**

union matches columns by position. The names are ignored and there is no error.

**Fix:** `a.unionByName(b)`. Result: name = Ravi, city = Delhi.

</details>

## 7. Casting 'abc' to int

```python
F.col("v").cast("int")
```

<details><summary>Answer</summary>

**Error CAST_INVALID_INPUT.**

Spark 4 turns ANSI mode on. With it off, the result is NULL.

**Fix:** `F.col("v").try_cast("int")`. Result: NULL.

</details>

## 8. Dividing by zero

```python
F.col("x") / F.col("y")
```

<details><summary>Answer</summary>

**Error DIVIDE_BY_ZERO.**

Also ANSI mode. With it off, the result is NULL.

**Fix:** `F.try_divide("x", "y")`. Result: NULL.

</details>

## 9. Adding 1 to the largest int

```python
F.col("n") + F.lit(1)
```

<details><summary>Answer</summary>

**Error ARITHMETIC_OVERFLOW.**

Also ANSI mode. With it off, the result wraps round to -2,147,483,648 with no warning.

**Fix:** cast to bigint before adding. Result: 2,147,483,648.

</details>

## 10. explode on empty and NULL arrays

```python
F.explode("tags")
```

<details><summary>Answer</summary>

**1 of 3 ids left.**

explode makes one row per element, so an empty or NULL array makes none.

**Fix:** `F.explode_outer("tags")`. Result: All 3 ids, NULL where there was nothing.

</details>

## 11. countDistinct or distinct().count()

```python
F.countDistinct("city")
```

<details><summary>Answer</summary>

**3, but distinct().count() gives 4.**

countDistinct skips NULL. distinct keeps it as one value.

**Fix:** decide whether NULL counts, then use one of them everywhere.

</details>

## 12. Average of a column with a NULL

```python
F.avg("amount")
```

<details><summary>Answer</summary>

**500, over 3 of the 4 orders.**

avg and count(column) skip NULL.

**Fix:** `F.avg(F.coalesce("amount", F.lit(0)))`, if NULL means 0. Result: 375.

</details>

## 13. Rounding 2.5

```python
F.round("n")
```

<details><summary>Answer</summary>

**3. Python's round(2.5) gives 2.**

Spark rounds halves up. Python rounds halves to the nearest even number.

**Fix:** `F.bround("n")` to match Python. Result: 2.

</details>

## 14. Joining on keys that are NULL

```python
left.k == right.k
```

<details><summary>Answer</summary>

**1 match, not 2.**

NULL == NULL is unknown, so those rows never match.

**Fix:** `left.k.eqNullSafe(right.k)`, if NULLs should match. Result: 2 matches.

</details>

## 15. Broadcast hint on the left table of a left join

```python
F.broadcast(people).join(orders, "id", "left")
```

<details><summary>Answer</summary>

**Hint not used: SortMergeJoin.**

A left join can only broadcast the right table, because every left row must be kept.

**Fix:** broadcast the right table. Result: BroadcastHashJoin.

</details>

## Run it yourself

```bash
pip install pyspark==4.0.1     # needs Java 17
python spark/traps.py          # runs the traps and saves the results
python spark/report.py         # checks them and writes this page
```

We tested open-source Spark on one computer. Databricks, Fabric, EMR and Glue can set other defaults, so check yours: `spark.conf.get("spark.sql.ansi.enabled")`.

More: [PySpark interview questions for 5 years' experience](https://teachtrails.com/guides/pyspark-interview-questions-5-years-experience/), the free [SQL to PySpark converter](https://teachtrails.com/tools/sql-to-pyspark/), and [the same SQL on 6 databases](DATABASES.md).
