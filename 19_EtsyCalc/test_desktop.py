#!/usr/bin/env python3
"""Test suite for Etsy Shop Profit Calculator (v1.0) — run from
19_EtsyCalc/:
    python3 test_desktop.py
Exit 0 = all pass. No network, no GUI. Regenerates samples first.

The $25 hand-check (BUILD_REPORT) is asserted line by line:
  price $25, materials $5, labor 1h @ $4, actual shipping $3.50,
  shipping charged $0, no Offsite Ads, target margin 40%:
  listing $0.20, transaction 6.5% x $25 = $1.625 -> $1.63,
  processing 3% x $25 + $0.25 = $1.00, total fees $2.83,
  costs $12.50, net profit $9.67, margin 38.68%,
  breakeven $14.31, suggested price for 40% margin $25.65.
"""

import csv
import json
import os
import re
import subprocess
import sys
import tempfile
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import etsy_calc  # noqa: E402
from etsy_calc import (  # noqa: E402
    batch_calculate, breakeven_price, calculate, compare_prices,
    fee_lines, load_scenarios, money, normalize_inputs, parse_money,
    parse_sample, read_batch_csv, render_result, render_sample,
    save_scenarios, suggested_price, validate_key, write_batch_csv)

ROOT = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(ROOT, "samples")

PASSED = 0
FAILED = 0


def check(name, condition, detail=""):
    global PASSED, FAILED
    if condition:
        PASSED += 1
        print(f"  PASS {name}")
    else:
        FAILED += 1
        print(f"  FAIL {name} {detail}")


def read(name):
    with open(os.path.join(SAMPLES, name), encoding="utf-8") as fh:
        return fh.read()


def inputs(**overrides):
    """The $25 hand-check item."""
    base = {"name": "Hand-check item", "price": Decimal("25"),
            "shipping_charged": Decimal("0"),
            "materials": Decimal("5"), "labor_hours": Decimal("1"),
            "labor_rate": Decimal("4"),
            "shipping_cost": Decimal("3.50"),
            "offsite_ads": "none", "target_margin": Decimal("40")}
    base.update(overrides)
    return base


