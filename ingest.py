"""Load the synthetic fixture or dated Nasdaq Trader RSS snapshots."""
import argparse
import fcntl
import time
from datetime import date, datetime
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

from store import WORK, db_path, demo, write_day


def parse(payload, day):
    root = ET.fromstring(payload)
    channel = root.find("channel")
    if root.tag != "rss" or channel is None:
        raise ValueError("Expected an RSS channel")
    items = channel.findall("item")
    expected = channel.findtext("{*}numItems")
    if expected is None or int(expected) != len(items):
        raise ValueError("RSS item count missing or inconsistent. Previous snapshot retained.")
    rows = {}
    for item in items:
        def field(name):
            return (item.findtext("{*}" + name) or "").strip()

        def iso(name):
            value = field(name)
            return datetime.strptime(value, "%m/%d/%Y").date().isoformat() if value else None

        def clock(name):
            value = "".join(field(name).split())
            if value:
                datetime.strptime(value, "%H:%M:%S.%f" if "." in value else "%H:%M:%S")
            return value or None

        row = (iso("HaltDate"), clock("HaltTime"), field("IssueSymbol"), field("Mkt"),
               field("ReasonCode") or "UNSPECIFIED", iso("ResumptionDate"),
               clock("ResumptionQuoteTime"), clock("ResumptionTradeTime"))
        if row[0] != day or not all(row[:4]):
            raise ValueError("Unexpected date or incomplete event identity")
        key = row[:4]
        if key in rows and rows[key] != row:
            raise ValueError("Conflicting records share an event identity")
        rows[key] = row
    return list(rows.values())


def fetch(day):
    stamp = date.fromisoformat(day).strftime("%m%d%Y")
    url = f"https://www.nasdaqtrader.com/rss.aspx?feed=tradehalts&haltdate={stamp}"
    WORK.mkdir(exist_ok=True)
    # Share the one-request-per-minute limit across runs on this computer.
    with (WORK / "feed.lock").open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        lock.seek(0)
        last = float(lock.read() or 0)
        time.sleep(max(0, min(61, last + 61 - time.time())))
        lock.seek(0)
        lock.truncate()
        lock.write(str(time.time()))
        lock.flush()
        with urlopen(Request(url, headers={"User-Agent": "HaltBriefingPortfolio/1.0"}), timeout=40) as response:
            rows = parse(response.read(), day)
        write_day(db_path("nasdaq"), day, rows, url)
    print(f"{day}: saved {len(rows)} events (all listing markets)", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    sub.add_parser("demo")
    sub.add_parser("fetch").add_argument("dates", nargs="+", metavar="YYYY-MM-DD")
    args = parser.parse_args()
    if args.mode == "demo":
        demo()
        print("Loaded 8 synthetic events over 5 dates.")
    else:
        for day in dict.fromkeys(args.dates):
            fetch(day)
