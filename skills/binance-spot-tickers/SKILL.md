---
name: binance-spot-tickers
description: Fetch current Binance spot 24-hour ticker metrics through the Binance Market Data Scraper Apify Actor, returning symbol, last price, bid, ask, 24h change percent, open, high, low, weighted average price, base and quote volume, trade count and close time for spot pairs such as BTCUSDT. Use for Binance spot prices, ticker snapshots, 24h movers, volume screening, market dashboards and scheduled price monitoring.
---

# Binance Spot Tickers

## What does this skill return?

Binance Spot Tickers runs the public [Binance Market Data Scraper - Spot Ticker Metrics Apify Actor](https://apify.com/benthepythondev/binance-market-data-scraper) and returns Binance spot 24-hour ticker metrics as clean JSON rows from `https://data-api.binance.vision/api/v3/ticker/24hr`. The live ticker feed carried 3,776 spot symbols on 2026-12-16: 801 USDT, 488 BTC, 340 USDC, 229 ETH, 197 FDUSD and 1,721 other quote assets. No Binance API key is needed.

Each row has these fields:

| Field | Type | Meaning |
| --- | --- | --- |
| `symbol` | string | Spot symbol, for example `BTCUSDT` |
| `last_price` | string | Last traded price |
| `price_change` | string | 24-hour price change in quote currency |
| `price_change_percent` | string | 24-hour price change in percent, for example `-4.156` means -4.156% |
| `weighted_average_price` | string | Volume-weighted average price |
| `open_price` | string | Price 24 hours earlier |
| `high_price` | string | 24-hour high price |
| `low_price` | string | 24-hour low price |
| `bid_price` | string | Best bid price |
| `ask_price` | string | Best ask price |
| `base_volume` | string | 24-hour volume in the base asset |
| `quote_volume` | string | 24-hour volume in the quote asset |
| `trade_count` | integer | Trades in the 24-hour window |
| `close_time` | integer | Close time as Unix epoch milliseconds |
| `source` | string | Always `Binance` |
| `scraped_at` | string | UTC ISO 8601 timestamp when the row was written |

Use this skill when a task asks for a Binance spot price, a 24-hour ticker snapshot, the biggest 24-hour movers, volume screening or structured ticker rows for a dashboard, spreadsheet or scheduled monitor. Do not use it for futures or perpetuals, order books, OHLC candles, historical data or trading signals. The upstream 24-hour ticker is a rolling 24-hour window, not a fixed calendar day.

## Setup

1. Get an Apify API token from [Apify Console](https://console.apify.com/account/integrations) and export it as `APIFY_TOKEN`, or sign in with the Apify CLI (`apify login`).
2. Install this skill:

```bash
npx skills add benthepythondev00/binance-market-data-scraper-skill --skill binance-spot-tickers -y
```

3. Or connect to the Actor directly through the Apify MCP server:

`https://mcp.apify.com/?tools=benthepythondev/binance-market-data-scraper`

## How much does a run cost?

The Actor charges `$0.002` per returned result on the Apify Free plan (`$2.00` per 1,000 results) plus a `$0.00005` Actor Start event. Paid Apify plans pay less: `$0.0018` Bronze, `$0.0017` Silver and `$0.0016` Gold per result, with lower start events (`$0.000045`, `$0.0000425` and `$0.00004`). An exact-symbol run returns one row and costs `$0.00205` on Free. A full-feed run with 1,000 rows costs `$2.00005`. Before the first paid run, state the estimated cost and cap the run with `maxTotalChargeUsd`. The bundled script computes the cap from the request (`$0.00205` for one symbol, `maxResults * $0.002 + $0.00005` for the full feed) and requests 512 MB of memory so the Actor Start charge stays at one event. The [Actor page](https://apify.com/benthepythondev/binance-market-data-scraper) shows current pricing.

## Quick start with the bundled script

The script uses only the Python standard library.

```bash
export APIFY_TOKEN=...
python3 skills/binance-spot-tickers/scripts/query_tickers.py
```

Query a specific symbol (default is `BTCUSDT`):

```bash
python3 skills/binance-spot-tickers/scripts/query_tickers.py --symbol ETHUSDT
```

Preview the exact request and cost cap without spending:

```bash
python3 skills/binance-spot-tickers/scripts/query_tickers.py --dry-run
```

Screen the full feed (up to 1,000 rows per run; see the cap note below):

```bash
python3 skills/binance-spot-tickers/scripts/query_tickers.py \
  --all-markets --max-results 500 --quote USDT --min-volume 1000000 \
  --sort quote_volume --desc --top 10
```

Filter locally after an exact-symbol or all-markets run:

```bash
python3 skills/binance-spot-tickers/scripts/query_tickers.py \
  --all-markets --max-results 200 --min-change 2 --sort price_change_percent --desc
```

Other flags: `--max-results` (1 to 1,000), `--quote`, `--min-change` and `--max-change` (percent units matching `price_change_percent`), `--min-volume` (quote-currency amount matching `quote_volume`), `--sort` (`symbol`, `last_price`, `price_change_percent`, `base_volume`, `quote_volume`, `trade_count`), `--desc`, `--top`, `--max-charge-usd`, `--timeout 300`, `--output rows.json`, `--token ...`. Run `--help` for the full list.

Local filters, sorting and `--top` run after the Actor returns rows. The full Binance feed carried 3,776 symbols on 2026-12-16 and the Actor caps one run at 1,000 rows, so all-markets filtering sees only the first `maxResults` rows. Filter with `--quote USDT` and sort by `quote_volume` on a large `maxResults`, or query exact symbols for complete coverage. The script warns when an all-markets filter runs on a partial slice.

## What inputs does the Actor read?

The Actor reads two input keys (see [references/actor-inputs.md](references/actor-inputs.md)):

| Key | Type | Default | Limits | Meaning |
| --- | --- | --- | --- | --- |
| `symbol` | string | `"BTCUSDT"` in the store schema | none | Exact Binance spot symbol passed as the `symbol` query parameter. Empty returns the full ticker feed. |
| `maxResults` | integer | `3` | 1 to 1,000 | Row cap on the dataset. Clamped by the Actor. |

Direct synchronous API example:

```bash
curl -sS -X POST \
  "https://api.apify.com/v2/acts/benthepythondev~binance-market-data-scraper/run-sync-get-dataset-items?maxTotalChargeUsd=0.00205&memory=512" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"symbol":"BTCUSDT","maxResults":3}'
```

The `maxTotalChargeUsd` and `memory` values go in the URL query string, never in the JSON body.

## Data quirks

- Prices, changes, volumes and `price_change_percent` are JSON strings. Convert with `float()` or `Decimal` before math and handle missing values. `trade_count` and `close_time` are integers.
- `price_change_percent` is already a percentage: `-4.156` means -4.156%, not a fraction. The CLI change filters use the same percent units.
- `close_time` is Unix epoch milliseconds, for example `1797447429012` is `2026-12-16T18:57:09.012Z`.
- `quote_volume` is in each pair's quote asset: USDT for `BTCUSDT`, BTC for `ETHBTC`, USDC for `ETHUSDC`. Compare volumes only within the same quote asset.
- An invalid or unknown symbol fails the Actor run with a clear Apify error and writes no row. There is no `no_results` control row.
- Empty `symbol` returns rows from the full feed. The feed order starts with `ETHBTC`, `LTCBTC`, `BNBBTC` and other low-volume pairs, not the biggest pairs, so a small `maxResults` on the full feed is not a top-volume view.
- Upstream field names differ from the output names. `volume` maps to `base_volume`, `quoteVolume` to `quote_volume`, `count` to `trade_count` and `closeTime` to `close_time`.

## Workflow

1. Confirm the task is about Binance spot ticker metrics, not futures, order books or historical candles.
2. Pick an exact symbol when you know it so the Actor returns one paid row. Use `--all-markets` only for screening and keep `maxResults` sized to the budget.
3. Estimate the cost and keep the `maxTotalChargeUsd` cap.
4. Run the bundled script, apply local filters or sorting, and keep `symbol` plus `scraped_at` so rows can be reconciled across runs.
5. State the quote asset when reporting prices or volumes, and verify consequential market or financial decisions against Binance directly.

## References

- [references/actor-inputs.md](references/actor-inputs.md): input keys, fixed upstream request, retries, exact-symbol and full-feed behavior, failures and cost caps.
- [references/output-fields.md](references/output-fields.md): exact output fields, live sample row, string and percent quirks, epoch milliseconds and ordering.
- [references/market-universe.md](references/market-universe.md): the 3,776-symbol Binance spot feed breakdown, feed order and the 1,000-row cap, checked 2026-12-16.
- [examples/input-btc.json](examples/input-btc.json): runnable Actor input for a BTC ticker lookup.
- [examples/real-sample-output.json](examples/real-sample-output.json): five rows built from live Binance responses using the Actor field mapping.

## Attribution

Built by Ben ([benthepythondev on Apify](https://apify.com/benthepythondev)). Live Actor, pricing and input schema: [Binance Market Data Scraper - Spot Ticker Metrics on Apify](https://apify.com/benthepythondev/binance-market-data-scraper). Related Apify Actors: [CoinGecko Crypto Intelligence](https://apify.com/benthepythondev/coingecko-crypto-intelligence), [Crypto Intelligence](https://apify.com/benthepythondev/crypto-intelligence), [Yahoo Finance Scraper](https://apify.com/benthepythondev/yahoo-finance-scraper).
