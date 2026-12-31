# 8 dbt traps: green run, wrong data

`traps.py` builds a tiny project for each one, runs dbt, and saves what happened to [results.json](results.json). Our run: dbt Core 1.12.7 with DuckDB, 31 December 2026.

| Trap | What happened |
|---|---|
| `unique` on a column with NULLs | PASS, with two empty ids |
| Incremental model without `unique_key`, 3 runs | The newest row was there 3 times |
| `unique_key` that is NULL, 3 runs | The same: 3 times |
| A row deleted in the source | Still in the model |
| Snapshot and a deleted customer | Still marked as current |
| Two changes between two snapshots | The first one is missing |
| `dbt run`, then `dbt test` | The test failed after the wrong total was built |
| A new column in the source | Run OK, column missing |

```bash
pip install dbt-core dbt-duckdb duckdb
python traps.py
```

The code, the reason and the fix for each one: [dbt interview questions](https://teachtrails.com/interview-questions/dbt/#test-runs).
