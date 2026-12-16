# Binance spot market universe

The public Binance ticker feed at `https://data-api.binance.vision/api/v3/ticker/24hr` carried 3,776 spot symbols on 2026-12-16. No Binance API key is needed.

## Quote-asset breakdown

| Quote suffix | Symbols | Example pairs |
| --- | ---: | --- |
| `USDT` | 801 | `BTCUSDT`, `ETHUSDT`, `SOLUSDT`, `XRPUSDT` |
| `BTC` | 488 | `ETHBTC`, `LTCBTC`, `BNBBTC` |
| `USDC` | 340 | `BTCUSDC`, `ETHUSDC`, `SOLUSDC` |
| `ETH` | 229 | `QTUMETH`, `EOSETH`, `SNTETH` |
| `FDUSD` | 197 | `BTCFDUSD`, `ETHFDUSD` |
| Other | 1,721 | `TRY`, `EUR`, `BRL`, `BIDR` and other quote assets |

The 3,776 symbols include every quote asset Binance lists on its spot ticker endpoint. The Actor does not filter by quote asset, and `quote_volume` is denominated in each pair's own quote asset.

## Feed order and the 1,000-row cap

- The full feed order is not alphabetical and not sorted by volume. The first rows on 2026-12-16 were `ETHBTC`, `LTCBTC`, `BNBBTC`, `NEOBTC`, `QTUMETH`, `EOSETH`, `SNTETH`, `BNTETH`.
- `maxResults` caps one run at 1,000 rows, so a single empty-symbol run covers at most 1,000 of the 3,776 symbols. The rest require another run or per-symbol lookups.
- Local filters in the bundled CLI run after the Actor returns rows. On the full feed they only see the first `maxResults` rows (at most 1,000), so they are a partial slice. Narrow with `--quote` and `--sort quote_volume` on a larger `maxResults`, or run exact symbols one at a time for complete coverage.

## How to check a symbol exists

Run the bundled script with `--dry-run` to inspect the request, then run the exact symbol:

```bash
python3 skills/binance-spot-tickers/scripts/query_tickers.py --symbol BTCUSDT
```

An unknown symbol fails the Actor run with a clear Apify error instead of returning an empty row. To enumerate the feed without the Actor, request the public endpoint directly:

```bash
curl -s "https://data-api.binance.vision/api/v3/ticker/24hr" | jq -r '.[].symbol'
```
