"""Checks spark/results.json and writes PYSPARK.md. Run spark/traps.py first."""
import json, pathlib
here = pathlib.Path(__file__).parent
data = json.loads((here / "results.json").read_text()); R = data["results"]
names = lambda rows: ", ".join(r[0] for r in rows)
cond = lambda s: s.removeprefix("error: ")
is_code = lambda f: f.split(",")[0].split(" ")[0].count("(") > 0 and not f.startswith("Cast")
def show(f):
    """Code gets backticks, plain words don't."""
    code, sep, rest = f.partition(", if ") if ", if " in f else f.partition(" to match")
    return f"`{code}`{sep}{rest}" if is_code(f) else f[0].lower() + f[1:]

# (question, code, what Spark returned, why, fix, what the fix returned)
TRAPS = [
 ("Does != keep the NULL row?", 'people.filter(F.col("city") != "Pune")', f'{names(R["not_equal_null"]["trap"])}. Sara (NULL city) is gone',
  "NULL != 'Pune' is unknown, and filter keeps only true.", '~F.col("city").eqNullSafe("Pune")', names(R["not_equal_null"]["fixed"])),
 ("NOT isin with None in the list", '~F.col("city").isin("Pune", None)', f'{R["not_isin_null"]["trap"]} rows',
  "Nothing can be proved to be outside a list that holds an unknown value.", "Take None out of the list", f'{R["not_isin_null"]["fixed"]} rows'),
 ("Filter after a left join", 'people.join(orders, "id", "left").filter("amount > 600")', f'{R["left_join_filter"]["trap"]} person, not 4',
  "People without a matching order have a NULL amount, so the filter drops them. The left join now acts like an inner join.", "Filter orders before the join", f'{R["left_join_filter"]["fixed"]} people'),
 ("Running total with two rows on one day", 'F.sum("amount").over(Window.orderBy("day"))', "Both 2 December rows show " + str(R["running_total_ties"]["trap"][1][2]),
  "The default frame is RANGE, so rows with the same sort value are added together.", "Add rowsBetween(Window.unboundedPreceding, 0) and a tie-breaker to orderBy", "150, then 220"),
 ("last() over an ordered window", 'F.last("amount").over(Window.orderBy("day"))', f'{R["last_in_window"]["trap"][0][2]} on the first day: its own value, not the last one',
  "The default frame stops at the current row.", "Use rowsBetween(Window.unboundedPreceding, Window.unboundedFollowing)", str(R["last_in_window"]["fixed"][0][2])),
 ("union with columns in another order", "a.union(b)", "name = Delhi, city = Ravi",
  "union matches columns by position. The names are ignored and there is no error.", "a.unionByName(b)", "name = Ravi, city = Delhi"),
 ("Casting 'abc' to int", 'F.col("v").cast("int")', f'Error {cond(R["bad_cast"]["default"])}',
  "Spark 4 turns ANSI mode on. With it off, the result is NULL.", 'F.col("v").try_cast("int")', "NULL"),
 ("Dividing by zero", 'F.col("x") / F.col("y")', f'Error {cond(R["divide_by_zero"]["default"])}',
  "Also ANSI mode. With it off, the result is NULL.", 'F.try_divide("x", "y")', "NULL"),
 ("Adding 1 to the largest int", 'F.col("n") + F.lit(1)', f'Error {cond(R["int_overflow"]["default"])}',
  f'Also ANSI mode. With it off, the result wraps round to {R["int_overflow"]["ansi_off"][0][0]:,} with no warning.', "Cast to bigint before adding", f'{R["int_overflow"]["fixed"][0][0]:,}'),
 ("explode on empty and NULL arrays", 'F.explode("tags")', f'{len({r[0] for r in R["explode_drops_rows"]["trap"]})} of 3 ids left',
  "explode makes one row per element, so an empty or NULL array makes none.", 'F.explode_outer("tags")', "All 3 ids, NULL where there was nothing"),
 ("countDistinct or distinct().count()", 'F.countDistinct("city")', f'{R["count_distinct_null"]["countDistinct"]}, but distinct().count() gives {R["count_distinct_null"]["distinct_count"]}',
  "countDistinct skips NULL. distinct keeps it as one value.", "Decide whether NULL counts, then use one of them everywhere", None),
 ("Average of a column with a NULL", 'F.avg("amount")', f'{R["count_column"]["avg"]:g}, over 3 of the 4 orders',
  "avg and count(column) skip NULL.", 'F.avg(F.coalesce("amount", F.lit(0))), if NULL means 0', f'{R["count_column"]["avg_null_as_0"]:g}'),
 ("Rounding 2.5", 'F.round("n")', f'{R["rounding"]["F_round"][0][0]:g}. Python\'s round(2.5) gives {R["rounding"]["python_round"]}',
  "Spark rounds halves up. Python rounds halves to the nearest even number.", 'F.bround("n") to match Python', f'{R["rounding"]["F_round"][0][1]:g}'),
 ("Joining on keys that are NULL", 'left.k == right.k', f'{R["null_keys_join"]["trap"]} match, not 2',
  "NULL == NULL is unknown, so those rows never match.", "left.k.eqNullSafe(right.k), if NULLs should match", f'{R["null_keys_join"]["fixed"]} matches'),
 ("Broadcast hint on the left table of a left join", 'F.broadcast(people).join(orders, "id", "left")', f'Hint not used: {R["broadcast_wrong_side"]["left_join_hint_on_left"]}',
  "A left join can only broadcast the right table, because every left row must be kept.", "Broadcast the right table", R["broadcast_wrong_side"]["left_join_hint_on_right"]),
]

