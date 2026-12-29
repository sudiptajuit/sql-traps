"""12 PySpark traps. Prints what Spark really returns and saves it to results.json.
Run: python spark/traps.py   (needs Java 17 and pip install pyspark==4.0.1)"""
import json, pathlib
from pyspark.sql import SparkSession, functions as F
from pyspark.sql.window import Window

spark = (SparkSession.builder.master("local[2]").appName("traps")
         .config("spark.ui.enabled", "false").config("spark.sql.shuffle.partitions", "4").getOrCreate())
spark.sparkContext.setLogLevel("OFF")

people = spark.createDataFrame([(1, "Asha", "Pune"), (2, "Ravi", "Delhi"), (3, "Sara", None), (4, "Imran", "Mumbai")],
                               "id int, name string, city string")
orders = spark.createDataFrame([(101, 1, 500), (102, 1, 700), (103, 2, None), (104, 9, 300)], "order_id int, id int, amount int")
sales = spark.createDataFrame([("2026-12-01", 100), ("2026-12-02", 50), ("2026-12-02", 70), ("2026-12-03", 30)], "day string, amount int")
tags = spark.createDataFrame([(1, ["sql", "spark"]), (2, []), (3, None)], "id int, tags array<string>")

def rows(df): return [list(r) for r in df.collect()]
def attempt(f):
    try: return f()
    except Exception as e:
        c = getattr(e, "getCondition", None) or getattr(e, "getErrorClass", None)
        return "error: " + str((c() if c else None) or type(e).__name__)
def ansi(on, f):
    spark.conf.set("spark.sql.ansi.enabled", on)
    try: return attempt(f)
    finally: spark.conf.unset("spark.sql.ansi.enabled")
def join_in_plan(df):
    p = df._jdf.queryExecution().sparkPlan().toString()
    return next((j for j in ("BroadcastHashJoin", "SortMergeJoin", "ShuffledHashJoin", "BroadcastNestedLoopJoin") if j in p), "?")

by_day = Window.orderBy("day")
whole = by_day.rowsBetween(Window.unboundedPreceding, Window.unboundedFollowing)
text = spark.createDataFrame([("12",), ("abc",)], "v string")
a = spark.createDataFrame([("Asha", "Pune")], "name string, city string")
b = spark.createDataFrame([("Delhi", "Ravi")], "city string, name string")

T = {}
T["not_equal_null"] = dict(trap=rows(people.filter(F.col("city") != "Pune").select("name")),
    fixed=rows(people.filter(~F.col("city").eqNullSafe("Pune")).select("name")))
T["not_isin_null"] = dict(trap=people.filter(~F.col("city").isin("Pune", None)).count(),
    fixed=people.filter(~F.col("city").isin("Pune")).count())
T["left_join_filter"] = dict(trap=people.join(orders, "id", "left").filter("amount > 600").select("name").distinct().count(),
    fixed=people.join(orders.filter("amount > 600"), "id", "left").select("name").distinct().count())
T["running_total_ties"] = dict(trap=rows(sales.withColumn("t", F.sum("amount").over(by_day)).orderBy("day", "t").select("day", "amount", "t")),
    fixed=rows(sales.withColumn("t", F.sum("amount").over(Window.orderBy("day", "amount").rowsBetween(Window.unboundedPreceding, 0))).orderBy("day", "t").select("day", "amount", "t")))
T["last_in_window"] = dict(trap=rows(sales.withColumn("x", F.last("amount").over(by_day)).filter("day <> '2026-12-02'").orderBy("day").select("day", "amount", "x")),
    fixed=rows(sales.withColumn("x", F.last("amount").over(whole)).filter("day <> '2026-12-02'").orderBy("day").select("day", "amount", "x")))
T["union_by_position"] = dict(trap=rows(a.union(b)), fixed=rows(a.unionByName(b)))
T["bad_cast"] = dict(default=attempt(lambda: rows(text.select(F.col("v").cast("int")))),
    ansi_off=ansi("false", lambda: rows(text.select(F.col("v").cast("int")))), fixed=rows(text.select(F.col("v").try_cast("int"))))
one = spark.createDataFrame([(10, 0)], "x int, y int")
T["divide_by_zero"] = dict(default=attempt(lambda: rows(one.select(F.col("x") / F.col("y")))),
    ansi_off=ansi("false", lambda: rows(one.select(F.col("x") / F.col("y")))), fixed=rows(one.select(F.try_divide("x", "y"))))
T["int_overflow"] = dict(default=attempt(lambda: rows(spark.createDataFrame([(2147483647,)], "n int").select(F.col("n") + F.lit(1)))),
    ansi_off=ansi("false", lambda: rows(spark.createDataFrame([(2147483647,)], "n int").select(F.col("n") + F.lit(1)))),
    fixed=rows(spark.createDataFrame([(2147483647,)], "n int").select(F.col("n").cast("bigint") + F.lit(1))))
T["explode_drops_rows"] = dict(trap=rows(tags.select("id", F.explode("tags"))), fixed=rows(tags.select("id", F.explode_outer("tags"))))
T["count_distinct_null"] = dict(countDistinct=people.agg(F.countDistinct("city")).first()[0], distinct_count=people.select("city").distinct().count())
T["count_column"] = dict(count_star=orders.count(), count_amount=orders.agg(F.count("amount")).first()[0],
    avg=orders.agg(F.avg("amount")).first()[0], avg_null_as_0=orders.agg(F.avg(F.coalesce("amount", F.lit(0)))).first()[0])
T["rounding"] = dict(F_round=rows(spark.createDataFrame([(2.5,)], "n double").select(F.round("n"), F.bround("n"))), python_round=round(2.5))
spark.conf.set("spark.sql.autoBroadcastJoinThreshold", "-1")
T["broadcast_wrong_side"] = dict(
    left_join_hint_on_left=join_in_plan(F.broadcast(people).join(orders, "id", "left")),
    left_join_hint_on_right=join_in_plan(people.join(F.broadcast(orders), "id", "left")),
    full_join_hint=join_in_plan(people.join(F.broadcast(orders), "id", "full")))
nk = spark.createDataFrame([(None,), (1,)], "k int")
T["null_keys_join"] = dict(trap=nk.join(nk.withColumnRenamed("k", "j"), F.col("k") == F.col("j")).count(),
    fixed=nk.join(nk.withColumnRenamed("k", "j"), F.col("k").eqNullSafe(F.col("j"))).count())
out = dict(spark=spark.version, ansi_default=spark.conf.get("spark.sql.ansi.enabled"), results=T)
pathlib.Path(__file__).with_name("results.json").write_text(json.dumps(out, indent=1) + "\n")
print(json.dumps(out)[:0]); [print(k, v) for k, v in T.items()]; print(out["spark"], out["ansi_default"])
