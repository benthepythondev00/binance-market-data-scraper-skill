#!/usr/bin/env python3
"""Run the Binance Market Data Scraper - Spot Ticker Metrics Apify Actor from the CLI.

Standard library only. Prints dataset rows as JSON. Use --dry-run to see the
exact request and charge cap without making a paid call.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

ACTOR = "benthepythondev~binance-market-data-scraper"
API_BASE = "https://api.apify.com/v2"
PRICE_PER_RESULT_USD = 0.002
START_PRICE_USD = 0.00005
MAX_RESULTS_LIMIT = 1000
FEED_ROWS = 3776
MEMORY_MB = 512
SYMBOL_RE = re.compile(r"^[A-Z0-9]{2,40}$")
SORT_CHOICES = (
    "symbol",
    "last_price",
    "price_change_percent",
    "base_volume",
    "quote_volume",
    "trade_count",
)


def clean_symbol(value: str | None) -> str:
    symbol = "".join(str(value or "").split()).upper()
    if not symbol:
        return ""
    if not SYMBOL_RE.fullmatch(symbol):
        raise ValueError("--symbol must be a Binance spot symbol such as BTCUSDT (letters and digits only)")
    return symbol


def _number(value, flag: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{flag} must be a number") from exc
    if number != number or number in (float("inf"), float("-inf")):
        raise ValueError(f"{flag} must be a finite number")
    return number


def parse_quotes(raw: str | None) -> list[str]:
    quotes: list[str] = []
    for part in str(raw or "").split(","):
        value = part.strip().upper()
        if not value:
            continue
        if not value.isalnum():
            raise ValueError("--quote entries may contain only letters and digits")
        if value not in quotes:
            quotes.append(value)
    return quotes


def build_payload(args: argparse.Namespace) -> dict:
    if not 1 <= args.max_results <= MAX_RESULTS_LIMIT:
        raise ValueError(f"--max-results must be between 1 and {MAX_RESULTS_LIMIT}")
    if getattr(args, "all_markets", False):
        if getattr(args, "symbol", None) is not None:
            raise ValueError("use --symbol for one pair or --all-markets for the full feed, not both")
        symbol = ""
    else:
        raw_symbol = getattr(args, "symbol", None)
        symbol = clean_symbol("BTCUSDT" if raw_symbol is None else raw_symbol)
        if not symbol:
            raise ValueError("--symbol cannot be empty; use --all-markets to query the full feed")
    return {"symbol": symbol, "maxResults": args.max_results}


def build_filters(args: argparse.Namespace) -> dict:
    quotes = parse_quotes(args.quote)
    min_change = _number(args.min_change, "--min-change") if str(args.min_change or "").strip() else None
    max_change = _number(args.max_change, "--max-change") if str(args.max_change or "").strip() else None
    if min_change is not None and max_change is not None and min_change > max_change:
        raise ValueError("--min-change must be less than or equal to --max-change")
    min_volume = (
        _number(args.min_volume, "--min-volume")
        if str(args.min_volume or "").strip()
        else None
    )
    if min_volume is not None and min_volume < 0:
        raise ValueError("--min-volume must be 0 or greater")
    sort = str(args.sort or "").strip()
    if sort and sort not in SORT_CHOICES:
        raise ValueError(f"--sort must be one of: {', '.join(SORT_CHOICES)}")
    top = None
    if str(args.top or "").strip():
        try:
            top = int(str(args.top).strip())
        except ValueError as exc:
            raise ValueError("--top must be a positive integer") from exc
        if top < 1:
            raise ValueError("--top must be at least 1")
    return {
        "quotes": quotes,
        "min_change": min_change,
        "max_change": max_change,
        "min_volume": min_volume,
        "sort": sort or None,
        "desc": bool(args.desc),
        "top": top,
    }


def has_filters(filters: dict) -> bool:
    return bool(
        filters.get("quotes")
        or filters.get("min_change") is not None
        or filters.get("max_change") is not None
        or filters.get("min_volume") is not None
        or filters.get("sort")
        or filters.get("top")
    )


def safe_float(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def apply_filters(rows: list, filters: dict) -> list:
    quotes = filters.get("quotes") or []
    min_change = filters.get("min_change")
    max_change = filters.get("max_change")
    min_volume = filters.get("min_volume")
    output = []
    for row in rows:
        symbol = str(row.get("symbol") or "").upper()
        if quotes and not any(symbol.endswith(quote) for quote in quotes):
            continue
        if min_change is not None or max_change is not None:
            change = safe_float(row.get("price_change_percent"))
            if change is None:
                continue
            if min_change is not None and change < min_change:
                continue
            if max_change is not None and change > max_change:
                continue
        if min_volume is not None:
            volume = safe_float(row.get("quote_volume"))
            if volume is None or volume < min_volume:
                continue
        output.append(row)
    return output


def sort_rows(rows: list, field: str, desc: bool = False) -> list:
    if not field:
        return list(rows)
    if field == "symbol":
        return sorted(rows, key=lambda row: str(row.get("symbol") or "").upper(), reverse=desc)
    present = []
    missing = []
    for row in rows:
        value = safe_float(row.get(field))
        if value is None:
            missing.append(row)
        else:
            present.append((value, row))
    present.sort(key=lambda item: item[0], reverse=desc)
    return [row for _, row in present] + missing


def apply_top(rows: list, top: int | None) -> list:
    return rows[:top] if top else rows


def estimate_cost(payload: dict) -> float:
    # An exact symbol returns one row; an empty symbol returns up to maxResults rows.
    rows = 1 if payload["symbol"] else payload["maxResults"]
    return round(rows * PRICE_PER_RESULT_USD + START_PRICE_USD, 5)


def cost_cap(payload: dict, max_charge_usd: float | None) -> float:
    if max_charge_usd is not None:
        if max_charge_usd <= 0:
            raise ValueError("--max-charge-usd must be greater than 0")
        return round(max_charge_usd, 5)
    return estimate_cost(payload)


def request_url(cap: float, timeout: int) -> str:
    query = urllib.parse.urlencode({
        "timeout": timeout,
        "maxTotalChargeUsd": cap,
        "memory": MEMORY_MB,
    })
    return f"{API_BASE}/acts/{ACTOR}/run-sync-get-dataset-items?{query}"


def run_request(payload: dict, cap: float, timeout: int, token: str, base: str = API_BASE) -> list:
    query = urllib.parse.urlencode({
        "timeout": timeout,
        "maxTotalChargeUsd": cap,
        "memory": MEMORY_MB,
    })
    url = f"{base}/acts/{ACTOR}/run-sync-get-dataset-items?{query}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "binance-spot-tickers-skill/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout + 30) as resp:
            body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:600]
        raise RuntimeError(f"Apify API HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Apify API request failed: {exc.reason}") from exc
    data = json.loads(body) if body.strip() else []
    if not isinstance(data, list):
        raise RuntimeError(f"unexpected Apify response: {body[:400]}")
    return data


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Run the Binance Market Data Scraper - Spot Ticker Metrics Apify Actor and print JSON rows.",
        epilog=(
            "Cost: $0.002 per returned result plus $0.00005 Actor Start on the Apify Free plan. "
            "An exact symbol returns one row ($0.00205); --all-markets returns up to maxResults rows "
            "from the full Binance ticker feed."
        ),
    )
    pair = p.add_mutually_exclusive_group()
    pair.add_argument("--symbol", default=None,
                      help="Binance spot symbol, for example BTCUSDT (default BTCUSDT).")
    pair.add_argument("--all-markets", action="store_true",
                      help="Send an empty symbol to fetch rows from the full Binance ticker feed.")
    p.add_argument("--max-results", type=int, default=3,
                   help=f"Row cap, 1 to {MAX_RESULTS_LIMIT} (default 3, the store default).")
    p.add_argument("--quote", default="",
                   help="Comma-separated quote suffixes to keep locally, for example USDT,USDC,BTC.")
    p.add_argument("--min-change", default="",
                   help="Keep rows with price_change_percent >= this percent value (for example 2).")
    p.add_argument("--max-change", default="",
                   help="Keep rows with price_change_percent <= this percent value (for example -2).")
    p.add_argument("--min-volume", default="",
                   help="Keep rows with quote_volume >= this quote-currency amount.")
    p.add_argument("--sort", default="", help=f"Sort locally by one of: {', '.join(SORT_CHOICES)}.")
    p.add_argument("--desc", action="store_true", help="Sort descending.")
    p.add_argument("--top", default="", help="Keep only the first N rows after filtering and sorting.")
    p.add_argument("--max-charge-usd", type=float)
    p.add_argument("--timeout", type=int, default=300)
    p.add_argument("--token")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--output", help="Write rows to this path instead of stdout (still prints a summary).")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        payload = build_payload(args)
        filters = build_filters(args)
        cap = cost_cap(payload, args.max_charge_usd)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    warning = None
    if has_filters(filters) and not payload["symbol"]:
        warning = (
            "local filters, sorting and --top run after the Actor slices the Binance feed; "
            f"the feed carried {FEED_ROWS} symbols on 2026-12-16 and maxResults caps at "
            f"{MAX_RESULTS_LIMIT}, so treat filtered all-markets results as a partial slice"
        )
        print(f"warning: {warning}", file=sys.stderr)

    if args.dry_run:
        result = {
            "dry_run": True,
            "method": "POST",
            "url": request_url(cap, args.timeout),
            "headers": {"Authorization": "Bearer <APIFY_TOKEN>", "Content-Type": "application/json"},
            "body": payload,
            "estimated_cost_usd": estimate_cost(payload),
            "max_total_charge_usd": cap,
            "memory_mb": MEMORY_MB,
            "local_filters": filters,
        }
        if warning:
            result["filter_warning"] = warning
        print(json.dumps(result, indent=2))
        return 0

    token = args.token or os.environ.get("APIFY_TOKEN")
    if not token:
        print("error: set APIFY_TOKEN or pass --token", file=sys.stderr)
        return 2
    try:
        rows = run_request(payload, cap, args.timeout, token)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if not isinstance(rows, list):
        rows = []
    rows = apply_filters(rows, filters)
    if filters["sort"]:
        rows = sort_rows(rows, filters["sort"], filters["desc"])
    rows = apply_top(rows, filters["top"])
    text = json.dumps(rows, indent=2)
    if args.output:
        pathlib.Path(args.output).write_text(text, encoding="utf-8")
        print(json.dumps({"rows": len(rows), "output": args.output, "max_total_charge_usd": cap}))
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
