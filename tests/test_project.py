import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

from agent import ask, execute
from ingest import parse
from store import demo, events, summary, write_day

DAY = "2026-11-16"
ITEM = """<item><n:HaltDate>11/16/2026</n:HaltDate><n:HaltTime>09:31:01    .123</n:HaltTime>
<n:IssueSymbol>DEMOZ</n:IssueSymbol><n:Mkt>Q</n:Mkt><n:ReasonCode>T1</n:ReasonCode></item>"""


def rss(body, count):
    return f'<rss xmlns:n="http://www.nasdaqtrader.com/"><channel><n:numItems>{count}</n:numItems>{body}</channel></rss>'


class FeedTests(unittest.TestCase):
    def test_normalizes_milliseconds_and_blanks(self):
        row, = parse(rss(ITEM, 1), DAY)
        self.assertEqual(row, (DAY, "09:31:01.123", "DEMOZ", "Q", "T1", None, None, None))

    def test_exact_duplicate_and_conflict(self):
        self.assertEqual(len(parse(rss(ITEM * 2, 2), DAY)), 1)
        with self.assertRaises(ValueError):
            parse(rss(ITEM + ITEM.replace("T1", "T2"), 2), DAY)

    def test_zero_vs_invalid_response(self):
        self.assertEqual(parse(rss("", 0), DAY), [])
        for value in ["<html/>", rss("", 2), rss(ITEM.replace("11/16", "11/15"), 1)]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse(value, DAY)


class DataTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "test.duckdb"
        demo(self.path)

    def test_idempotence_and_counts(self):
        demo(self.path)
        with duckdb.connect(str(self.path)) as con:
            v = summary(con, DAY)
            self.assertEqual((v["events"], v["symbols"], v["missing"]), (3, 2, 1))
            self.assertEqual(summary(con, DAY, False)["events"], 4)

    def test_empty_scope_and_resumption_date(self):
        with duckdb.connect(str(self.path)) as con:
            self.assertEqual(events(con, "2026-11-18"), [])
            row, = events(con, DAY, False, symbol="DEMOC")
            self.assertEqual((row["resume_date"], row["quote_time"], row["trade_time"]),
                             ("2026-11-17", "08:45:00", "09:00:00"))

    def test_failed_reimport_preserves_day(self):
        duplicate = (DAY, "09:30:00", "X", "Q", "T1", None, None, None)
        with self.assertRaises(duckdb.ConstraintException):
            write_day(self.path, DAY, [duplicate, duplicate], "bad import")
        with duckdb.connect(str(self.path)) as con:
            self.assertEqual(len(events(con, DAY)), 3)

    def test_validates_tool_arguments_and_missing_code(self):
        with duckdb.connect(str(self.path)) as con:
            with self.assertRaises(ValueError):
                execute(con, DAY, True, "list_events", {"schedule_filter": "false"})
            self.assertIsNone(execute(con, DAY, True, "explain_code", {"code": "XX"})["definition"])

    def test_agent_returns_trace(self):
        replies = iter([{"role": "assistant", "tool_calls": [{"function":
                       {"name": "list_events", "arguments": {"schedule_filter": "missing_only"}}}]},
                       {"role": "assistant", "content": "DEMOA has no trading resumption time."}])
        with duckdb.connect(str(self.path)) as con:
            answer, trace = ask(con, DAY, True, "Missing?", model_call=lambda messages: next(replies))
            self.assertIn("DEMOA", answer)
            self.assertEqual(trace[0]["result"]["total_matching"], 1)

    def test_agent_requires_a_tool_result(self):
        with duckdb.connect(str(self.path)) as con, self.assertRaises(RuntimeError):
            ask(con, DAY, True, "Count?", model_call=lambda messages: {"content": "I guess 7."})
