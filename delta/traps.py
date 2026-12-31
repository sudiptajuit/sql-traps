"""8 Delta Lake traps and one maintenance table. Prints what really happens and saves it to results.json.
Run: python delta/traps.py   (needs Java 17, pip install pyspark==4.0.1 delta-spark==4.0.0)"""
import json, os, pathlib, shutil, tempfile, sys
os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
from pyspark.sql import SparkSession, functions as F
from pyspark.sql.window import Window
W = pathlib.Path(tempfile.mkdtemp())
b = (SparkSession.builder.master("local[2]").appName("delta").config("spark.ui.enabled", "false").config("spark.sql.shuffle.partitions", "4").config("spark.databricks.delta.snapshotPartitions", "2")
     .config("spark.sql.warehouse.dir", str(W / "wh")).config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
     .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog"))
b = b.config("spark.jars", sys.argv[1]) if len(sys.argv) > 1 else b.config("spark.jars.packages", "io.delta:delta-spark_2.13:4.0.0")
spark = b.getOrCreate(); spark.sparkContext.setLogLevel("OFF"); sql = spark.sql
def rows(q): return [list(r) for r in (sql(q) if isinstance(q, str) else q).collect()]
def attempt(f):
    try: f(); return "no error"
    except Exception as e:
        c = getattr(e, "getCondition", None); c = c() if c else None
        j, chain = getattr(e, "java_exception", None), []
        while j is not None: chain.append(str(j.getClass().getSimpleName()) + ": " + str(j.getMessage()).strip().split("\n")[0].split("file:")[0][:140]); j = j.getCause()
        return "error: " + (c or (chain[-1] if chain else str(e).split("\n")[0][:160]))
def disk(t):
    fs = [f for f in (W / "wh" / t).rglob("*.parquet") if "_delta_log" not in str(f)]; return len(fs), sum(f.stat().st_size for f in fs)
def files(t): return sql(f"describe detail {t}").select("numFiles", "sizeInBytes").first()
def last(t): 
    r = sql(f"describe history {t} limit 1").first(); return r["operation"], {k: v for k, v in r["operationMetrics"].items() if "ime" not in k}
T = {}
# 1 NULL key in MERGE
sql("create table cust(id int, city string) using delta")
merge = "merge into cust t using s on t.id = s.id when matched then update set * when not matched then insert *"
spark.createDataFrame([(1, "Pune"), (None, "Delhi")], "id int, city string").createOrReplaceTempView("s")
for _ in range(3): sql(merge)
a = rows("select id, city, count(*) n from cust group by all order by id nulls first")
sql("delete from cust")
for _ in range(3): sql(merge.replace("t.id = s.id", "t.id <=> s.id"))
T["merge_null_key"] = dict(trap=a, fixed=rows("select id, city, count(*) n from cust group by all order by id nulls first"))
# 2 an old event overwrites a new one
def late(cond):
    sql("create or replace table c2(id int, city string, ts int) using delta"); sql("insert into c2 values (1,'Mumbai',20)")
    spark.createDataFrame([(1, "Pune", 10)], "id int, city string, ts int").createOrReplaceTempView("s2")
    sql(f"merge into c2 t using s2 s on t.id=s.id when matched {cond} then update set * when not matched then insert *"); return rows("select * from c2")
T["late_event"] = dict(trap=late(""), fixed=late("and s.ts > t.ts"))
# 3 overwrite with a filter: replaceWhere
def day(over):
    sql("create or replace table d3(day string, amount int) using delta"); sql("insert into d3 values ('12-01',10),('12-02',20),('12-03',30)")
    w = spark.createDataFrame([("12-02", 25)], "day string, amount int").write.format("delta").mode("overwrite")
    (w.option("replaceWhere", "day = '12-02'") if over else w).saveAsTable("d3"); return rows("select * from d3 order by day")
T["overwrite_one_day"] = dict(trap=day(False), fixed=day(True))
# 4 VACUUM and time travel
sql("create table v4(id int) using delta"); sql("insert into v4 values (1),(2),(3)"); sql("delete from v4 where id < 10")
back = rows("select count(*) from v4 version as of 1")
warn = attempt(lambda: sql("vacuum v4 retain 0 hours"))
spark.conf.set("spark.databricks.delta.retentionDurationCheck.enabled", "false"); sql("vacuum v4 retain 0 hours")
spark.conf.set("spark.databricks.delta.retentionDurationCheck.enabled", "true")
T["vacuum_time_travel"] = dict(before=back, refused=warn, after=attempt(lambda: rows("select * from v4 version as of 1")), history=rows(sql("describe history v4").select("version", "operation")), restore=attempt(lambda: sql("restore table v4 to version as of 1")))
# 5 constraint on existing bad rows / new bad rows
sql("create table k5(id int, amount int) using delta"); sql("insert into k5 values (1, 100), (2, null)")
add = attempt(lambda: sql("alter table k5 add constraint pos check (amount > 0)"))
sql("delete from k5 where amount is null"); add2 = attempt(lambda: sql("alter table k5 add constraint pos check (amount > 0)"))
T["check_constraint"] = dict(add_with_null=add, add_clean=add2, insert_null=attempt(lambda: sql("insert into k5 values (3, null)")), insert_negative=attempt(lambda: sql("insert into k5 values (4, -5)")), rows=rows("select * from k5 order by id"))
# 6 column order in insert into select
sql("create table o6(name string, city string) using delta"); sql("insert into o6 select 'Pune' as city, 'Asha' as name"); a = rows("select * from o6")
sql("delete from o6"); sql("insert into o6 by name select 'Pune' as city, 'Asha' as name"); T["insert_by_position"] = dict(trap=a, fixed=rows("select * from o6"))
# 7 dropped and wrong types on append
sql("create table t7(id int, amount int) using delta")
df = spark.createDataFrame([(1, "12"), ], "id int, amount string")
T["append_string"] = dict(numeric=attempt(lambda: df.write.format("delta").mode("append").saveAsTable("t7")), text=attempt(lambda: spark.createDataFrame([(2, "abc")], "id int, amount string").write.format("delta").mode("append").saveAsTable("t7")),
    extra=attempt(lambda: spark.createDataFrame([(3, 5, "x")], "id int, amount int, note string").write.format("delta").mode("append").saveAsTable("t7")),
    missing=attempt(lambda: spark.createDataFrame([(4,)], "id int").write.format("delta").mode("append").saveAsTable("t7")), rows=rows("select * from t7 order by id"))
# 8 one row deleted, with and without deletion vectors
R = {}
for dv in ("false", "true"):
    t = "dv_" + dv; sql(f"create table {t}(id bigint, txt string) using delta tblproperties('delta.enableDeletionVectors'='{dv}')")
    spark.range(1_000_000).select("id", F.sha2(F.col("id").cast("string"), 256).alias("txt")).coalesce(1).write.format("delta").mode("append").saveAsTable(t)
    n, s = disk(t); sql(f"delete from {t} where id = 500"); n2, s2 = disk(t); R[dv] = dict(mb_before=round(s / 1e6, 1), new_files=n2 - n, new_mb=round((s2 - s) / 1e6, 1), op=last(t))
    if dv == "true": R["bin_bytes"] = [f.stat().st_size for f in (W / "wh" / t).rglob("deletion_vector*.bin")]
T["deletion_vectors"] = R
# maintenance table: 30 small appends, then OPTIMIZE, then VACUUM
M = {}; sql("create table m(id bigint, customer int, txt string) using delta")
for i in range(30): spark.range(i * 4000, (i + 1) * 4000).select("id", (F.hash("id") % 1000).cast("int").alias("customer"), F.sha2(F.col("id").cast("string"), 256).alias("txt")).coalesce(1).write.format("delta").mode("append").saveAsTable("m")
def state(): f = files("m"); return dict(table_files=f[0], table_mb=round(f[1] / 1e6, 1), disk_files=disk("m")[0], disk_mb=round(disk("m")[1] / 1e6, 1))
M["30 appends"] = state(); sql("optimize m"); M["OPTIMIZE"] = state()
sql("vacuum m"); M["VACUUM (7 days)"] = state()
spark.conf.set("spark.databricks.delta.retentionDurationCheck.enabled", "false"); sql("vacuum m retain 0 hours"); M["VACUUM 0 hours"] = state()
T["maintenance"] = M
out = dict(spark=spark.version, delta="4.0.0", traps=T); p = pathlib.Path(__file__).with_name("results.json"); p.write_text(json.dumps(out, indent=1, default=str) + "\n")
for k, v in T.items(): print(k, json.dumps(v, default=str))
spark.stop(); shutil.rmtree(W)
