"""Small event-study backtester: fixed holding period, costs, no overlapping trades."""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

SPLIT = pd.Timestamp("2025-01-01", tz="UTC")  # before: in-sample, from here: out-of-sample
FUNDING_TIME = pd.Timedelta(minutes=30)       # daily holding fee is charged at 00:30 UTC


@dataclass(frozen=True)
class Costs:
    round_trip_bps: float = 0.8   # spread only; add exchange fees here
    per_night_bps: float = 5.0


def nights(entry, exit_):
    """Number of 00:30 UTC fee times in (entry, exit]."""
    day = pd.Timedelta(days=1)
    epoch = pd.Timestamp("1970-01-01", tz="UTC")
    return (exit_ - FUNDING_TIME - epoch) // day - (entry - FUNDING_TIME - epoch) // day


def run(bars, side, hold, costs=Costs(), bar=pd.Timedelta(hours=1), overlap=False):
    """Trade a signal known at the close of bar i.

    side: +1 long, -1 short, 0 or NaN no trade, one value per bar.
    Entry is the open of bar i+1, exit the close of bar i+hold.
    With overlap=False a signal is ignored while a position is open.
    """
    side = np.nan_to_num(np.asarray(side, dtype=float))
    ts, opens, closes = bars["ts"], bars["open"].to_numpy(), bars["close"].to_numpy()
    rows, free_from = [], 0
    for i in np.flatnonzero(side):
        j = i + hold
        if j >= len(bars) or (not overlap and i < free_from):
            continue
        if ts.iloc[j] - ts.iloc[i] != hold * bar:  # missing candles
            continue
        entry, exit_ = ts.iloc[i] + bar, ts.iloc[j] + bar
        gross = (closes[j] / opens[i + 1] - 1) * side[i] * 1e4
        cost = costs.round_trip_bps + nights(entry, exit_) * costs.per_night_bps
        rows.append((entry, gross, gross - cost))
        free_from = j
    return pd.DataFrame(rows, columns=["entry", "gross_bps", "net_bps"])


def summarise(trades):
    """Statistics per trade, in basis points, after costs."""
    x = trades["net_bps"].to_numpy(dtype=float)
    if len(x) < 15:
        return {"n": len(x), "mean": np.nan, "median": np.nan, "win": np.nan, "p": np.nan}
    return {"n": len(x), "mean": x.mean(), "median": np.median(x), "win": (x > 0).mean(),
            "p": stats.ttest_1samp(x, 0).pvalue}


def split(trades):
    out = trades["entry"] >= SPLIT
    return trades[~out], trades[out]


def holm(p):
    """Holm-adjusted p-values; controls false positives when many ideas are tested."""
    p = np.asarray(p, dtype=float)
    out = np.full(len(p), np.nan)
    order = [i for i in np.argsort(p) if not np.isnan(p[i])]
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, p[i] * (len(order) - rank)))
        out[i] = running
    return out
