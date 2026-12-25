import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import signals as s  # noqa: E402
from backtest import Costs, holm, nights, run  # noqa: E402
from pairs import run_pairs  # noqa: E402

FREE = Costs(0, 0)


def make_bars(n=6000, seed=1):
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
    open_ = np.r_[100, close[:-1]]
    volume = rng.uniform(1, 2, n)
    return pd.DataFrame({
        "ts": pd.date_range("2024-01-01", periods=n, freq="h", tz="UTC"),
        "open": open_, "close": close,
        "high": np.maximum(open_, close) * 1.001, "low": np.minimum(open_, close) * 0.999,
        "volume": volume, "taker_buy_base": volume * rng.uniform(0.3, 0.7, n)})


def test_entry_is_next_open_and_exit_is_close():
    b = make_bars(10)
    t = run(b, [0, 0, 1] + [0] * 7, hold=3, costs=FREE)
    assert t["gross_bps"].iloc[0] == pytest.approx((b.close[5] / b.open[3] - 1) * 1e4)
    assert t["entry"].iloc[0] == b.ts[3]


def test_short_side_and_costs():
    b = make_bars(10)
    long = run(b, [1] + [0] * 9, 2, Costs(3, 0)).iloc[0]
    short = run(b, [-1] + [0] * 9, 2, Costs(3, 0)).iloc[0]
    assert short.gross_bps == pytest.approx(-long.gross_bps)
    assert long.net_bps == pytest.approx(long.gross_bps - 3)


def test_positions_do_not_overlap():
    assert len(run(make_bars(21), np.ones(21), hold=5, costs=FREE)) == 4


def test_trades_across_missing_candles_are_skipped():
    b = make_bars(10).drop(index=4).reset_index(drop=True)
    assert run(b, [0, 0, 1] + [0] * 6, hold=3).empty


def test_nights_counts_0030_utc():
    t = lambda x: pd.Timestamp(x, tz="UTC")  # noqa: E731
    assert nights(t("2024-01-01 21:00"), t("2024-01-01 22:00")) == 0
    assert nights(t("2024-01-01 23:00"), t("2024-01-02 01:00")) == 1
    assert nights(t("2024-01-01 01:00"), t("2024-01-04 01:00")) == 3


def test_holm():
    assert holm([0.01, 0.04, np.nan, 0.03]) == pytest.approx([0.03, 0.06, np.nan, 0.06], nan_ok=True)


@pytest.mark.parametrize("make", [
    s.red_evening_candle, lambda b: s.breakout(b, 24), lambda b: s.breakdown(b, 24),
    lambda b: s.strong_momentum(b, 12), lambda b: s.positive_momentum(b, 5),
    lambda b: s.above_average(b, 20), lambda b: s.sharp_drop(b, 3),
    s.panic_selling, s.aggressive_buying, lambda b: s.follow_leader(b, b)])
def test_signals_do_not_see_the_future(make):
    b = make_bars()
    full, cut = make(b), make(b.iloc[:5000].copy())
    assert np.abs(full).sum() > 0
    np.testing.assert_array_equal(full[:5000], cut)


def test_funding_signal_does_not_see_the_future():
    b = make_bars()
    f = pd.DataFrame({"ts": b.ts[::8], "funding_rate": np.random.default_rng(2).normal(size=len(b.ts[::8]))})
    full = s.crowded_funding(b, f)
    cut = s.crowded_funding(b.iloc[:5000], f[f.ts < b.ts[5000]])
    assert np.abs(cut).sum() > 0
    np.testing.assert_array_equal(full[:5000], cut)


def test_pairs_profit_when_spread_reverts():
    a = make_bars(3000)
    t = np.arange(3000)
    b = a.copy()
    b["close"] = a["close"] * np.exp(0.02 * np.sin(t / 12))
    trades = run_pairs(a, b, 168, 1.2, round_trip_bps=0, per_night_bps=0)
    assert len(trades) > 10 and trades["gross_bps"].mean() > 0
