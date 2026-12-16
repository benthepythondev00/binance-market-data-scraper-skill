"""Offline tests for the Binance Spot Tickers agent skill package."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "skills" / "binance-spot-tickers"
SKILL_MD = SKILL_DIR / "SKILL.md"
SCRIPT = SKILL_DIR / "scripts" / "query_tickers.py"
ACTOR_URL = "https://apify.com/benthepythondev/binance-market-data-scraper"
SAMPLE = SKILL_DIR / "examples" / "real-sample-output.json"

sys.path.insert(0, str(SKILL_DIR / "scripts"))
import query_tickers as q  # noqa: E402


def no_filters(**over):
    base = {
        "quotes": [], "min_change": None, "max_change": None,
        "min_volume": None, "sort": None, "desc": False, "top": None,
    }
    base.update(over)
    return base


class FrontmatterTests(unittest.TestCase):
    def setUp(self):
        self.text = SKILL_MD.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", self.text, re.S)
        self.assertIsNotNone(m, "SKILL.md must start with YAML frontmatter")
        self.meta = {}
        for line in m.group(1).splitlines():
            key, _, value = line.partition(":")
            self.meta[key.strip()] = value.strip()
        self.body = m.group(2)

    def test_name_format(self):
        self.assertEqual(self.meta.get("name"), "binance-spot-tickers")
        self.assertRegex(self.meta["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertLessEqual(len(self.meta["name"]), 64)

    def test_description(self):
        desc = self.meta.get("description", "")
        self.assertTrue(20 <= len(desc) <= 1024, len(desc))
        self.assertNotIn(": ", desc, "unquoted colon-space breaks YAML frontmatter")
        for word in ("Binance", "spot", "ticker", "Apify", "USDT", "percent"):
            self.assertIn(word.lower(), desc.lower())

    def test_progressive_disclosure(self):
        self.assertLess(len(self.text.splitlines()), 220)
        self.assertIn("references/actor-inputs.md", self.body)
        self.assertIn("references/output-fields.md", self.body)
        self.assertIn("references/market-universe.md", self.body)
        self.assertIn("examples/real-sample-output.json", self.body)

    def test_public_prose_hygiene(self):
        for path in [
            SKILL_MD, ROOT / "README.md", ROOT / "llms.txt",
            SKILL_DIR / "references" / "actor-inputs.md",
            SKILL_DIR / "references" / "output-fields.md",
            SKILL_DIR / "references" / "market-universe.md",
        ]:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("\u2014", text, f"em dash in {path.name}")
            self.assertNotIn("\u2013", text, f"en dash in {path.name}")
            self.assertNotIn("github.io", text)
            self.assertNotIn("stripe.com", text)
            self.assertNotIn("gumroad", text)
            self.assertNotIn("rapidapi", text.lower())
            self.assertNotIn("paypal", text.lower())
            self.assertNotIn("api.market", text.lower())
            self.assertNotIn("whop.com", text.lower())

    def test_attribution_and_cost(self):
        self.assertIn(ACTOR_URL, self.text)
        self.assertIn("0.002", self.text)
        self.assertIn("0.00005", self.text)
        self.assertIn("maxTotalChargeUsd", self.text)
        self.assertIn("3,776", self.text)
        self.assertIn("data-api.binance.vision", self.text)


class ScriptTests(unittest.TestCase):
    def args(self, **over):
        base = dict(
            symbol=None, all_markets=False, quote="", min_change="", max_change="",
            min_volume="", sort="", desc=False, top="", max_results=3,
            max_charge_usd=None, timeout=300, token=None, dry_run=True, output=None,
        )
        base.update(over)
        return argparse.Namespace(**base)

    def test_payload_and_validation(self):
        self.assertEqual(q.build_payload(self.args()), {"symbol": "BTCUSDT", "maxResults": 3})
        self.assertEqual(
            q.build_payload(self.args(symbol="  ethusdt ", max_results=5)),
            {"symbol": "ETHUSDT", "maxResults": 5},
        )
        self.assertEqual(
            q.build_payload(self.args(all_markets=True, max_results=20)),
            {"symbol": "", "maxResults": 20},
        )
        for bad in (0, -1, 1001):
            with self.subTest(max_results=bad), self.assertRaises(ValueError):
                q.build_payload(self.args(max_results=bad))
        for bad in ("BTC-USDT", "", "B"):
            with self.subTest(symbol=bad), self.assertRaises(ValueError):
                q.build_payload(self.args(symbol=bad))
        with self.assertRaises(ValueError):
            q.build_payload(self.args(symbol="BTCUSDT", all_markets=True))

    def test_filter_parsing(self):
        filters = q.build_filters(self.args(
            quote="usdt, usdc, USDT", min_change="-5", max_change="10",
            min_volume="1000000", sort="quote_volume", desc=True, top="5",
        ))
        self.assertEqual(filters, {
            "quotes": ["USDT", "USDC"], "min_change": -5.0, "max_change": 10.0,
            "min_volume": 1000000.0, "sort": "quote_volume", "desc": True, "top": 5,
        })
        self.assertEqual(q.build_filters(self.args()), no_filters())

    def test_filter_validation_errors(self):
        bad_cases = [
            dict(quote="US-T"),
            dict(min_change="abc"),
            dict(max_change="nan"),
            dict(min_change="5", max_change="-5"),
            dict(min_volume="-1"),
            dict(sort="price"),
            dict(top="0"),
            dict(top="-2"),
            dict(top="x"),
        ]
        for case in bad_cases:
            with self.subTest(case=case), self.assertRaises(ValueError):
                q.build_filters(self.args(**case))

    def test_cost_cap(self):
        self.assertEqual(q.estimate_cost({"symbol": "BTCUSDT", "maxResults": 3}), 0.00205)
        self.assertEqual(q.estimate_cost({"symbol": "BTCUSDT", "maxResults": 1000}), 0.00205)
        self.assertEqual(q.estimate_cost({"symbol": "", "maxResults": 3}), 0.00605)
        self.assertEqual(q.estimate_cost({"symbol": "", "maxResults": 1000}), 2.00005)
        self.assertEqual(q.cost_cap({"symbol": "", "maxResults": 1000}, None), 2.00005)
        self.assertEqual(q.cost_cap({"symbol": "", "maxResults": 1000}, 0.5), 0.5)
        self.assertEqual(q.cost_cap({"symbol": "BTCUSDT", "maxResults": 3}, 0.5), 0.5)
        with self.assertRaises(ValueError):
            q.cost_cap({"symbol": "BTCUSDT", "maxResults": 3}, 0)
        with self.assertRaises(ValueError):
            q.cost_cap({"symbol": "BTCUSDT", "maxResults": 3}, -1)

    def test_request_url(self):
        url = q.request_url(0.00205, 300)
        self.assertIn("benthepythondev~binance-market-data-scraper/run-sync-get-dataset-items", url)
        self.assertIn("maxTotalChargeUsd=0.00205", url)
        self.assertIn("memory=512", url)
        self.assertIn("timeout=300", url)

    def test_apply_filters(self):
        rows = json.loads(SAMPLE.read_text(encoding="utf-8"))
        self.assertEqual(len(q.apply_filters(rows, no_filters(quotes=["USDT"]))), 5)
        self.assertEqual(q.apply_filters(rows, no_filters(quotes=["BTC"])), [])
        self.assertEqual(len(q.apply_filters(rows, no_filters(quotes=["USDT", "BTC"]))), 5)

        self.assertEqual(
            sorted(row["symbol"] for row in q.apply_filters(rows, no_filters(min_change=-3.0))),
            ["BNBUSDT", "XRPUSDT"],
        )
        self.assertEqual(
            sorted(row["symbol"] for row in q.apply_filters(rows, no_filters(max_change=-4.0))),
            ["BTCUSDT", "ETHUSDT"],
        )
        self.assertEqual(
            sorted(row["symbol"] for row in q.apply_filters(
                rows, no_filters(min_change=-3.0, max_change=-2.5))),
            ["BNBUSDT", "XRPUSDT"],
        )
        self.assertEqual(
            sorted(row["symbol"] for row in q.apply_filters(rows, no_filters(min_volume=100000000))),
            ["BTCUSDT", "ETHUSDT", "SOLUSDT"],
        )
        self.assertEqual(q.apply_filters(rows, no_filters()), rows)

        with_missing = [
            {"symbol": "AAAUSDT", "price_change_percent": None, "quote_volume": None},
            {"symbol": "BBBUSDT", "price_change_percent": "1.5", "quote_volume": "5"},
        ]
        self.assertEqual(
            [row["symbol"] for row in q.apply_filters(with_missing, no_filters(min_change=-5))],
            ["BBBUSDT"],
        )
        self.assertEqual(
            [row["symbol"] for row in q.apply_filters(with_missing, no_filters(min_volume=0))],
            ["BBBUSDT"],
        )

    def test_sort_rows_and_top(self):
        rows = json.loads(SAMPLE.read_text(encoding="utf-8"))
        self.assertEqual(q.sort_rows(rows, "symbol")[0]["symbol"], "BNBUSDT")
        self.assertEqual(q.sort_rows(rows, "symbol", desc=True)[0]["symbol"], "XRPUSDT")
        self.assertEqual(q.sort_rows(rows, "last_price", desc=True)[0]["symbol"], "BTCUSDT")
        self.assertEqual(q.sort_rows(rows, "quote_volume", desc=True)[0]["symbol"], "BTCUSDT")
        self.assertEqual(len(q.sort_rows(rows, "")), 5)

        mixed = [
            {"symbol": "AAAUSDT", "last_price": None},
            {"symbol": "BBBUSDT", "last_price": "10"},
            {"symbol": "CCCUSDT", "last_price": "20"},
        ]
        self.assertEqual([r["symbol"] for r in q.sort_rows(mixed, "last_price")],
                         ["BBBUSDT", "CCCUSDT", "AAAUSDT"])
        self.assertEqual([r["symbol"] for r in q.sort_rows(mixed, "last_price", desc=True)],
                         ["CCCUSDT", "BBBUSDT", "AAAUSDT"])
        self.assertEqual(q.apply_top(rows, 2), rows[:2])
        self.assertEqual(q.apply_top(rows, None), rows)

    def test_dry_run_cli_default(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--dry-run"],
            capture_output=True, text=True, check=True,
        )
        out = json.loads(proc.stdout)
        self.assertTrue(out["dry_run"])
        self.assertEqual(out["body"], {"symbol": "BTCUSDT", "maxResults": 3})
        self.assertIn("maxTotalChargeUsd=0.00205", out["url"])
        self.assertIn("memory=512", out["url"])
        self.assertEqual(out["memory_mb"], 512)
        self.assertEqual(out["estimated_cost_usd"], 0.00205)
        self.assertEqual(out["max_total_charge_usd"], 0.00205)
        self.assertEqual(out["local_filters"], no_filters())
        self.assertNotIn("filter_warning", out)
        self.assertNotIn("APIFY_TOKEN=", proc.stdout)
        self.assertNotIn("Bearer ey", proc.stdout)
        self.assertEqual(proc.stderr.strip(), "")

    def test_dry_run_cli_all_markets_and_warning(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--all-markets", "--max-results", "20",
             "--quote", "USDT", "--min-change", "-5", "--sort", "quote_volume",
             "--desc", "--top", "2", "--dry-run"],
            capture_output=True, text=True, check=True,
        )
        out = json.loads(proc.stdout)
        self.assertEqual(out["body"], {"symbol": "", "maxResults": 20})
        self.assertEqual(out["estimated_cost_usd"], 0.04005)
        self.assertEqual(out["max_total_charge_usd"], 0.04005)
        self.assertEqual(out["local_filters"], {
            "quotes": ["USDT"], "min_change": -5.0, "max_change": None,
            "min_volume": None, "sort": "quote_volume", "desc": True, "top": 2,
        })
        self.assertIn("filter_warning", out)
        self.assertIn("3776", out["filter_warning"])
        self.assertIn("warning:", proc.stderr)

    def test_dry_run_cli_all_markets_no_filters_no_warning(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--all-markets", "--max-results", "100", "--dry-run"],
            capture_output=True, text=True, check=True,
        )
        out = json.loads(proc.stdout)
        self.assertEqual(out["body"], {"symbol": "", "maxResults": 100})
        self.assertEqual(out["max_total_charge_usd"], 0.20005)
        self.assertNotIn("filter_warning", out)
        self.assertEqual(proc.stderr.strip(), "")

    def test_invalid_cli_exits_2(self):
        cases = [
            ["--max-results", "0"],
            ["--max-results", "1001"],
            ["--symbol", "BTC-USDT"],
            ["--symbol", ""],
            ["--symbol", "BTCUSDT", "--all-markets"],
            ["--min-change", "abc"],
            ["--min-change", "0.5", "--max-change", "-0.5"],
            ["--min-volume", "-5"],
            ["--sort", "price"],
            ["--top", "0"],
            ["--max-charge-usd", "0"],
        ]
        for argv in cases:
            with self.subTest(argv=argv):
                proc = subprocess.run(
                    [sys.executable, str(SCRIPT), *argv, "--dry-run"],
                    capture_output=True, text=True,
                )
                self.assertEqual(proc.returncode, 2)
                self.assertIn("error:", proc.stderr)


class ContentTests(unittest.TestCase):
    def test_snapshot_matches_actor(self):
        snap = json.loads((ROOT / "data" / "actor.json").read_text(encoding="utf-8"))
        self.assertEqual(snap["actor"], "benthepythondev/binance-market-data-scraper")
        self.assertEqual(snap["actor_id"], "entg8mQZgnaEZJhrK")
        self.assertEqual(snap["title"], "Binance Market Data Scraper - Spot Ticker Metrics")
        self.assertEqual(snap["store_url"], ACTOR_URL)
        self.assertEqual(snap["markdown_url"], ACTOR_URL + ".md")
        self.assertEqual(
            snap["mcp_url"],
            "https://mcp.apify.com/?tools=benthepythondev/binance-market-data-scraper",
        )
        prices = [e["price_usd"] for e in snap["pricing_events"]]
        self.assertIn(0.002, prices)
        self.assertIn(0.00005, prices)

    def test_sample_output_contract(self):
        rows = json.loads(SAMPLE.read_text(encoding="utf-8"))
        self.assertEqual([row["symbol"] for row in rows],
                         ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT"])
        expected_keys = [
            "symbol", "last_price", "price_change", "price_change_percent",
            "weighted_average_price", "open_price", "high_price", "low_price",
            "bid_price", "ask_price", "base_volume", "quote_volume", "trade_count",
            "close_time", "source", "scraped_at",
        ]
        for row in rows:
            self.assertEqual(list(row.keys()), expected_keys)
            self.assertEqual(row["source"], "Binance")
            self.assertRegex(row["scraped_at"], r"^2026-12-16T.*\+00:00$")
            for field in expected_keys:
                if field in ("trade_count", "close_time"):
                    self.assertIsInstance(row[field], int)
                else:
                    self.assertIsInstance(row[field], str)
            self.assertGreater(row["close_time"], 1_700_000_000_000)
            self.assertGreater(float(row["last_price"]), 0)
            self.assertGreater(float(row["quote_volume"]), 0)
            self.assertLess(float(row["price_change_percent"]), 0)

        btc = rows[0]
        self.assertEqual(btc["last_price"], "43392.61000000")
        self.assertEqual(btc["price_change_percent"], "-4.156")
        self.assertEqual(btc["trade_count"], 5669023)
        self.assertEqual(btc["close_time"], 1797447429012)

    def test_example_input_keys(self):
        payload = json.loads((SKILL_DIR / "examples" / "input-btc.json").read_text(encoding="utf-8"))
        self.assertEqual(payload, {"symbol": "BTCUSDT", "maxResults": 3})

    def test_llms_and_readme_links(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        for text in (readme, llms):
            self.assertIn(ACTOR_URL, text)
            self.assertIn("skills/binance-spot-tickers/SKILL.md", text)
        self.assertIn("npx skills add benthepythondev00/binance-market-data-scraper-skill", readme)
        self.assertIn("benthepythondev", llms)
        self.assertIn("maxResults", llms)
        self.assertIn("0.002", llms)


if __name__ == "__main__":
    unittest.main()
