import duckdb
import pandas as pd
import streamlit as st

from agent import MODEL, ToolLimitError, ask
from store import db_path, events, select, summary

st.set_page_config(page_title="Trading Halt Briefing", layout="wide")
st.title("Trading Halt Briefing")
st.caption("Market operations  /  Historical shift handover")
left, middle, right = st.columns(3)
options = [s for s in ("demo", "nasdaq") if db_path(s).exists()]
if not options:
    st.info("Load the sample first: python ingest.py demo")
    st.stop()
source = left.selectbox("Dataset", options, format_func=lambda x: {"demo": "Synthetic demo", "nasdaq": "Nasdaq Trader RSS"}[x])
with duckdb.connect(str(db_path(source)), read_only=True) as con:
    snapshots = select(con, "SELECT CAST(day AS VARCHAR) AS day, source, imported FROM snapshots ORDER BY day")
    dates = [s["day"] for s in snapshots]
    day = middle.selectbox("Halt date", dates)
    market = right.selectbox("Listing market", ["Nasdaq-listed", "All markets"])
    restricted = market == "Nasdaq-listed"
    values = summary(con, day, restricted)
    records = events(con, day, restricted)

snapshot = next(s for s in snapshots if s["day"] == day)
if source == "demo":
    st.caption("Fictional securities and events · Times in US Eastern time")
else:
    st.caption(f"Historical snapshot · Imported {snapshot['imported']} · Times in US Eastern time")
    st.link_button("Open source feed", snapshot["source"])
a, b, c = st.columns(3)
a.metric("Halt events", values["events"])
b.metric("Distinct securities", values["symbols"])
c.metric("Missing trade resumption time", values["missing"])
chart, table = st.columns([1, 2])
with chart:
    st.subheader("Events by reason")
    if values["by_reason"]:
        st.bar_chart(pd.DataFrame(values["by_reason"]), x="reason", y="events", height=230, color="#007B70")
with table:
    st.subheader("Event records")
    if records:
        frame = pd.DataFrame(records).drop(columns="day").rename(columns={
            "halt_time": "Halt time", "symbol": "Symbol", "market": "Market", "reason": "Reason",
            "resume_date": "Resume date", "quote_time": "Quote time", "trade_time": "Trade time",
        }).fillna("—")
        st.dataframe(frame, hide_index=True, width="stretch")
    else:
        st.info("No matching events in this snapshot.")
st.subheader("Ask about this date")
st.caption(f"Local model · {MODEL} · Inspect the tool results beneath each answer.")
scope = (source, day, market)
if st.session_state.get("scope") != scope:
    st.session_state.scope, st.session_state.turns = scope, []
for turn in st.session_state.turns:
    st.chat_message("user").write(turn["question"])
    with st.chat_message("assistant"):
        st.caption("Model draft")
        st.write(turn["answer"])
        st.caption("The event table shows scheduled times. Current trading status and announcement contents require another source.")
    with st.expander("View evidence"):
        st.json(turn["trace"])
question = st.chat_input("Which events have no scheduled trade resumption time?")
if question:
    history = []
    for turn in st.session_state.turns[-3:]:
        history.extend([{"role": "user", "content": turn["question"]},
                        {"role": "assistant", "content": turn["answer"]}])
    try:
        with st.spinner("Checking the selected snapshot…"):
            with duckdb.connect(str(db_path(source)), read_only=True) as con:
                answer, trace = ask(con, day, restricted, question, history)
    except (RuntimeError, ValueError) as exc:
        st.error(str(exc))
        if isinstance(exc, ToolLimitError):
            with st.expander("Inspect attempted tool calls"):
                st.json(exc.trace)
    else:
        st.session_state.turns.append({"question": question, "answer": answer, "trace": trace})
        st.rerun()
