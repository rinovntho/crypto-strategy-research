"""Market-neutral pair trade on two correlated assets with a rolling hedge ratio."""
import numpy as np
import pandas as pd


def zscore(x, y, lookback):
    """Z-score of y - beta*x, with beta, mean and deviation from the previous `lookback` bars."""
    px, py = x.shift(1).rolling(lookback), y.shift(1).rolling(lookback)
    vx, vy = px.var(), py.var()
    cov = x.shift(1).rolling(lookback).cov(y.shift(1))
    beta = cov / vx
    mean = py.mean() - beta * px.mean()
    var = vy + beta**2 * vx - 2 * beta * cov
    return (y - beta * x - mean) / np.sqrt(var), beta


def run_pairs(a, b, lookback, z_entry, z_exit=0.5, z_stop=4.0, max_hold=72,
              round_trip_bps=1.8, per_night_bps=10.0):
    """Trade the spread between b and a; signals fill at the next bar's close."""
    m = a[["ts", "close"]].merge(b[["ts", "close"]], on="ts", suffixes=("_a", "_b"))
    x, y = np.log(m["close_a"]), np.log(m["close_b"])
    z, beta = (s.to_numpy() for s in zscore(x, y, lookback))
    x, y = x.to_numpy(), y.to_numpy()
    rows, pos, start = [], 0, 0
    for i in range(lookback + 1, len(m) - 1):
        if np.isnan(z[i]):
            continue
        if pos == 0:
            if abs(z[i]) > z_entry:
                pos, start, hedge = -int(np.sign(z[i])), i + 1, beta[i]
        elif i >= start:
            held = i - start
            if abs(z[i]) < z_exit or -pos * z[i] > z_stop or held >= max_hold:
                end = i + 1
                gross = pos * ((y[end] - y[start]) - hedge * (x[end] - x[start])) * 1e4
                cost = round_trip_bps + (end - start) // 24 * per_night_bps
                rows.append((m["ts"].iloc[start], gross, gross - cost))
                pos = 0
    return pd.DataFrame(rows, columns=["entry", "gross_bps", "net_bps"])
