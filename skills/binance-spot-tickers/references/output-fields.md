# Output fields

Each dataset item is one Binance spot 24-hour ticker from `https://data-api.binance.vision/api/v3/ticker/24hr`.

| Field | Type | Meaning | Binance source key |
| --- | --- | --- | --- |
| `symbol` | string | Spot symbol, for example `BTCUSDT` | `symbol` |
| `last_price` | string | Last traded price | `lastPrice` |
| `price_change` | string | 24-hour price change in quote currency | `priceChange` |
| `price_change_percent` | string | 24-hour price change in percent, for example `-4.156` means -4.156% | `priceChangePercent` |
| `weighted_average_price` | string | Volume-weighted average price | `weightedAvgPrice` |
| `open_price` | string | Price 24 hours earlier | `openPrice` |
| `high_price` | string | 24-hour high price | `highPrice` |
| `low_price` | string | 24-hour low price | `lowPrice` |
| `bid_price` | string | Best bid price | `bidPrice` |
| `ask_price` | string | Best ask price | `askPrice` |
| `base_volume` | string | 24-hour volume in the base asset | `volume` |
| `quote_volume` | string | 24-hour volume in the quote asset | `quoteVolume` |
| `trade_count` | integer | Number of trades in the 24-hour window | `count` |
| `close_time` | integer | Close time as Unix epoch milliseconds | `closeTime` |
| `source` | string | Always `Binance` | added by the Actor |
| `scraped_at` | string | UTC ISO 8601 timestamp when the row was written | added by the Actor |

The Actor does not include `prevClosePrice`, `lastQty`, `bidQty`, `askQty`, `openTime`, `firstId` or `lastId` from the upstream response.

## Example row

```json
{
  "symbol": "BTCUSDT",
  "last_price": "43392.61000000",
  "price_change": "-1881.52000000",
  "price_change_percent": "-4.156",
  "weighted_average_price": "43929.79542360",
  "open_price": "45274.13000000",
  "high_price": "45790.75000000",
  "low_price": "42507.00000000",
  "bid_price": "43391.26000000",
  "ask_price": "43391.27000000",
  "base_volume": "34092.81046000",
  "quote_volume": "1497690188.92325870",
  "trade_count": 5669023,
  "close_time": 1797447429012,
  "source": "Binance",
  "scraped_at": "2026-12-16T18:57:08.201461+00:00"
}
```

The bundled `examples/real-sample-output.json` holds five rows built from live Binance responses on 2026-12-16 with this exact mapping.

## Value formats and quirks

- Prices, changes, volumes and `price_change_percent` are JSON strings. Convert with `float()` or `Decimal` before arithmetic and handle missing values.
- `price_change_percent` is a percentage, not a decimal fraction. `-4.156` means -4.156%; the bundled CLI change filters use percent units.
- `trade_count` and `close_time` are JSON integers. `close_time` is Unix epoch milliseconds, for example `1797447429012` is `2026-12-16T18:57:09.012Z`.
- `base_volume` is base-asset volume and `quote_volume` is quote-asset turnover. `quote_volume` units follow the symbol suffix: USDT for `BTCUSDT`, BTC for `ETHBTC`, USDC for `ETHUSDC`. Compare volumes across symbols only within the same quote asset.
- `price_change` is in quote currency, not percent. Use `price_change_percent` for screening across pairs.
- `scraped_at` is written once per row in UTC with a `+00:00` suffix.
- Binance's 24-hour ticker is a rolling window, not a fixed calendar day. Values move between runs.

## Ordering and slicing

- An exact symbol returns one row. The full feed keeps the order returned by Binance, which starts with `ETHBTC`, `LTCBTC`, `BNBBTC` on 2026-12-16. The Actor does not sort.
- The Actor slices to `maxResults` before writing rows. With the store default of 3 and an empty symbol, only the first 3 feed rows are returned.
- The bundled script applies optional local filters, sorting and `--top` after the Actor returns rows.
- An invalid symbol or upstream failure ends the run with an error instead of writing a control row. Dataset consumers see either ticker rows or a failed run.
