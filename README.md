# Binance Spot Tickers: Agent Skill (SKILL.md) for coding agents

Binance Market Data Scraper - Spot Ticker Metrics is an Apify Actor that returns Binance spot 24-hour ticker metrics as clean JSON. This repository packages it as a portable agent skill (`skills/binance-spot-tickers/SKILL.md`) so Claude Code, Cursor, Codex, Gemini CLI and other agents that load Agent Skills can answer Binance spot price, mover and volume questions and build market dashboards without writing request code.

The skill teaches an agent when to use the Actor, which input keys it reads, how the live ticker feed is structured, what each run costs and how to cap it. The bundled Python script uses only the standard library, validates inputs, prints JSON rows, filters locally by quote asset, percent change and quote volume, sorts rows and can write the result to a file.

## Install

```bash
npx skills add benthepythondev00/binance-market-data-scraper-skill --skill binance-spot-tickers -y
```

Requires an Apify API token in `APIFY_TOKEN` (or the Apify CLI sign-in) for live runs. A dry run needs no token.

## Quick start

```bash
export APIFY_TOKEN=...
python3 skills/binance-spot-tickers/scripts/query_tickers.py
```

Query a specific symbol:

```bash
python3 skills/binance-spot-tickers/scripts/query_tickers.py --symbol ETHUSDT
```

Preview the exact request and cost cap without spending:

```bash
python3 skills/binance-spot-tickers/scripts/query_tickers.py --dry-run
```

Screen the full feed and rank by quote volume without extra Actor cost:

```bash
python3 skills/binance-spot-tickers/scripts/query_tickers.py \
  --all-markets --max-results 500 --quote USDT --min-volume 1000000 \
  --sort quote_volume --desc --top 10
```

The Actor is billed at `$0.002` per returned result plus a `$0.00005` Actor Start event on the Apify Free plan (`$2.00` per 1,000 results; paid plans go lower, to `$0.0016` per result on Gold). An exact symbol returns one row and costs `$0.00205`; 1,000 full-feed rows cost `$2.00005`. State the estimated cost before the first paid run and keep the `maxTotalChargeUsd` cap.

## What is inside

| File | Contents |
| --- | --- |
| [skills/binance-spot-tickers/SKILL.md](skills/binance-spot-tickers/SKILL.md) | Skill instructions with YAML frontmatter (`name`, `description`) and progressive disclosure to references. |
| [skills/binance-spot-tickers/scripts/query_tickers.py](skills/binance-spot-tickers/scripts/query_tickers.py) | Standard-library CLI: validates inputs, estimates cost, enforces a charge cap, calls the Apify REST API, applies local filters and sorting, and prints or saves JSON rows. |
| [skills/binance-spot-tickers/references/actor-inputs.md](skills/binance-spot-tickers/references/actor-inputs.md) | Actor input keys, fixed upstream request, retries, exact-symbol and full-feed behavior, failures and cost caps. |
| [skills/binance-spot-tickers/references/output-fields.md](skills/binance-spot-tickers/references/output-fields.md) | Every output field, live sample row, string and percent quirks, epoch milliseconds and ordering. |
| [skills/binance-spot-tickers/references/market-universe.md](skills/binance-spot-tickers/references/market-universe.md) | The 3,776-symbol Binance spot feed breakdown, feed order and the 1,000-row cap, checked 2026-12-16. |
| [skills/binance-spot-tickers/examples/real-sample-output.json](skills/binance-spot-tickers/examples/real-sample-output.json) | Five rows built from live Binance responses using the Actor field mapping (no paid Actor run was made). |
| [scripts/generate_snapshot.py](scripts/generate_snapshot.py) | Refreshes `data/actor.json` from the public Apify Store API and fails on drift with `--check`. |
| [scripts/make_sample.py](scripts/make_sample.py) | Rebuilds the sample rows from the public Binance ticker feed with the Actor field mapping. |
| [tests/test_skill.py](tests/test_skill.py) | Offline checks for frontmatter, links, script mapping, cost caps, local filters, sorting, snapshot consistency and sample rows. |

## Data source and limits

The Actor calls `https://data-api.binance.vision/api/v3/ticker/24hr`. No Binance key is required. The live feed carried 3,776 spot symbols on 2026-12-16: 801 USDT, 488 BTC, 340 USDC, 229 ETH, 197 FDUSD and 1,721 other quote assets. It accepts two input keys, `symbol` (exact spot symbol, default `BTCUSDT`) and `maxResults` (1 to 1,000, store default 3). An empty `symbol` omits the query parameter and returns the first `maxResults` rows of the full feed.

Behaviors worth knowing before you rely on a row:

- Prices, changes, volumes and `price_change_percent` are JSON strings passed through from Binance. Convert with `float()` before math.
- `price_change_percent` is a percentage (`-4.156` means -4.156%), not a decimal fraction.
- `trade_count` and `close_time` are integers; `close_time` is Unix epoch milliseconds.
- `quote_volume` is in each pair's quote asset. Compare volumes only within the same quote asset.
- The full feed order starts with `ETHBTC`, `LTCBTC`, `BNBBTC`, not the biggest pairs. A small `maxResults` on an empty symbol is not a top-volume view.
- The Actor caps one run at 1,000 rows and the full feed carries 3,776 symbols, so full-feed runs are partial slices.
- An invalid symbol or upstream failure ends the run with an error instead of a control row.

## Verify locally

```bash
python3 -m unittest discover -s tests -v
python3 scripts/generate_snapshot.py --check
```

The test suite is offline. `generate_snapshot.py --check` calls the public Apify Store API and confirms the committed metadata still matches the live Actor.

## Attribution and live product

Built and maintained by Ben ([benthepythondev on Apify](https://apify.com/benthepythondev)). Run the Actor, read pricing, or connect it through MCP:

- Actor page: https://apify.com/benthepythondev/binance-market-data-scraper
- MCP endpoint: https://mcp.apify.com/?tools=benthepythondev/binance-market-data-scraper
- Markdown twin: https://apify.com/benthepythondev/binance-market-data-scraper.md

Related Apify Actors: [CoinGecko Crypto Intelligence](https://apify.com/benthepythondev/coingecko-crypto-intelligence), [Crypto Intelligence](https://apify.com/benthepythondev/crypto-intelligence), [Yahoo Finance Scraper](https://apify.com/benthepythondev/yahoo-finance-scraper).

## License

MIT for the skill package and scripts. Market data comes from Binance's public endpoint at https://data-api.binance.vision/api/v3/ticker/24hr; review Binance's terms before redistributing records.
