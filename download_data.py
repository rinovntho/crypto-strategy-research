"""Download hourly candles and funding rates from Binance's public API (no key needed)."""
import argparse
import csv
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

SYMBOLS = ("BTCUSDT", "ETHUSDT", "SOLUSDT")
CANDLES = "https://api.binance.com/api/v3/klines"
FUNDING = "https://fapi.binance.com/fapi/v1/fundingRate"
COLUMNS = ["open_time_utc", "open", "high", "low", "close", "volume", "taker_buy_base"]


def ms(date):
    return int(datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() * 1000)


def utc(value):
    return datetime.fromtimestamp(value / 1000, timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def pages(url, params, start, end, time_of):
    while start < end:
        for attempt in range(5):
            r = requests.get(url, params={**params, "startTime": start, "endTime": end, "limit": 1000}, timeout=30)
            if r.status_code not in (418, 429):
                break
            time.sleep(10 * (attempt + 1))
        r.raise_for_status()
        rows = r.json()
        if not rows:
            return
        yield from rows
        start = time_of(rows[-1]) + 1
        time.sleep(0.3)


def save(path, header, rows):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--start", default="2021-01-01")
    ap.add_argument("--end", default=datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    ap.add_argument("--out", default="data")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(exist_ok=True)
    start, end = ms(a.start), ms(a.end) - 1
    for s in SYMBOLS:
        k = pages(CANDLES, {"symbol": s, "interval": "1h"}, start, end, lambda r: r[0])
        save(out / f"{s}_1h.csv", COLUMNS, ([utc(r[0]), *r[1:6], r[9]] for r in k))
        f = pages(FUNDING, {"symbol": s}, start, end, lambda r: r["fundingTime"])
        save(out / f"{s}_funding.csv", ["funding_time_utc", "funding_rate"],
             ([utc(r["fundingTime"]), r["fundingRate"]] for r in f))


if __name__ == "__main__":
    main()
