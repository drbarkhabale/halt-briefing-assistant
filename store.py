"""One DuckDB file per dataset. Importing a day replaces its snapshot atomically."""
import csv
from collections import defaultdict
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "work"
FIELDS = ("day", "halt_time", "symbol", "market", "reason", "resume_date", "quote_time", "trade_time")


def db_path(source):
    if source not in ("demo", "nasdaq"):
        raise ValueError("Unknown dataset")
    return WORK / f"{source}.duckdb"


def write_day(path, day, rows, source):
    path.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(path)) as con:
        con.execute("BEGIN")
        con.execute("""CREATE TABLE IF NOT EXISTS snapshots (
            day DATE PRIMARY KEY, source VARCHAR, imported TIMESTAMPTZ)""")
        con.execute("""CREATE TABLE IF NOT EXISTS halts (
            day DATE, halt_time VARCHAR, symbol VARCHAR, market VARCHAR, reason VARCHAR,
            resume_date DATE, quote_time VARCHAR, trade_time VARCHAR,
            PRIMARY KEY(day, halt_time, symbol, market))""")
        con.execute("DELETE FROM halts WHERE day = ?", [day])
        if rows:
            con.executemany("INSERT INTO halts VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rows)
        con.execute("INSERT OR REPLACE INTO snapshots VALUES (?, ?, current_timestamp)", [day, source])
        con.execute("COMMIT")


def demo(path=None):
    days = defaultdict(list)
    with (ROOT / "data/demo.csv").open() as handle:
        for row in csv.DictReader(handle):
            days[row["day"]].append(tuple(row[k] or None for k in FIELDS))
    for day, rows in days.items():
        write_day(path or db_path("demo"), day, rows, "Synthetic examples")


def select(con, sql, params=()):
    result = con.execute(sql, params)
    fields = [col[0] for col in result.description]
    return [dict(zip(fields, row)) for row in result.fetchall()]


def events(con, day, nasdaq_only=True, symbol="", reason="", missing=False):
    return select(con, """SELECT CAST(day AS VARCHAR) AS day, halt_time, symbol, market, reason,
           CAST(resume_date AS VARCHAR) AS resume_date, quote_time, trade_time
        FROM halts WHERE day = ? AND (NOT ? OR market IN ('Q','NASDAQ'))
        AND (? = '' OR symbol = ?) AND (? = '' OR reason = ?)
        AND (NOT ? OR trade_time IS NULL) ORDER BY halt_time, symbol, market""",
        [day, nasdaq_only, symbol, symbol, reason, reason, missing])


def summary(con, day, nasdaq_only=True):
    groups = select(con, """SELECT reason, count(*) AS events,
        count(*) FILTER (WHERE trade_time IS NULL) AS missing
        FROM halts WHERE day = ? AND (NOT ? OR market IN ('Q','NASDAQ'))
        GROUP BY reason ORDER BY events DESC, reason""", [day, nasdaq_only])
    symbols = con.execute("""SELECT count(DISTINCT symbol) FROM halts
        WHERE day = ? AND (NOT ? OR market IN ('Q','NASDAQ'))""", [day, nasdaq_only]).fetchone()[0]
    return {"events": sum(g["events"] for g in groups), "symbols": symbols,
            "missing": sum(g["missing"] for g in groups), "by_reason": groups}
