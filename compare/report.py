"""Check the saved results and write DATABASES.md from them: python3 compare/report.py"""
import json, re
from run import ROOT, queries

DBS = {"postgresql": "PostgreSQL", "mysql": "MySQL", "sqlite": "SQLite", "duckdb": "DuckDB", "spark": "Spark", "clickhouse": "ClickHouse"}
TESTED = "28 December 2026"
saved = {n: json.loads((ROOT / f"compare/results/{n}.json").read_text()) for n in DBS}

# The one-line reason for each query that differs.
WHY = {
    "2": "WHERE runs before SELECT, so standard SQL can't see the alias. SQLite, DuckDB and ClickHouse allow it anyway.",
    "7": "`x NOT IN ('Pune', NULL)` is unknown, never true, so no row passes. ClickHouse ignores the NULL in the list by default.",
    "11": "Meera has no orders, so her `order_id` should be NULL. ClickHouse fills it with the column's default, 0, unless you set `join_use_nulls = 1`.",
    "13": "`WHERE o.order_id IS NULL` finds unmatched rows only if they are NULL. In ClickHouse they are 0, so the query finds nobody and gives no error.",
    "17": "`change` is a reserved word in MySQL. The window function itself is fine there.",
    "22": "PostgreSQL treats NULL as the largest value, so it comes first from high to low.",
    "23": "MySQL, SQLite and Spark treat NULL as the smallest value, so it comes first from low to high.",
    "24": "PostgreSQL and SQLite keep whole numbers whole. The others return a decimal.",
    "25": "Two stop with an error, two return NULL and two return infinity. NULL and infinity can go unnoticed.",
    "26": "`CONCAT` skips the NULL in PostgreSQL, SQLite and DuckDB. In the others one NULL makes the whole text NULL.",
    "27": "In MySQL `||` means OR by default, so it returns 0 instead of joining the text.",
    "28": "MySQL's default collation ignores case. The others compare text exactly.",
    "29": "Which name should Pune show? SQLite picks one and doesn't warn you. The others refuse.",
    "31": "SQLite has no `GREATEST`. MySQL returns NULL if any value is NULL. The others skip the NULL.",
    "32": "DuckDB and ClickHouse won't add text to a number without a cast.",
    "33": "MySQL and SQLite read 'abc' as 0. The others stop with an error.",
    "34": "ClickHouse rounds a floating-point half to the nearest even number, so 2.5 becomes 2.",
    "35": "MySQL and ClickHouse count bytes, and é takes two. Use `CHAR_LENGTH` (MySQL) or `lengthUTF8` (ClickHouse).",
    "37": "HAVING runs before SELECT, so PostgreSQL can't see the alias. The others allow it.",
    "38": "PostgreSQL and SQLite cut toward zero, so it's -2, not -3.",
}


def key(i, q, n):
    r = saved[n]["results"][i]
    if "error" in r:
        return "error"
    rows = r["rows"] if re.search(r"ORDER BY[^()]*$", q) else sorted(r["rows"])
    return json.dumps(rows, ensure_ascii=False)


def short(i, n):
    r = saved[n]["results"][i]
    if "error" in r:
        return "error"
    rows = r["rows"]
    if i == "11":
        return "order_id " + next(x[1] for x in rows if x[0] == "Meera")
    if i in ("22", "23"):
        return f"{rows[0][0]} ({rows[0][1]})"
    if i == "26":
        return rows[0][1]
    if i == "13":
        return rows[0][0] if rows else "nobody"
    if len(rows) == 1 and len(rows[0]) == 1:
        return {"inf": "infinity"}.get(rows[0][0], rows[0][0])
    return f"{len(rows)} row" + ("" if len(rows) == 1 else "s")


items = queries()
base = [x for x in items if not x[0].endswith("p")]
fixes = {i[:-1]: (t, q) for i, t, q in items if i.endswith("p")}
differ = [x for x in base if len({key(x[0], x[2], n) for n in DBS}) > 1]
assert {x[0] for x in differ} == set(WHY), "WHY doesn't match the queries that differ"
for i, (_, q) in fixes.items():
    ks = {key(i + "p", q, n) for n in DBS}
    assert len(ks) == 1 and "error" not in ks, f"{i}p isn't the same everywhere"


# Clearer here than the titles in queries.sql, which follow the README's order.
TITLE = {
    "11": ("LEFT JOIN, no match", "Meera has no orders. What is her `order_id`?"),
    "17": ("A column named change", "Does this run?"),
}


def split(i, t):
    name, _, ask = t.partition(": ")
    return TITLE.get(i) or (name, re.sub(r"\s*\(meant to fail\)", "", ask))


versions = ", ".join(f"{DBS[n]} {saved[n]['version']}" for n in DBS)
L = [
    "# Same SQL, different answer: 6 databases compared", "",
    f"We ran {len(base)} short queries on 6 databases with the same data. **{len(differ)} of them don't behave the same everywhere.** "
    "Some stop with an error. The risky ones run and return different rows.", "",
    f"Tested on {TESTED} with default settings: {versions}.", "",
    "Every result below comes from the saved output in [compare/results](compare/results). "
    "[compare/run.py](compare/run.py) runs it all again, and this page is written from those files.", "",
    "## All the differences", "",
    "| # | Query | " + " | ".join(DBS.values()) + " |", "|---|---|" + "---|" * len(DBS),
]
for i, t, q in differ:
    L.append(f"| [{i}](#query-{i}) | {split(i, t)[0].replace("|", chr(92) + "|")} | " + " | ".join(short(i, n) for n in DBS) + " |")
L += ["", "\"Error\" means the database refused to run the query. For 22 and 23 the table shows the order that comes first, with its amount.", ""]
for i, t, q in differ:
    name, ask = split(i, t)
    L += [f"<a id=\"query-{i}\"></a>", "", f"## {i}. {name}", "", ask, "", "```sql", q + ";", "```", ""]
    groups = {}
    for n in DBS:
        groups.setdefault(short(i, n), []).append(DBS[n])
    L += [f"- **{k}**: {', '.join(v)}" for k, v in groups.items()] + ["", WHY[i], ""]
    if i in fixes:
        L += [f"**Same rows on all 6:** {fixes[i][0]}", "", "```sql", fixes[i][1] + ";", "```", ""]
same = [x for x in base if x not in differ]
L += ["## The same on all 6", "", ", ".join(f"{split(i, t)[0]} ({i})" for i, t, _ in same) + ".", "",
      "Query 18 is an error on all 6: a window function can't go in WHERE.", "",
      "## Limits", "",
      "- One version of each database, default settings. A setting such as `sql_mode` in MySQL or `join_use_nulls` in ClickHouse changes the answer.",
      "- Small whole numbers, text and dates only. Money types and time zones aren't tested.",
      "- We didn't test Snowflake, BigQuery, SQL Server, Oracle or Databricks. Spark here is open-source Apache Spark.", "",
      "Found a mistake, or have a result from another database? Open an issue with the version and the output.", "",
      "Made by [TeachTrails](https://teachtrails.com/), which also sells courses."]
(ROOT / "DATABASES.md").write_text("\n".join(L) + "\n")
print(len(base), "queries,", len(differ), "differ,", len(fixes), "portable versions match on all 6")
