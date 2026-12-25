# crypto-strategy-research

I tested 12 simple trading ideas on Bitcoin, Ethereum and Solana, using hourly data from January 2021 to July 2026. **None of them passed.** This repository holds the code, the rules I used to judge each idea, and the full results.

This is research code, not trading advice, and it does not place orders.

## Results

The 12 ideas give 93 tests across assets and settings.

| Step | Tests left |
|---|---|
| All tests | 93 |
| Profitable before 2025 with p < 0.05 | 7 |
| Still significant after correcting for 93 tests (Holm) | 0 |
| Also profitable from 2025 on | 0 |

All seven early "winners" were momentum or trend ideas on Solana. Four of them lost money on average from 2025 on, and none was significant there.

The most tempting idea was buying at 21:00 UTC after a falling 20:00 candle. It averaged about +4.8 basis points per Bitcoin trade both before and after 2025. That is before exchange fees: at an assumed 10 basis points per round trip it loses money on all three assets before 2025, and nothing significant is left after that.

Every test is in [`results.csv`](results.csv).

## Rules

- **No looking ahead.** A signal uses data up to the close of its candle, and the trade opens on the next one. The tests check this by removing future data and confirming that the signals stay the same.
- **Separate periods.** 2021 to 2024 is used to judge an idea, and 2025 on to check it.
- **Costs.** Each trade pays a 0.8 basis point spread and 5 basis points for every night held. Exchange fees are extra; add them with `--round-trip-bps`.
- **No overlapping trades**, so one long move is not counted many times.
- **Many tests need a stricter bar.** With 93 tries, several will look good by chance. The Holm correction accounts for that.

To pass, an idea must be profitable and significant after correction before 2025, and profitable and significant again from 2025 on.

## Use

```
pip install -r requirements.txt
python download_data.py
python run_research.py
python run_research.py --round-trip-bps 10
```

`download_data.py` uses Binance's public API and needs no key. Run the tests with `pip install pytest` and `pytest`.

## Limits

- I had already looked at the whole period while exploring these ideas, so 2025 on is not a fully untouched test period.
- The nightly cost is a flat charge for both long and short positions. Real funding rates vary and are sometimes paid to the trader.
- Prices are spot candles. Slippage and order size are not modelled.

## License

GPL-3.0