def check():
    assert data["ansi_default"] == "true" and len(R) == 15 == len(TRAPS)
    assert names(R["not_equal_null"]["trap"]) == "Ravi, Imran" and R["union_by_position"]["trap"][1] == ["Delhi", "Ravi"]
    assert [r[2] for r in R["running_total_ties"]["trap"]] == [100, 220, 220, 250] and [r[2] for r in R["running_total_ties"]["fixed"]] == [100, 150, 220, 250]
    assert R["last_in_window"]["trap"][0][2] == 100 and R["bad_cast"]["ansi_off"] == [[12], [None]] == R["bad_cast"]["fixed"]
    assert R["divide_by_zero"]["ansi_off"] == [[None]] == R["divide_by_zero"]["fixed"] and len({r[0] for r in R["explode_drops_rows"]["fixed"]}) == 3
    assert R["broadcast_wrong_side"]["left_join_hint_on_right"] == "BroadcastHashJoin"

if __name__ == "__main__":
    check()
    md = [f"""# 15 PySpark traps: predict the output

Read the code, guess what comes back, then open the answer. Every result is what Spark {data["spark"]} returned on one computer (local mode, 29 December 2026), saved in [spark/results.json](spark/results.json). Settings are the defaults, with two exceptions: 4 shuffle partitions, and automatic broadcast switched off for trap 15 so the hint decides.

**New in Spark 4:** ANSI mode is on by default. A bad cast, a division by zero and an integer overflow now stop the job. With ANSI mode off, the first two return NULL and the third returns a wrong number.

## The data

| people | id | name | city |
|---|---|---|---|
| | 1 | Asha | Pune |
| | 2 | Ravi | Delhi |
| | 3 | Sara | NULL |
| | 4 | Imran | Mumbai |

`orders` has 4 rows (id 1: 500 and 700, id 2: NULL, id 9: 300). `sales` has 100 on 1 December, 50 and 70 on 2 December, and 30 on 3 December. The rest is in [spark/traps.py](spark/traps.py).
"""]
    for i, (q, code, got, why, fix, fixed) in enumerate(TRAPS, 1):
        md.append(f"## {i}. {q}\n\n```python\n{code}\n```\n\n<details><summary>Answer</summary>\n\n**{got}.**\n\n{why}\n\n**Fix:** {show(fix)}"
                  + (f". Result: {fixed}." if fixed else ".") + "\n\n</details>\n")
    md.append("""## Run it yourself

```bash
pip install pyspark==4.0.1     # needs Java 17
python spark/traps.py          # runs the traps and saves the results
python spark/report.py         # checks them and writes this page
```

We tested open-source Spark on one computer. Databricks, Fabric, EMR and Glue can set other defaults, so check yours: `spark.conf.get("spark.sql.ansi.enabled")`.

More: [PySpark interview questions for 5 years' experience](https://teachtrails.com/guides/pyspark-interview-questions-5-years-experience/), the free [SQL to PySpark converter](https://teachtrails.com/tools/sql-to-pyspark/), and [the same SQL on 6 databases](DATABASES.md).
""")
    (here.parent / "PYSPARK.md").write_text("\n".join(md))
    print(len(TRAPS), "traps written")
