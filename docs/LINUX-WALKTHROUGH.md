# Build and publish your first trading halt briefing

You will load five synthetic trading days, inspect the SQL, run an agent on your computer, import real Nasdaq snapshots, evaluate the answers and publish the reproducible pieces to GitHub. Start with the sample so that every number has a known answer. Commands below assume Bash and Ubuntu/Debian. Other Linux distributions can use their own package manager for the same tools.

## 1. Create your workspace

Save the ZIP to Downloads. Open Terminal with Ctrl+Alt+T. Check the system and install the missing tools. Use Python 3.10–3.13. The project was tested with 3.12.

```bash
cat /etc/os-release
python3 --version
sudo apt update
sudo apt install python3-venv python3-pip git unzip curl gh
mkdir -p ~/projects
cd ~/projects
unzip ~/Downloads/halt-briefing-assistant.zip
cd halt-briefing-assistant
ls
```

If you already extracted the ZIP, change into the directory containing `app.py` and `requirements.txt`. Run subsequent commands there. You should see `ingest.py`, `store.py`, `agent.py`, `app.py`, `evaluate.py`, `tests/`, `data/` and `docs/`.

## 2. Run the Python pipeline

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python ingest.py demo
python -m unittest discover -s tests -v
```

Look for “Loaded 8 synthetic events over 5 dates” and “OK”. The virtual environment keeps this project's packages together. The loader creates `work/demo.duckdb`. Read `data/demo.csv` and find the two DEMOB events. Compare their halt times. The tests cover duplicate imports, conflicting rows, missing times, market filters and the agent's tool interface.

Try one query yourself. It counts events and distinct securities directly from the database.

```bash
python - <<'PY'
import duckdb
with duckdb.connect("work/demo.duckdb", read_only=True) as db:
    rows = db.execute("""
        SELECT reason, count(*) AS events, count(DISTINCT symbol) AS securities
        FROM halts WHERE day = '2026-11-16' AND market = 'Q'
        GROUP BY reason ORDER BY reason
    """).fetchall()
    print(rows)
