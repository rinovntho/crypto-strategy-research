"""Run every hypothesis with the same rules and write results.csv."""
import argparse
from pathlib import Path

import pandas as pd

import signals as s
from backtest import Costs, holm, run, split, summarise
from pairs import run_pairs

SYMBOLS = ("BTCUSDT", "ETHUSDT", "SOLUSDT")
DAY = pd.Timedelta(days=1)


def load_candles(folder, symbol):
    df = pd.read_csv(Path(folder) / f"{symbol}_1h.csv")
    df["ts"] = pd.to_datetime(df["open_time_utc"], utc=True)
    keep = ["ts", "open", "high", "low", "close", "volume", "taker_buy_base"]
    return df[keep].drop_duplicates("ts").sort_values("ts").reset_index(drop=True)


def load_funding(folder, symbol):
    df = pd.read_csv(Path(folder) / f"{symbol}_funding.csv")
    df["ts"] = pd.to_datetime(df["funding_time_utc"], utc=True, format="ISO8601")
    return df[["ts", "funding_rate"]]


def to_daily(b):
    d = b.set_index("ts").resample("1D").agg({"open": "first", "high": "max", "low": "min", "close": "last"})
    return d.dropna().reset_index()


def experiments(folder, costs):
    """Yield (idea, variant, asset, trades)."""
    candles = {x: load_candles(folder, x) for x in SYMBOLS}
    for x, b in candles.items():
        d = to_daily(b)
        hourly = [("Red evening candle", "1h", s.red_evening_candle(b), 1)]
        funding = s.crowded_funding(b, load_funding(folder, x))
        hourly += [("Fade crowded funding", f"hold {h}h", funding, h) for h in (8, 24, 48)]
        hourly += [("Breakout", f"{n}h high, hold {h}h", s.breakout(b, n), h) for n in (24, 48) for h in (4, 8)]
        hourly += [("Breakdown short", "24h low, hold 8h", s.breakdown(b, 24), 8)]
        hourly += [("Strong momentum", f"{n}h, hold {h}h", s.strong_momentum(b, n), h) for n in (12, 24) for h in (4, 8)]
        hourly += [("Buy panic selling", f"hold {h}h", s.panic_selling(b), h) for h in (2, 4, 8)]
        hourly += [("Fade aggressive buying", "hold 4h", s.aggressive_buying(b), 4)]
        if x != "BTCUSDT":
            lead = s.follow_leader(b, candles["BTCUSDT"])
            hourly += [("Follow Bitcoin", f"hold {h}h", lead, h) for h in (1, 2, 4)]
        for idea, variant, side, hold in hourly:
            yield idea, variant, x, run(b, side, hold, costs)
        daily = [("Daily momentum", f"{n}d, hold {h}d", s.positive_momentum(d, n), h) for n in (5, 10) for h in (3, 5)]
        daily += [("Buy sharp drop", f"{n}d, hold {h}d", s.sharp_drop(d, n), h) for n in (3, 5) for h in (3, 5)]
        daily += [("Above moving average", f"{n}d, hold 5d", s.above_average(d, n), 5) for n in (20, 50)]
        for idea, variant, side, hold in daily:
            yield idea, variant, x, run(d, side, hold, costs, bar=DAY)
    extra = costs.round_trip_bps - Costs().round_trip_bps  # fees apply to both legs
    for lookback in (168, 336, 720):
        for z in (2.0, 2.5):
            t = run_pairs(candles["BTCUSDT"], candles["ETHUSDT"], lookback, z, round_trip_bps=1.8 + 2 * extra)
            yield "BTC-ETH pair trade", f"{lookback}h, z {z}", "BTC-ETH", t


def evaluate(folder, costs=Costs()):
    rows = []
    for idea, variant, asset, trades in experiments(folder, costs):
        inside, outside = (summarise(t) for t in split(trades))
        rows.append({"idea": idea, "variant": variant, "asset": asset,
                     **{f"is_{k}": v for k, v in inside.items()},
                     **{f"oos_{k}": v for k, v in outside.items()}})
    r = pd.DataFrame(rows)
    r["is_p_holm"] = holm(r["is_p"])
    r["passed"] = ((r["is_mean"] > 0) & (r["is_p_holm"] < 0.05)
                   & (r["oos_mean"] > 0) & (r["oos_median"] > 0) & (r["oos_p"] < 0.05))
    return r


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", default="data")
    ap.add_argument("--round-trip-bps", type=float, default=Costs().round_trip_bps,
                    help="spread plus fees per trade, in basis points (default: spread only)")
    ap.add_argument("--out", default="results.csv")
    a = ap.parse_args()
    r = evaluate(a.data, Costs(round_trip_bps=a.round_trip_bps))
    r.round(4).to_csv(a.out, index=False)
    print(f"{len(r)} tests at {a.round_trip_bps} bps per round trip")
    print(f"  in-sample p < 0.05 and positive:   {((r.is_p < 0.05) & (r.is_mean > 0)).sum()}")
    print(f"  still so after Holm correction:    {((r.is_p_holm < 0.05) & (r.is_mean > 0)).sum()}")
    print(f"  passed in- and out-of-sample:      {r.passed.sum()}")


if __name__ == "__main__":
    main()
