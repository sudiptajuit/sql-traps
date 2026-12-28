"""Run every query in queries.sql and compare/*.sql on one database and save the rows.

  python3 compare/run.py postgresql     Docker, postgres:18
  python3 compare/run.py mysql          Docker, mysql:8.4
  python3 compare/run.py clickhouse     Docker, clickhouse/clickhouse-server:26.12
  python3 compare/run.py sqlite         the sqlite3 command
  python3 compare/run.py duckdb         pip install duckdb
  python3 compare/run.py spark          pip install pyspark

Default settings everywhere. Then: python3 compare/report.py
"""
import json, re, subprocess, sys, time
import xml.etree.ElementTree as ET
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = (ROOT / "schema.sql").read_text()


def queries():
    out = []
    for f in ("queries.sql", "compare/differences.sql", "compare/portable.sql"):
        text = (ROOT / f).read_text()
        for m in re.finditer(r"^-- (\d+p?)\. (.*?)\n(.*?;)\s*$(?=\n*(?:-- \d+p?\.|\Z))", text, re.M | re.S):
            out.append((m[1], m[2], m[3].strip().rstrip(";")))
    return out


def cell(v):
    """One spelling per value, so 2, 2.0 and 2.0000 count as the same answer."""
    if v is None:
        return "NULL"
    s = str(v)
    if re.fullmatch(r"-?\d+(\.\d+)?([eE][+-]?\d+)?", s):
        s = format(round(Decimal(s), 4), "f")
        s = s.rstrip("0").rstrip(".") if "." in s else s
    return s


def ok(rows):
    return {"rows": [[cell(c) for c in r] for r in rows]}


def bad(message):
    return {"error": " ".join(str(message).split())[:300]}


def sh(args, text=None):
    return subprocess.run(args, input=text, capture_output=True, text=True)


def container(name, args, cli, probe):
    sh(["docker", "run", "-d", "--rm", "--name", name, *args])
    for _ in range(60):
        if sh(cli + probe).returncode == 0:
            return
        time.sleep(1)
    sys.exit(f"{name} did not start")


def postgresql():
    name = "sqltraps-pg"
    cli = ["docker", "exec", "-i", name, "psql", "-h", "127.0.0.1", "-U", "postgres", "-Xq", "-At", "-v", "ON_ERROR_STOP=1"]
    container(name, ["-e", "POSTGRES_HOST_AUTH_METHOD=trust", "postgres:18"], cli, ["-c", "select 1"])
    sh(cli, SCHEMA)

    def run(q):
        p = sh(cli + ["-c", q])
        if p.returncode:
            return bad(p.stderr)
        j = sh(cli + ["-c", f"SELECT coalesce(json_agg(row_to_json(t)), '[]') FROM ({q}) t"])
        return bad(j.stderr) if j.returncode else ok([r.values() for r in json.loads(j.stdout)])

    return sh(cli + ["-c", "show server_version"]).stdout.split()[0], run, name


def mysql():
    name = "sqltraps-mysql"
    cli = ["docker", "exec", "-i", name, "mysql", "-h127.0.0.1", "--default-character-set=utf8mb4", "t"]
    container(name, ["-e", "MYSQL_ALLOW_EMPTY_PASSWORD=1", "-e", "MYSQL_DATABASE=t", "mysql:8.4"], cli, ["-e", "select 1"])
    sh(cli, SCHEMA)
    nil = "{http://www.w3.org/2001/XMLSchema-instance}nil"

    def run(q):
        p = sh(cli + ["--xml"], q + ";")
        if p.returncode:
            return bad(p.stderr)
        return ok([[None if f.get(nil) else (f.text or "") for f in r] for r in ET.fromstring(p.stdout)]) if p.stdout.strip() else ok([])

    return sh(cli + ["-Ne", "select version()"]).stdout.strip(), run, name


def clickhouse():
    name = "sqltraps-ch"
    cli = ["docker", "exec", "-i", name, "clickhouse-client"]
    container(name, ["clickhouse/clickhouse-server:26.12"], cli, ["-q", "select 1"])
    # ClickHouse columns can't hold NULL unless you say so.
    sh(cli, SCHEMA.replace("city TEXT,", "city TEXT NULL,").replace("amount INT,", "amount INT NULL,"))
    opts = ["--output_format_json_quote_denormals=1", "--output_format_json_quote_64bit_integers=0"]

    def run(q):
        p = sh(cli + opts + ["-q", q + " FORMAT JSONCompactEachRow"])
        return bad(p.stderr) if p.returncode else ok([json.loads(x) for x in p.stdout.splitlines()])

    return sh(cli + ["-q", "select version()"]).stdout.strip(), run, name


def sqlite():
    def run(q):
        p = sh(["sqlite3", "-json", ":memory:"], SCHEMA + "\n" + q + ";")
        return bad(p.stderr) if p.returncode or p.stderr.strip() else ok([r.values() for r in json.loads(p.stdout or "[]")])

    return sh(["sqlite3", "--version"]).stdout.split()[0], run, None


def duckdb():
    import duckdb as d
    con = d.connect()
    for s in SCHEMA.split(";"):
        if s.strip():
            con.execute(s)

    def run(q):
        try:
            return ok(con.execute(q).fetchall())
        except Exception as e:
            return bad(e)

    return d.__version__, run, None


def spark():
    import pyspark
    from pyspark.sql import SparkSession
    s = SparkSession.builder.master("local[2]").config("spark.ui.enabled", "false").config("spark.sql.shuffle.partitions", "2").getOrCreate()
    s.sparkContext.setLogLevel("OFF")
    cols = {
        "customers": "INT(a) customer_id, b name, c city, DATE(d) joined FROM VALUES {} v(a, b, c, d)",
        "orders": "INT(a) order_id, INT(b) customer_id, INT(c) amount, d status, DATE(e) order_date FROM VALUES {} v(a, b, c, d, e)",
    }
    for t, c in cols.items():
        values = re.search(rf"INSERT INTO {t} VALUES\s*(.*?);", SCHEMA, re.S)[1]
        s.sql(f"CREATE OR REPLACE TEMP VIEW {t} AS SELECT " + c.format(values))

    def run(q):
        try:
            return ok(s.sql(q).collect())
        except Exception as e:
            return bad(str(e).split("\n")[0])

    return pyspark.__version__, run, None


if __name__ == "__main__":
    db = sys.argv[1] if len(sys.argv) == 2 else ""
    engines = {f.__name__: f for f in (postgresql, mysql, sqlite, duckdb, spark, clickhouse)}
    if db not in engines:
        sys.exit(__doc__)
    version, run, name = engines[db]()
    try:
        results = {i: run(q) for i, _, q in queries()}
    finally:
        if name:
            sh(["docker", "stop", name])
    out = {"version": version, "results": results}
    (ROOT / f"compare/results/{db}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(db, version, len(results), "queries,", sum("error" in r for r in results.values()), "errors")
