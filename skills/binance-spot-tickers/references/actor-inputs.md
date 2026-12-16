# Actor inputs

The Actor is `benthepythondev/binance-market-data-scraper` (Actor ID `entg8mQZgnaEZJhrK`, checked 2026-12-16). It reads two optional keys from the run input JSON.

## Input keys

| Key | Type | Default | Limits | Meaning |
| --- | --- | --- | --- | --- |
| `symbol` | string | `"BTCUSDT"` in the store input schema | none | Binance spot symbol passed as the `symbol` query parameter. Exact match, uppercase, for example `BTCUSDT`. |
| `maxResults` | integer | `3` | 1 to 1,000 | Maximum rows saved to the default dataset. Values below 1 or above 1,000 are clamped by the Actor. |

No other input keys are read by the current build. There are no quote, change, volume, sorting or pagination inputs; the bundled script handles those locally after the run.

## Request mapping

The Actor calls one public endpoint:

`GET https://data-api.binance.vision/api/v3/ticker/24hr?symbol=<symbol>`

- The request sends no Binance API key, token or request body. Only your Apify token is needed to run the Actor.
- The endpoint returns one JSON object for an exact symbol, or a JSON array of every symbol when the `symbol` query parameter is omitted.
- The Actor builds its request parameters by rendering `{"symbol": "{symbol}"}` and then dropping empty or null values. An empty or missing `symbol` input therefore drops the `symbol` parameter and calls the full ticker feed. Every other input returns the single exact-match symbol.
- It uses a 90 second timeout, follows redirects and retries transient failures up to 4 attempts with 2, 4, 6 and 8 second backoff. Retryable statuses are 408, 425, 429, 500, 502, 503 and 504; other non-200 statuses stop the retry loop.
- The build sends a descriptive User-Agent identifying the Apify Actor publisher.
- The response is mapped to the flat row documented in [output-fields.md](output-fields.md). For an exact symbol the object is wrapped as a one-row list.

## Symbol behavior

- `symbol` is exact and case-sensitive at Binance. Pass uppercase symbols such as `BTCUSDT`; the bundled script uppercases `--symbol` before sending it.
- An unknown symbol returns HTTP 400 `{"code":-1121,"msg":"Invalid symbol."}` from Binance. The Actor breaks on that non-retryable status, has no row to push and fails the run with `Binance did not return a usable response after retries.` No dataset row is written.
- Empty or omitted `symbol` returns rows from the full feed. The live Binance ticker feed carried 3,776 symbols on 2026-12-16 and its order starts with `ETHBTC`, `LTCBTC`, `BNBBTC` and other low-volume pairs. A small `maxResults` on the full feed is therefore not a top-volume view; sort locally or query symbols directly. See [market-universe.md](market-universe.md).
- `maxResults` slices `rows[:maxResults]` after parsing. With an exact symbol, at most one row exists regardless of `maxResults`. With an empty symbol, the Actor returns the first `maxResults` rows of the feed, up to 1,000.
- There is no pagination and no offset input. A run returns at most 1,000 rows.

## Empty results and failures

The Actor raises a clear error when it has zero rows to push:

- Invalid symbol: the upstream returns HTTP 400 and the run fails with `Binance did not return a usable response after retries.`
- Upstream outage or repeated 5xx: after 4 attempts the run fails with the same message.
- No control row is written. Consumers see either ticker rows or a failed run.

## Cost and caps

Pay-per-event pricing listed on the Actor (checked 2026-12-16):

| Event | Free | Bronze | Silver | Gold |
| --- | --- | --- | --- | --- |
| `apify-default-dataset-item` (per result) | `$0.002` | `$0.0018` | `$0.0017` | `$0.0016` |
| `apify-actor-start` (one event at 512 MB) | `$0.00005` | `$0.000045` | `$0.0000425` | `$0.00004` |

- Pass `maxTotalChargeUsd` in the Apify request query string to cap spending.
- The Actor runs at 512 MB by default, which charges one Actor Start event. The bundled script passes `memory=512` explicitly.
- An exact symbol returns one row, so a successful run costs `$0.00205` on Free. The bundled script caps that default at `$0.00205`.
- Full-feed worst case on Free: `maxResults * $0.002 + $0.00005`, rounded to five decimals. Examples: 3 rows cost `$0.00605`, 100 rows cost `$0.20005`, 1,000 rows cost `$2.00005`.
- The bundled script computes the cap from the payload and accepts an explicit `--max-charge-usd`.

## Permissions

The Actor runs with limited permissions and requests only `datasets.write`. It does not need a Binance account or API key.
