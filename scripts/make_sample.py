#!/usr/bin/env python3
"""Build examples/real-sample-output.json from the public Binance ticker feed.

Maps the upstream response with the exact field mapping used by the
Binance Market Data Scraper - Spot Tickers Apify Actor, so the sample can be
refreshed without making a paid Actor run.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import urllib.parse
import urllib.request
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "skills" / "binance-spot-tickers" / "examples" / "real-sample-output.json"
API = "https://data-api.binance.vision/api/v3/ticker/24hr"
DEFAULT_SYMBOLS = ("BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT")

FIELDS = {
    "symbol": "symbol",
    "last_price": "lastPrice",
    "price_change": "priceChange",
    "price_change_percent": "priceChangePercent",
    "weighted_average_price": "weightedAvgPrice",
    "open_price": "openPrice",
    "high_price": "highPrice",
    "low_price": "lowPrice",
    "bid_price": "bidPrice",
    "ask_price": "askPrice",
    "base_volume": "volume",
    "quote_volume": "quoteVolume",
    "trade_count": "count",
    "close_time": "closeTime",
}


def fetch(symbol: str) -> dict:
    url = f"{API}?{urllib.parse.urlencode({'symbol': symbol})}"
    req = urllib.request.Request(url, headers={"User-Agent": "binance-spot-tickers-skill/1.0", "X-IE-Probe": "1"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def map_row(item: dict, scraped_at: str) -> dict:
    row = {field: item.get(source) for field, source in FIELDS.items()}
    row["source"] = "Binance"
    row["scraped_at"] = scraped_at
    return row


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--symbols", default=",".join(DEFAULT_SYMBOLS))
    parser.add_argument("--output", default=str(OUT))
    args = parser.parse_args()
    symbols = [" ".join(part.split()).upper() for part in args.symbols.split(",") if part.strip()]
    scraped_at = datetime.now(timezone.utc).isoformat()
    rows = [map_row(fetch(symbol), scraped_at) for symbol in symbols]
    path = pathlib.Path(args.output)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(rows)} rows to {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
