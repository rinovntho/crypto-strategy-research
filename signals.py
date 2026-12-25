"""Trading ideas. Each function returns +1, -1 or 0 per bar, using only data up to that bar's close."""
import numpy as np
import pandas as pd


def flag(condition, side=1):
    return np.where(pd.Series(condition).fillna(False).astype(bool), side, 0)


def past_quantile(s, q, window=4320, min_periods=2000):
    """Rolling quantile of earlier bars only."""
    return s.shift(1).rolling(window, min_periods=min_periods).quantile(q)


def red_evening_candle(b):
    """Long for one hour at 21:00 UTC if the 20:00 candle closed down."""
    return flag((b["ts"].dt.hour == 20) & (b["close"] < b["open"]))


def breakout(b, n):
    return flag(b["close"] > b["high"].shift(1).rolling(n).max())


def breakdown(b, n):
    return flag(b["close"] < b["low"].shift(1).rolling(n).min(), -1)


def strong_momentum(b, n):
    r = b["close"].pct_change(n)
    return flag(r > past_quantile(r, 0.90, window=8760))


def positive_momentum(b, n):
    return flag(b["close"].pct_change(n) > 0)


def above_average(b, n):
    return flag(b["close"] > b["close"].rolling(n).mean())


def sharp_drop(b, n):
    r = b["close"].pct_change(n)
    return flag(r < r.shift(1).expanding(min_periods=100).quantile(0.15))


def taker_ratio(b):
    return (b["taker_buy_base"] / b["volume"]).replace([np.inf, -np.inf], np.nan)


def panic_selling(b):
    r = taker_ratio(b)
    return flag(r < past_quantile(r, 0.05))


def aggressive_buying(b):
    r = taker_ratio(b)
    return flag(r > past_quantile(r, 0.95), -1)


def follow_leader(b, leader):
    """Copy a large move of the leading asset one bar later."""
    r = b[["ts"]].merge(leader[["ts", "open", "close"]], on="ts", how="left")
    r = r["close"] / r["open"] - 1
    return flag(r > past_quantile(r, 0.95)) + flag(r < past_quantile(r, 0.05), -1)


def crowded_funding(b, funding):
    """Fade extreme funding rates: long when unusually low, short when unusually high."""
    f = funding.sort_values("ts").reset_index(drop=True)
    rate = f["funding_rate"]
    rank = pd.Series(np.nan, index=f.index)
    values = rate.to_numpy()
    for i in range(500, len(values)):
        rank.iloc[i] = (values[:i] < values[i]).mean()
    f["side"] = flag(rank <= 0.10) + flag(rank >= 0.90, -1)
    f["ts"] = f["ts"].dt.floor("h")
    f = f.drop_duplicates("ts")
    return b[["ts"]].merge(f[["ts", "side"]], on="ts", how="left")["side"].fillna(0).to_numpy()
