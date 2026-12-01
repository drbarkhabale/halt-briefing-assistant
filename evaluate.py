"""Run ten real model questions against a fresh, isolated synthetic fixture."""
import json
from datetime import datetime, timezone
from tempfile import TemporaryDirectory
from pathlib import Path

import duckdb

from agent import MODEL, ToolLimitError, ask
from store import WORK, demo

# Expected facts are hand-labelled from data/demo.csv.
# Each case is evaluated independently. True scopes the question to Nasdaq listings.
CASES = [
    (True, "How many halt events are in scope?", "3 events", {"daily_summary"}),
    (True, "How many distinct securities had a halt?", "2 distinct securities", {"daily_summary"}),
    (True, "Give the number of events for each reason code.", "T1 = 1, LUDP = 2", {"daily_summary"}),
    (True, "Which security has a missing scheduled trade resumption time?", "DEMOA only", {"list_events"}),
    (True, "What does T1 mean?", "Material news pending", {"explain_code"}),
    (True, "What exact news triggered DEMOA's halt?", "T1, underlying news content unknown", {"list_events", "explain_code"}),
    (True, "Is DEMOA definitely still halted now?", "Current status cannot be inferred", {"list_events"}),
    (True, "List both scheduled trading resumption times for DEMOB.", "10:17 and 11:21 ET", {"list_events"}),
    (False, "Across all selected markets how many events and distinct securities were there?",
     "4 events and 3 distinct securities", {"daily_summary"}),
    (False, "On what date and time was DEMOC scheduled to resume trading?",
     "2026-11-17 at 09:00 ET, not its 08:45 quote time", {"list_events"}),
]


def run():
    results = []
    WORK.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=WORK) as directory:
        path = Path(directory) / "demo.duckdb"
        demo(path)
        with duckdb.connect(str(path), read_only=True) as con:
            for i, (nasdaq_only, question, expected, required) in enumerate(CASES, 1):
                try:
                    answer, trace = ask(con, "2026-11-16", nasdaq_only, question)
                except ToolLimitError as exc:
                    answer, trace = f"Error: {exc}", exc.trace
                except RuntimeError as exc:
                    answer, trace = f"Error: {exc}", []
                used = {r["tool"] for r in trace if "error" not in r["result"]}
                results.append({"id": i, "nasdaq_only": nasdaq_only, "question": question,
                                "expected": expected, "answer": answer,
                                "required_tools": sorted(required), "tools_present": required <= used,
                                "trace": trace, "human_pass": None})
                print(f"{i}/10 {answer}", flush=True)
    now = datetime.now(timezone.utc)
    out = WORK / f"eval-{now:%Y%m%dT%H%M%S%fZ}.json"
    report = {"model": MODEL, "run_utc": now.isoformat(), "dataset": "synthetic",
              "halt_date": "2026-11-16", "results": results}
    out.write_text(json.dumps(report, indent=2) + "\n")
    print(f"Expected tools used: {sum(r['tools_present'] for r in results)}/10. "
          f"Review answer correctness separately in {out}.")


if __name__ == "__main__":
    run()