PY
```

Expected output is `[('LUDP', 2, 1), ('T1', 1, 1)]`. The data operations decision here is the unit of analysis. A halt event is identified by date, time, market and symbol. Counting symbols answers a different business question.

## 3. Open the dashboard

```bash
python -m streamlit run app.py
```

Open [the dashboard](http://localhost:8501). Select **Synthetic demo**, **2026-11-16** and **Nasdaq-listed**. You should see 3 events, 2 securities and 1 missing scheduled trade resumption time. Switch to **All markets**. The counts become 4, 3 and 1. Inspect DEMOC's resumption date and compare its quote and trade times.

Leave this terminal open to keep the app running. To run other commands, open another terminal and run:

```bash
cd ~/projects/halt-briefing-assistant
source .venv/bin/activate
```

## 4. Start a real local LLM

Ollama runs the model on your machine. The default model, Qwen3 4B, is about 2.5 GB to download and requires additional RAM while running. If Ollama already works, skip the install. The commands below download the official installer, let you inspect it, and run it.

```bash
curl -fsSL https://ollama.com/install.sh -o /tmp/ollama-install.sh
less /tmp/ollama-install.sh
sh /tmp/ollama-install.sh
ollama --version
ollama list
```

Press **q** to leave `less`. If `ollama list` reports that it cannot connect, run `ollama serve` in a separate terminal and leave it open. Then download the model and verify it appears in the list.

```bash
ollama pull qwen3:4b-instruct
ollama list
```

Back in the dashboard, select the original synthetic date and Nasdaq scope. Ask these questions in order.

1. “How many halt events and distinct securities are in this snapshot?”
2. “Which security has a missing scheduled trade resumption time?”
3. “What exact news caused that halt?”

Expand **View evidence** after each answer. Check that the model actually called a tool, that the scope was correct and that every factual claim is supported. DEMOA has code T1. Its announcement details are unavailable in this dataset. Follow-ups reuse the last three turns. Changing the filters resets the conversation.

Open `agent.py` alongside the app. `TOOLS` tells the model which functions it can request. `execute` runs those functions using fixed queries. `ask` sends the tool results back to the model to write the answer. This loop is the agent. SQL does the arithmetic, and the glossary supplies checked definitions for six codes. Other codes are explicitly unresolved.

Official references: [Ollama for Linux](https://docs.ollama.com/linux) · [Model sizes](https://ollama.com/library/qwen3) · [Tool calling](https://docs.ollama.com/capabilities/tool-calling)

## 5. Load real Nasdaq data

Read the [feed instructions](https://www.nasdaqtrader.com/Trader.aspx?id=TradeHaltRSS) and [feed terms](https://www.nasdaqtrader.com/content/administrationsupport/agreementstrading/THRSSFeedTermsCond.pdf). Pick dates in [the historical search](https://www.nasdaqtrader.com/trader.aspx?id=tradinghaltsearch). Historical availability changes over time. These five dates worked during project verification.

```bash
python ingest.py fetch 2026-11-24 2026-11-23 2026-11-20 2026-11-19 2026-11-18
```

Allow about five minutes. The loader spaces feed requests at least 61 seconds apart, validates dates and item counts, and saves each successful day separately. Rerun a date to refresh its snapshot. An interrupted batch retains completed dates. A valid zero-event RSS snapshot can be selected in the dashboard.

Refresh the dashboard and select **Nasdaq Trader RSS**. Pick one date, open the source feed, and compare one symbol, its reason and its scheduled trade time with the dashboard. For another check, switch the listing market filter. A feed sourced from Nasdaq includes other listing markets. Keep the downloaded database in the ignored `work/` directory. Use synthetic rows for the public screenshot, sample questions and evaluation.

## 6. Evaluate the LLM and make the project yours

```bash
python evaluate.py
```

The script makes a fresh synthetic database and sends ten independent questions to your installed model. At the end, it prints a timestamped JSON path under `work/`. Open it in a text editor. For each answer, compare every claim with `expected`, the input CSV and the tool results. Mark `human_pass` true only if the requested facts are complete and every material claim is supported. Record the failed case even if the numerical answer is right. `tools_present` only measures whether the expected tools were used.

Read the included [evaluation](evaluation.md). Add your own result underneath with the model, date, number of questions, exact score and one direct example. Add a new test question of your own. For example, select November 18 in the demo and compare Nasdaq-only with all markets. Record the actual answer and the expected count for each scope. This change gives you a design choice and an experiment to discuss in an interview.

For a second experiment, compare the two reference runs. Look at the exact arguments the model sent to the event lookup. Try a paraphrase of one failure, record the expected result before running it, and report whether the change generalizes. Ten questions from one synthetic day are a starting point. A fresh date and unseen wording make a stronger test.

## 7. Publish to your GitHub account

Use these commands from the project directory. Replace the email example with the commit email or private noreply address shown in your GitHub settings. Repository-local identity settings affect this project only.

```bash
git init -b main
git config user.name "Barkha Bale"
git config user.email "YOUR_GITHUB_COMMIT_EMAIL"
git add .
git status --short
git diff --cached --stat
git commit -m "Build a trading halt briefing assistant with grounded LLM tools"
gh auth login
gh auth status
```

In the login prompts choose **GitHub.com**, **HTTPS**, then browser login. Use your own GitHub account. The staged list should contain source, tests, docs and synthetic data. `.venv/` and `work/` are ignored. Open the screenshot, README and evaluation before you publish.

The next command creates a **public** repository and uploads the current commit. Run it when you are ready for a recruiter to see the project.

```bash
gh repo create halt-briefing-assistant --public --source=. --remote=origin --push --description "Market operations dashboard and evaluated local LLM agent for historical trading halt briefings"
gh repo view --json url --jq .url
gh repo view --web
```

Open the returned URL in a private browser window. Check the README image, the evaluation link and the synthetic sample. Open the Actions tab and confirm the data and agent interface checks pass on GitHub. Pin the repository to your GitHub profile and use its direct URL on your CV.

If the name is taken in your account, use an unused name such as `trading-halt-briefing-lab` in the create command. If you already created an empty repository in the browser, use `git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git` and `git push -u origin main`. If origin already exists, inspect it with `git remote -v` before pushing. For future edits:

```bash
git add docs/evaluation.md
git commit -m "Document my local evaluation and a market-scope edge case"
git push
```

[GitHub's guide to publishing local code](https://docs.github.com/en/migrations/importing-source-code/using-the-command-line-to-import-source-code/adding-locally-hosted-code-to-github)

## Troubleshooting

| Symptom | Action |
|---|---|
| Python cannot import DuckDB or Streamlit | Return to the project directory, activate `.venv`, then repeat the dependency installation. |
| Missing GitHub CLI package | Follow the [official Linux installation guide](https://github.com/cli/cli/blob/trunk/docs/install_linux.md) for your distro, or initialize an empty repository through GitHub's website. |
| Ollama says the address is already in use | The service may already be running. Run `ollama list` in a new terminal. |
| Model missing, slow, or the response times out | Check `ollama list` and close memory-heavy apps. On limited hardware try `ollama pull qwen3:1.7b`; run `export HALT_MODEL=qwen3:1.7b` before restarting Streamlit and before evaluating. Record which model you tested. |
| Feed fetch fails or DuckDB reports a lock | Keep completed snapshots. Stop Streamlit with Ctrl+C, rerun the failed date, then restart the app. If historical data has expired, choose a recent date from the history page. |
| The model gives a wrong answer | Inspect the tool name, arguments, returned rows and final answer separately. Record where the error entered and retest a specific change. |

## Prepare a 90-second interview demo

Start with the shift-handover question. Show the repeated DEMOB halt to explain the counting rule. Ask about DEMOA's missing time and inspect the evidence. Close with one measured result and one limitation you observed. Describe this as an independent, AI-assisted portfolio project. Explain which changes you made, tested and would improve.

After reproducing and modifying the project, a CV bullet you can adapt is “Built a Python and DuckDB pipeline for historical Nasdaq Trader halt records and a Streamlit briefing tool with a local LLM. Evaluated tool selection and factual correctness against hand-checked cases, including repeat halts and missing resumption times.” Add your own measured result and the repository URL.
