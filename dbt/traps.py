"""8 dbt traps on DuckDB. Builds a tiny project for each one, runs dbt, and saves what happened to results.json.
Run: python dbt/traps.py   (needs pip install dbt-core dbt-duckdb duckdb)"""
import json, pathlib, shutil, subprocess, sys, tempfile, re
import duckdb
from concurrent.futures import ThreadPoolExecutor
DBT = str(pathlib.Path(sys.executable).with_name("dbt"))
class P:
    def __init__(s, name, files, raw):
        s.d = pathlib.Path(tempfile.mkdtemp()); s.name = name
        (s.d / "dbt_project.yml").write_text(f"name: t\nversion: '1.0'\nprofile: t\nmodel-paths: [models]\nsnapshot-paths: [snapshots]\nflags:\n  send_anonymous_usage_stats: false\n")
        (s.d / "profiles.yml").write_text(f"t:\n  target: dev\n  outputs:\n    dev: {{type: duckdb, path: '{s.d}/t.duckdb', threads: 1}}\n")
        for k, v in files.items(): (s.d / k).parent.mkdir(exist_ok=True); (s.d / k).write_text(v)
        s.sql(raw)
    def sql(s, q):
        c = duckdb.connect(str(s.d / "t.duckdb")); r = None
        for x in q.split(";"):
            if x.strip(): r = c.execute(x).fetchall()
        c.close(); return [list(map(str, x)) for x in r or []]
    def dbt(s, *a):
        r = subprocess.run([DBT, "--no-use-colors", *a, "--profiles-dir", "."], cwd=s.d, capture_output=True, text=True); o = [re.sub(r"^\d\d:\d\d:\d\d\s*", "", l) for l in r.stdout.splitlines()]
        return [l for l in o if re.search(r"^\d+ of \d+ (PASS|FAIL|WARN|ERROR|SKIP|OK)|^Done\.|Error|error", l)]
def src(t="orders"): return "sources:\n  - name: raw\n    schema: main\n    tables: [{name: " + t + "}]\n"
def null_tests():
    y = src() + "models:\n  - name: m\n    columns:\n      - name: id\n        data_tests: [unique]\n      - name: customer_id\n        data_tests: [{relationships: {arguments: {to: ref('c'), field: id}}}]\n      - name: status\n        data_tests: [{accepted_values: {arguments: {values: [paid, open]}}}]\n"
    p = P("null", {"models/s.yml": y, "models/m.sql": "select * from {{ source('raw','orders') }}", "models/c.sql": "select 1 as id"}, "create table orders as select * from (values (1,1,'paid'),(null,null,null),(null,null,null)) t(id,customer_id,status)")
    a = p.dbt("build"); (p.d / "models/s.yml").write_text(y.replace("[unique]", "[unique, not_null]")); return dict(trap=a, fixed=p.dbt("build"))
def inc(cfg, where, raw1, raw2, runs=2):
    p = P("inc", {"models/s.yml": src(), "models/m.sql": "{{ config(materialized='incremental'" + cfg + ") }}\nselect * from {{ source('raw','orders') }}\n{% if is_incremental() %}where " + where + "{% endif %}"}, raw1)
    p.dbt("run"); p.sql(raw2) if raw2 else None
    for _ in range(runs - 1): p.dbt("run")
    return p.sql("select * from m order by all")
B = "create table orders as select * from (values (1,100,date '2026-12-01'),(2,200,date '2026-12-02')) t(id,amount,day)"
def twice(): return dict(trap=inc("", "day >= (select max(day) from {{ this }})", B, None, 3), fixed=inc(", unique_key='id'", "day >= (select max(day) from {{ this }})", B, None, 3))
def null_key():
    N = "create table orders as select * from (values (1,100,date '2026-12-01'),(null,50,date '2026-12-02')) t(id,amount,day)"
    return dict(trap=inc(", unique_key='id'", "day >= (select max(day) from {{ this }})", N, None, 3))
def deleted_inc(): return dict(trap=inc(", unique_key='id'", "day >= (select max(day) from {{ this }}) - interval 3 day", B, "delete from orders where id = 1"))
def snap(extra, s2):
    p = P("snap", {"snapshots/s.yml": "snapshots:\n  - name: h\n    relation: source('raw','orders')\n    config:\n      unique_key: id\n      strategy: check\n      check_cols: [city]\n" + extra, "models/s.yml": src()}, "create table orders as select 1 as id, 'Pune' as city union all select 2, 'Delhi'")
    p.dbt("snapshot"); p.sql(s2); r = p.dbt("snapshot"); return p.sql("select id, city, dbt_valid_to is null as is_current from h order by id, dbt_valid_from, is_current") or r
def snapshot_delete(): q = "delete from orders where id = 2"; return dict(trap=snap("", q), fixed=snap("      hard_deletes: invalidate\n", q))
def snapshot_between(): return dict(trap=snap("", "update orders set city='Goa' where id=1; update orders set city='Mumbai' where id=1"))
def not_in():  # run vs build
    f = {"models/s.yml": src() + "models:\n  - name: stg\n    columns:\n      - name: id\n        data_tests: [unique]\n", "models/stg.sql": "select * from {{ source('raw','orders') }}", "models/revenue.sql": "select sum(amount) as revenue from {{ ref('stg') }}"}
    raw = "create table orders as select 1 as id, 100 as amount union all select 1, 100"
    p = P("a", f, raw); p.dbt("run"); t = p.dbt("test"); r = p.sql("select * from revenue"); q = P("b", f, raw); b = q.dbt("build"); return dict(run_then_test=t, revenue_after_run=r, build=b, table_after_build=q.sql("select count(*) from information_schema.tables where table_name='revenue'"))
def view_change():  # table reading an incremental when source type changes
    f = {"models/s.yml": src(), "models/m.sql": "{{ config(materialized='incremental', unique_key='id') }}\nselect * from {{ source('raw','orders') }}"}
    p = P("c", f, "create table orders as select 1 as id, 100 as amount"); p.dbt("run"); p.sql("alter table orders add column tip int; update orders set tip = 10, amount = 110"); d = p.dbt("run"); a = p.sql("describe m")
    f["models/m.sql"] = f["models/m.sql"].replace("'id')", "'id', on_schema_change='append_new_columns')"); p2 = P("d", f, "create table orders as select 1 as id, 100 as amount"); p2.dbt("run"); p2.sql("alter table orders add column tip int; update orders set tip = 10, amount = 110"); p2.dbt("run")
    return dict(trap=[x[0] for x in a], log=d, trap_rows=p.sql("select * from m"), fixed=p2.sql("select * from m"), fixed_cols=[x[0] for x in p2.sql("describe m")])
F = [null_tests, twice, null_key, deleted_inc, snapshot_delete, snapshot_between, not_in, view_change]
with ThreadPoolExecutor(3) as ex: T = dict(zip([f.__name__ for f in F], ex.map(lambda f: f(), F)))
v = subprocess.run([DBT, "--version"], capture_output=True, text=True).stdout; v = re.findall(r"installed: (\S+)|duckdb: (\S+)", v)
pathlib.Path(__file__).with_name("results.json").write_text(json.dumps(dict(dbt=v[0][0], dbt_duckdb=v[-1][1], duckdb=duckdb.__version__, traps=T), indent=1) + "\n"); print(v, duckdb.__version__)
for k, x in T.items(): print(k); [print("   ", a, b) for a, b in x.items()]
