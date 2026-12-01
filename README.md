# # Nasdaq Trader Data: Trading Halt Briefing Assistant

A market operations analyst preparing a shift handover needs to know which securities had a halt, why the feed flagged them, and which records still lack a scheduled trade resumption time. This independent portfolio project combines dated Nasdaq Trader RSS snapshots, DuckDB analytics, a Streamlit dashboard and a local tool-calling model.

![Synthetic snapshot showing three halt events across two Nasdaq-listed securities](docs/dashboard.png)

**Start here:** [Step-by-step Linux and GitHub walkthrough](docs/LINUX-WALKTHROUGH.md) · [Model evaluation](docs/evaluation.md)

## Run the dashboard

From the repository root on Linux, using Python 3.10–3.13:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python ingest.py demo
python -m streamlit run app.py
```

The example dashboard runs offline after package installation. Select November 16, 2026 in the synthetic dataset. The Nasdaq-listed view contains three halt events across two fictional securities. DEMOB has two separate volatility pauses. DEMOA has one event with no scheduled trade resumption time.

## Ask a question

With [Ollama](https://docs.ollama.com/linux) running locally, run `ollama pull qwen3:4b-instruct` once and use the dashboard chat. Ask “Which symbol is missing a scheduled trade resumption time?” Follow up with “What exact news caused that halt?” Expand **View evidence** to see tool names, filters and results.

| Tool | What it retrieves |
|---|---|
| `daily_summary` | SQL counts for events, distinct symbols, missing times and reason groups |
| `list_events` | Matching records and the total number of matches. Up to 20 rows reach the model per call. |
| `explain_code` | A cited, plain-language explanation from a six-code glossary. Unknown codes return an empty definition and the official reference. |

The model chooses tools and writes the handover. The selected source, date and listing market are fixed by the app. The tool interface accepts a small set of typed filters. The model cannot execute arbitrary SQL. A tool trace makes it possible to identify whether an error came from tool selection, retrieval or interpretation.

## Load historical data

```bash
python ingest.py fetch 2026-11-24 2026-11-23 2026-11-20 2026-11-19 2026-11-18
```

Each validated day is replaced in one database transaction. Exact duplicate events collapse, conflicting records cause an import error, and a failed refresh preserves the previous snapshot. The loader stores source URLs and import times. It waits at least 61 seconds between feed requests. Example dates eventually age out of the historical service.

The public fixture is synthetic. Downloaded records stay in a separate local database under `work/`. The RSS source includes multiple listing markets. The Nasdaq-only filter uses the Nasdaq listing marker Q (and the spelled-out label NASDAQ).

[RSS access and feed terms](https://www.nasdaqtrader.com/Trader.aspx?id=TradeHaltRSS) · [Field and reason-code definitions](https://www.nasdaqtrader.com/Trader.aspx?id=TradeHaltCodes) · [Historical search](https://www.nasdaqtrader.com/trader.aspx?id=tradinghaltsearch)

## Reproduce the checks

```bash
python -m unittest discover -s tests -v
python evaluate.py
```

The first command tests the data pipeline and tool interface offline. The second runs ten actual model questions on an isolated copy of the fixture and saves the answers, reference facts and tool traces. Review factual correctness separately from tool use. Dashboard counts are calculated directly in SQL.

In the included ten-question development run, factual passes changed from **5/10 to 6/10** after revising the tool interface. The revised agent retrieved both scheduled trade times for a repeated halt. It still missed a missing-time case by supplying an incorrect filter. The evaluation includes the full answers and a per-case review.

## Historical import check

On November 30, 2026 the downloader loaded 446 events across the five example dates. For November 24, the dashboard showed 57 events across all markets and 44 after applying the Nasdaq listing filter. These are counts from the imported snapshots. The local fixture and model evaluation use a separate, synthetic dataset.

## Interpretation

An empty trading resumption field means the snapshot lacks that scheduled time. A historical feed cannot establish a security's current status. A news-pending code identifies a category, while details of an announcement would require another source. Quote and trade resumption are distinct fields, and resumption may be scheduled for another date. The agent can produce an incorrect narrative even after a correct query. Inspect the evidence for consequential statements.

## Source files

| File | Responsibility |
|---|---|
| `ingest.py` | Fetch, validate and normalize dated RSS records |
| `store.py` | Manage snapshots and run the SQL shared by the dashboard and agent |
| `agent.py` | Call the local model, validate requests and return tool evidence |
| `app.py` | Explore a snapshot and ask follow-up questions |
| `evaluate.py` | Run the ten-question model evaluation |
| `tests/test_project.py` | Check handling of duplicates, nulls, scope, failed imports and agent calls |

This is an independent educational portfolio project using public Nasdaq Trader documentation.
