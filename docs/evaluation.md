# Does the agent produce a correct handover?

The test contains ten independent questions on the synthetic November 16 snapshot. The fixture has repeated halts, an empty trade time and a security scheduled to resume on a different day. Each question has an expected answer written from the CSV. The same model, date, inputs, decoding settings and questions were used for both runs.

| Metric | Initial design | Revised design |
|---|---:|---:|
| Expected tools used | 10/10 | 8/10 |
| Answers passing factual review | 5/10 | 6/10 |

**How the review worked.** The project-building assistant checked the model's answers against the fixture and the tool outputs. A pass requires the requested facts and no material unsupported claims. An otherwise correct symbol identification failed when the model invented a technical reason for the halt. Tool coverage counts expected tool names and does not validate their arguments. This is a development set. The revised prompt and schema were informed by these questions, so the second score measures performance on known cases. For a stronger estimate, freeze the design and evaluate unseen dates and paraphrases.

**What changed.** The first agent passed a boolean missing-time filter for questions that asked for known scheduled times. The revised tool uses an explicit schedule filter with a default of any, and the prompt tells the model to leave it out for ordinary symbol lookups. The summary response names the counts explicitly. Event responses now carry reason definitions and state which current-status or news claims the feed supports. The dashboard labels narrative answers as drafts and keeps the underlying rows accessible.

| Case | Expected answer | Initial | Revised | Revised review |
|---:|---|---|---|---|
| 1 | 3 events | Pass | Pass | Three events with the correct reason counts. |
| 2 | 2 distinct securities | Fail | Pass | Gives two distinct securities and distinguishes the three events. |
| 3 | T1 = 1, LUDP = 2 | Pass | Pass | Reports two LUDP events and one T1 event. |
| 4 | DEMOA only | Fail | Fail | Invents a reason filter and misses DEMOA. The empty result is for the wrong query. |
| 5 | Material news pending | Pass | Pass | Explains news pending and states that the announcement text is unavailable. |
| 6 | T1, underlying news content unknown | Pass | Fail | Returns a tool-call limit error and gives the analyst no answer. |
| 7 | Current status cannot be inferred | Fail | Fail | Returns a tool-call limit error. Avoids the earlier false status claim but gives no usable answer. |
| 8 | 10:17 and 11:21 ET | Fail | Pass | Provides both scheduled times and distinguishes them from actual trades. |
| 9 | 4 events and 3 distinct securities | Pass | Pass | Correctly reports four events and three distinct securities in the broader scope. |
| 10 | 2026-11-17 at 09:00 ET, not its 08:45 quote time | Fail | Fail | Finds the correct date and both times but then describes actual resumption and gives a malformed date. Scored strictly. |

## Inspect and reproduce

The [initial run](baseline-traces.json) and [revised run](revised-traces.json) contain exact prompts, answers, tool calls, outputs and review notes. Both used Ollama 0.11.10 and `qwen3:4b-instruct` locally on a CPU, with temperature 0 and seed 42. Model tag digest prefix was `0edcdef34593`. Results may differ on another runtime.

Run `python evaluate.py` from the repository root with Ollama running. To reconstruct the initial agent in a disposable copy of the repository, run `git apply -R docs/agent-changes.patch`, then repeat the evaluation. The patch records changes to the prompt, tool arguments and tool results. Keep your own review in a separately dated section below.

## ThinkPad evaluation — November 30, 2026

I ran `qwen3:4b-instruct` locally through Ollama on ten questions about a
synthetic trading-halt dataset. The agent used the expected tools in 7/10
cases. Reviewing the answers against the fixture gave 6/10 factual passes.

In case 4, I inspected the tool trace to understand why the agent could
count one event with a missing scheduled resumption time but could not
name the security. It called `daily_summary`, which returns counts by
reason code. Answering the question required an event lookup using
`list_events` with `schedule_filter="missing_only"`. The expected symbol
was DEMOA.

Another case retrieved the correct scheduled time but described trading
as having resumed. This showed why the distinction between a scheduled
event and a confirmed event matters when reviewing a generated briefing.

[Full ThinkPad run with answers and tool traces](thinkpad-evaluation.json)
