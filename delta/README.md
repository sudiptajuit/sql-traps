# 8 Delta Lake traps

`traps.py` runs each one on small tables and saves what really happened to [results.json](results.json). Our run: Spark 4.0.1 and open-source Delta Lake 4.0.0 on one computer, 31 December 2026. Databricks adds features of its own, so error names can differ there.

| Trap | What happened |
|---|---|
| MERGE with a NULL key, 3 runs | 3 rows for the NULL key |
| An old change arrives late | It replaced the newer value |
| `overwrite` with one day of data | The other days were gone |
| Restore after `VACUUM ... RETAIN 0 HOURS` | Failed: the old files are gone |
| `CHECK (amount > 0)` and a NULL | The insert stopped with an error |
| `INSERT` with columns in another order | Values in the wrong columns, no error |
| Append with a column missing | It worked, with NULL |
| Delete 1 of 1,000,000 rows | A new 70 MB file without deletion vectors, 43 bytes with them |

```bash
pip install pyspark==4.0.1 delta-spark==4.0.0   # Java 17
python traps.py
```

The code, the reason and the fix for each one: [Databricks interview questions](https://teachtrails.com/interview-questions/databricks/#test-runs).