def main():
    subprocess.run([sys.executable, "tests/make_samples.py"],
                   cwd=ROOT, check=True)

    print("== parse_money / parse_percent ==")
    check("plain number", parse_money("25") == Decimal("25"))
    check("dollar + commas", parse_money("$1,234.56")
          == Decimal("1234.56"))
    check("empty -> 0", parse_money("") == Decimal("0"))
    check("whitespace", parse_money("  12.5 ") == Decimal("12.5"))
    check("Decimal passthrough",
          parse_money(Decimal("3.25")) == Decimal("3.25"))
    try:
        parse_money("abc")
        check("non-number raises", False)
    except ValueError:
        check("non-number raises", True)
    try:
        parse_money("-5")
        check("negative raises", False)
    except ValueError:
        check("negative raises", True)
    try:
        parse_money("12.5", "x")
        check("12.5 parses", True)
    except ValueError:
        check("12.5 parses", False)
    from etsy_calc import parse_percent
    check("percent 40", parse_percent("40") == Decimal("40"))
    check("percent with % sign", parse_percent("40%") == Decimal("40"))
    try:
        parse_percent("150")
        check("percent >100 raises", False)
    except ValueError:
        check("percent >100 raises", True)

    print("== fee lines on the $25 hand-check ==")
    fees = fee_lines(inputs())
    check("revenue $25.00", fees["revenue"] == Decimal("25.00"))
    check("listing fee $0.20",
          fees["listing_fee"] == Decimal("0.20"))
    check("transaction fee $1.63 (1.625 half-up)",
          fees["transaction_fee"] == Decimal("1.63"))
    check("processing fee $1.00 (0.75 + 0.25)",
          fees["processing_fee"] == Decimal("1.00"))
    check("offsite ads $0 when off",
          fees["offsite_ads_fee"] == Decimal("0.00"))

    print("== full calculation on the $25 hand-check ==")
    result = calculate(inputs())
    check("total fees $2.83",
          result["total_fees"] == Decimal("2.83"))
    check("labor cost $4.00",
          result["labor_cost"] == Decimal("4.00"))
    check("total costs $12.50",
          result["total_costs"] == Decimal("12.50"))
    check("net profit $9.67",
          result["net_profit"] == Decimal("9.67"))
    check("margin 38.68%",
          result["margin_pct"] == Decimal("38.68"))
    check("breakeven $14.31",
          result["breakeven_price"] == Decimal("14.31"))
    check("suggested price $25.65 at 40% margin",
          result["suggested_price"] == Decimal("25.65"))

    print("== breakeven / suggested price guarantees ==")
    be = breakeven_price(inputs())
    check("profit at breakeven >= 0",
          calculate(inputs(price=be))["net_profit"] >= 0)
    check("profit 1 cent below breakeven < 0",
          calculate(inputs(price=be - Decimal("0.01")))
          ["net_profit"] < 0)
    sp = suggested_price(inputs())
    check("margin at suggested price >= 40%",
          calculate(inputs(price=sp))["margin_pct"] >= Decimal("40"))
    check("margin 1 cent below suggested < 40%",
          calculate(inputs(price=sp - Decimal("0.01")))
          ["margin_pct"] < Decimal("40"))
    check("suggested price None when target unreachable",
          suggested_price(inputs(), Decimal("95")) is None)
    check("suggested price None at 100% target",
          suggested_price(inputs(), Decimal("100")) is None)
    check("suggested price works at 0% target (== breakeven)",
          suggested_price(inputs(), Decimal("0"))
          == breakeven_price(inputs()))

    print("== shipping charged is in the fee base ==")
    result = calculate(inputs(price=Decimal("20"),
                              shipping_charged=Decimal("5")))
    check("revenue $25 with $5 shipping charged",
          result["revenue"] == Decimal("25.00"))
    check("transaction fee on price+shipping $1.63",
          result["transaction_fee"] == Decimal("1.63"))
    check("processing fee on price+shipping $1.00",
          result["processing_fee"] == Decimal("1.00"))

    print("== Offsite Ads rates ==")
    result = calculate(inputs(offsite_ads="12"))
    check("12% ads fee $3.00",
          result["offsite_ads_fee"] == Decimal("3.00"))
    check("total fees $5.83 with 12% ads",
          result["total_fees"] == Decimal("5.83"))
    check("net profit $6.67 with 12% ads",
          result["net_profit"] == Decimal("6.67"))
    result = calculate(inputs(offsite_ads="15"))
    check("15% ads fee $3.75",
          result["offsite_ads_fee"] == Decimal("3.75"))
    check("net profit $5.92 with 15% ads",
          result["net_profit"] == Decimal("5.92"))

    print("== rounding (half-up) ==")
    check("money(2.675) -> 2.68", money(Decimal("2.675"))
          == Decimal("2.68"))
    check("money(0.005) -> 0.01", money(Decimal("0.005"))
          == Decimal("0.01"))
    check("money(1.004) -> 1.00", money(Decimal("1.004"))
          == Decimal("1.00"))
    # 6.5% of $10.07 = 0.65455 -> $0.65
    result = calculate(inputs(price=Decimal("10.07"),
                              materials=Decimal("0"),
                              labor_hours=Decimal("0"),
                              labor_rate=Decimal("0"),
                              shipping_cost=Decimal("0")))
    check("transaction fee $0.65 on $10.07",
          result["transaction_fee"] == Decimal("0.65"))

    print("== margin edge cases ==")
    result = calculate(inputs(price=Decimal("0")))
    check("zero revenue -> margin None",
          result["margin_pct"] is None)
    check("zero revenue -> net is negative costs",
          result["net_profit"] == Decimal("-12.95"))
    result = calculate(inputs(price=Decimal("10")))
    check("loss-making item: negative margin",
          result["margin_pct"] < 0)
    check("loss-making item: net -$3.90",
          result["net_profit"] == Decimal("-3.90"),
          f"got {result['net_profit']}")
    result = calculate(inputs(price=Decimal("14.31")))
    check("breakeven price -> net $0.00",
          result["net_profit"] == Decimal("0.00"))
    check("breakeven price -> margin 0.00%",
          result["margin_pct"] == Decimal("0.00"))

    print("== labor math ==")
    check("0.5h x $12 = $6.00",
          calculate(inputs(labor_hours=Decimal("0.5"),
                           labor_rate=Decimal("12")))
          ["labor_cost"] == Decimal("6.00"))
    check("0 hours -> $0 labor",
          calculate(inputs(labor_hours=Decimal("0")))
          ["labor_cost"] == Decimal("0.00"))

    print("== samples ==")
    good = parse_sample(read("sample_good.txt"))
    check("good sample name", good["name"] == "Handmade Ceramic Mug")
    check("good sample labor 0.5h", good["labor_hours"]
          == Decimal("0.5"))
    result = calculate(good)
    check("good sample profit $12.39",
          result["net_profit"] == Decimal("12.39"),
          f"got {result['net_profit']}")
    check("good sample margin 41.31%",
          result["margin_pct"] == Decimal("41.31"))
    check("good sample breakeven $16.30",
          result["breakeven_price"] == Decimal("16.30"))
    check("good sample suggested $29.22 at 40%",
          result["suggested_price"] == Decimal("29.22"))
    bad = parse_sample(read("sample_bad.txt"))
    result = calculate(bad)
    check("bad sample profit -$10.03",
          result["net_profit"] == Decimal("-10.03"),
          f"got {result['net_profit']}")
    check("bad sample margin -83.58%",
          result["margin_pct"] == Decimal("-83.58"))
    check("bad sample breakeven $24.77",
          result["breakeven_price"] == Decimal("24.77"),
          f"got {result['breakeven_price']}")
    check("parse/render round-trip",
          parse_sample(render_sample(good)) == good)
    check("parse/render round-trip (bad)",
          parse_sample(render_sample(bad)) == bad)
    text = render_result("Handmade Ceramic Mug", good, calculate(good))
    check("rendered result contains net profit $12.39",
          "$12.39" in text)
    check("rendered result contains margin 41.31%",
          "41.31%" in text)

    print("== compare 3 prices ==")
    rows = compare_prices(inputs(), [Decimal("20"), Decimal("25"),
                                     Decimal("30")])
    check("compare returns 3 rows", len(rows) == 3)
    check("compare row 1 price $20.00",
          rows[0]["price"] == Decimal("20.00"))
    check("compare row 1 net $5.15",
          rows[0]["net_profit"] == Decimal("5.15"),
          f"got {rows[0]['net_profit']}")
    check("compare row 2 matches single calc $9.67",
          rows[1]["net_profit"] == Decimal("9.67"))
    check("compare row 3 net $14.20",
          rows[2]["net_profit"] == Decimal("14.20"),
          f"got {rows[2]['net_profit']}")
    check("compare profits rise with price",
          rows[0]["net_profit"] < rows[1]["net_profit"]
          < rows[2]["net_profit"])
    check("compare margins rise with price",
          rows[0]["margin_pct"] < rows[1]["margin_pct"]
          < rows[2]["margin_pct"])

    print("== batch CSV ==")
    with tempfile.TemporaryDirectory() as tmp:
        in_path = os.path.join(tmp, "in.csv")
        out_path = os.path.join(tmp, "out.csv")
        with open(in_path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=[
                "name", "price", "shipping_charged", "materials",
                "labor_hours", "labor_rate", "shipping_cost",
                "offsite_ads", "target_margin"])
            writer.writeheader()
            writer.writerow({"name": "Mug", "price": "29.99",
                             "shipping_charged": "0",
                             "materials": "4.50", "labor_hours": "0.5",
                             "labor_rate": "12", "shipping_cost": "3.80",
                             "offsite_ads": "none",
                             "target_margin": "40"})
            writer.writerow({"name": "Keychain", "price": "12",
                             "shipping_charged": "0", "materials": "5",
                             "labor_hours": "1", "labor_rate": "10",
                             "shipping_cost": "4", "offsite_ads": "12",
                             "target_margin": "40"})
            writer.writerow({"name": "Broken", "price": "abc",
                             "shipping_charged": "0", "materials": "1",
                             "labor_hours": "0", "labor_rate": "0",
                             "shipping_cost": "0", "offsite_ads": "none",
                             "target_margin": "40"})
        rows = read_batch_csv(in_path)
        check("batch reads 3 rows", len(rows) == 3)
        out = batch_calculate(rows)
        check("batch returns 3 rows", len(out) == 3)
        check("batch row 1 net $12.39",
              out[0]["net_profit"] == "12.39",
              f"got {out[0]['net_profit']}")
        check("batch row 2 net -$10.03",
              out[1]["net_profit"] == "-10.03")
        check("batch row 3 has an error",
              out[2]["error"] != "" and out[2]["net_profit"] == "")
        write_batch_csv(out_path, out)
        back = read_batch_csv(out_path)
        check("batch CSV round-trip keeps 3 rows", len(back) == 3)
        check("batch CSV round-trip keeps net $12.39",
              back[0]["net_profit"] == "12.39")
        check("batch output has all columns",
              all(col in back[0] for col in
                  ("name", "net_profit", "margin_pct",
                   "breakeven_price", "suggested_price", "error")))
        empty = batch_calculate([])
        check("batch of 0 rows -> 0 rows", empty == [])

    print("== scenarios ==")
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "scenarios.json")
        check("missing file -> empty list",
              load_scenarios(path) == [])
        save_scenarios(path, [{"name": "Mug",
                               "inputs": normalize_inputs(
                                   {"name": "Mug", "price": "29.99",
                                    "materials": "4.50"})},
                              {"name": "Bad",
                               "inputs": normalize_inputs(
                                   {"name": "Bad", "price": "12",
                                    "offsite_ads": "12"})}]
                       )
        loaded = load_scenarios(path)
        check("round-trip keeps 2 scenarios", len(loaded) == 2)
        check("round-trip keeps price $29.99",
              loaded[0]["inputs"]["price"] == Decimal("29.99"))
        check("round-trip keeps ads 12",
              loaded[1]["inputs"]["offsite_ads"] == "12")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("{not json")
        check("corrupt file -> empty list, no crash",
              load_scenarios(path) == [])
        with open(path, "w", encoding="utf-8") as fh:
            json.dump([{"name": "Bad row",
                        "inputs": {"price": "xyz"}}], fh)
        check("bad scenario row skipped, list empty",
              load_scenarios(path) == [])

    print("== input validation ==")
    try:
        normalize_inputs({"price": "-5"})
        check("negative price rejected", False)
    except ValueError:
        check("negative price rejected", True)
    try:
        normalize_inputs({"offsite_ads": "20"})
        check("bad ads rate rejected", False)
    except ValueError:
        check("bad ads rate rejected", True)
    check("ads '0' normalizes to none",
          normalize_inputs({"offsite_ads": "0"})["offsite_ads"]
          == "none")
    check("ads '12%' normalizes to 12",
          normalize_inputs({"offsite_ads": "12%"})["offsite_ads"]
          == "12")

    print("== licence key format ==")
    check("test key ETSYCALC-00000000 valid",
          validate_key("ETSYCALC-00000000"))
    check("lowercase key accepted",
          validate_key("etsycalc-00000000"))
    check("key with whitespace accepted",
          validate_key("  ETSYCALC-00000000  "))
    check("wrong prefix rejected",
          not validate_key("AMAZONQA-00000000"))
    check("bad checksum rejected",
          not validate_key("ETSYCALC-00000001"))
    check("short key rejected", not validate_key("ETSYCALC-0000000"))
    check("non-hex rejected", not validate_key("ETSYCALC-0000000G"))
    check("empty key rejected", not validate_key(""))
    check("ETSYCALC-0000000F rejected (digit sum 15)",
          not validate_key("ETSYCALC-0000000F"))
    check("ETSYCALC-12345678 rejected (digit sum 36, mod 16 = 4)",
          not validate_key("ETSYCALC-12345678"))
    # 1+2+3+4+5+6+7+8 = 36, 36 % 16 = 4 -> invalid; find a valid one:
    # A(10)+B(11)+C(12)+D(13)+E(14)+F(15)+0+0 = 75, 75 % 16 = 11.
    # 1+1+1+1+1+1+1+9 = 16 -> valid.
    check("ETSYCALC-11111119 valid (digit sum 16)",
          validate_key("ETSYCALC-11111119"))

    print(f"\n{PASSED} passed, {FAILED} failed")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
