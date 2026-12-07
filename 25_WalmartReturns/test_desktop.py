#!/usr/bin/env python3
"""Test suite for Returns Watcher for Walmart (v1.0) — run from
25_WalmartReturns/:
    python3 test_desktop.py
Exit 0 = all pass. No network, no GUI. Regenerates samples first.

Hand-checks asserted line by line (today = 2026-12-07, window
2026-10-09..2026-12-07, recent 30d from 2026-11-08):
  SKU sold 100, seller-fault 7  -> 7.00% RED (new, ref 6%).
  SKU sold 100, seller-fault 5  -> 5.00% OK.
  SKU sold 100, seller-fault 6  -> 6.00% exactly -> OK (only
      ABOVE the reference is RED).
  Resold SKU sold 100, seller-fault 8 -> 8.00% OK (ref 9%);
      seller-fault 10 -> 10.00% RED.
  SKU with returns but no sales -> rate None, flag UNKNOWN.
  Trend: recent 2/30 (6.67%) vs prior 0/30 (0%) -> rising,
      overall 3.33% -> YELLOW. Recent 1/30 vs prior 1/30 ->
      not rising.
  A return dated 2026-09-15 (61 days before today) is outside
      the window and ignored.
"""

import csv
import os
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import returns_watch as rw  # noqa: E402
from returns_watch import (  # noqa: E402
    classify_reason, compute_sku_stats, detect_columns,
    flag_text, load_data, parse_date, parse_money,
    read_orders_csv, read_returns_csv, render_action_report,
    save_data, suggestion_for, validate_key, write_action_csv)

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


TODAY = date(2026, 12, 7)


def ret(sku, day, reason="Defective", qty=1, condition="new",
        item=""):
    return {"order_id": f"W{sku}-{day.isoformat()}-{qty}",
            "return_date": day, "sku": sku, "item_name": item,
            "quantity": qty, "amount": None, "reason": reason,
            "condition": condition,
            "fault": classify_reason(reason)}


def sale(sku, day, qty, item=""):
    return {"order_id": f"S{sku}-{day.isoformat()}-{qty}",
            "order_date": day, "sku": sku, "item_name": item,
            "quantity": qty}


def stats_for(returns, sales, **kw):
    return {s["sku"]: s for s in compute_sku_stats(
        returns, sales, TODAY, **kw)}


def main():
    subprocess.run([sys.executable, "tests/make_samples.py"],
                   cwd=ROOT, check=True)

    print("== parse_money / parse_date ==")
    check("plain number", parse_money("29.99") == Decimal("29.99"))
    check("dollar + commas",
          parse_money("$1,234.56") == Decimal("1234.56"))
    check("empty -> 0", parse_money("") == Decimal("0"))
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
    check("ISO date", parse_date("2026-12-01") == date(2026, 12, 1))
    check("US date", parse_date("12/01/2026") == date(2026, 12, 1))
    check("slashed ISO", parse_date("2026/12/01")
          == date(2026, 12, 1))
    try:
        parse_date("not a date")
        check("garbage date raises", False)
    except ValueError:
        check("garbage date raises", True)

    print("== reason classification ==")
    check("damaged -> seller",
          classify_reason("Item arrived damaged") == "seller")
    check("defective -> seller",
          classify_reason("Defective") == "seller")
    check("wrong item -> seller",
          classify_reason("Wrong item sent") == "seller")
    check("not as described -> seller",
          classify_reason("Not as described") == "seller")
    check("missing parts -> seller",
          classify_reason("Missing parts") == "seller")
    check("changed mind -> buyer",
          classify_reason("Changed mind") == "buyer")
    check("ordered wrong -> buyer",
          classify_reason("Ordered the wrong item") == "buyer")
    check("better price -> buyer",
          classify_reason("Found a better price") == "buyer")
    check("arrived late -> other",
          classify_reason("Arrived late") == "other")
    check("empty reason -> unclassified",
          classify_reason("") == "unclassified")
    check("unknown reason -> unclassified",
          classify_reason("Something weird") == "unclassified")
    check("case-insensitive match",
          classify_reason("ITEM ARRIVED DAMAGED") == "seller")

    print("== rate hand-checks (sold 100) ==")
    by = stats_for(
        [ret("A", date(2026, 11, 20), qty=7)],
        [sale("A", date(2026, 11, 20), 100)])
    check("7/100 -> 7.00%", by["A"]["rate_seller"]
          == Decimal("0.07"), f"got {by['A']['rate_seller']}")
    check("7/100 new -> RED", by["A"]["flag"] == "RED")
    by = stats_for(
        [ret("B", date(2026, 11, 20), qty=5)],
        [sale("B", date(2026, 11, 20), 100)])
    check("5/100 -> 5.00%", by["B"]["rate_seller"]
          == Decimal("0.05"))
    check("5/100 new -> OK", by["B"]["flag"] == "OK")
    by = stats_for(
        [ret("C", date(2026, 11, 20), qty=6)],
        [sale("C", date(2026, 11, 20), 100)])
    check("6/100 exactly at reference -> OK (not RED)",
          by["C"]["flag"] == "OK",
          f"got {by['C']['flag']}")
    check("6/100 rate is 6.00%", by["C"]["rate_seller"]
          == Decimal("0.06"))

    print("== resold reference is 9% ==")
    by = stats_for(
        [ret("D", date(2026, 11, 20), qty=8, condition="resold")],
        [sale("D", date(2026, 11, 20), 100)],
        condition_overrides={"D": "resold"})
    check("8/100 resold -> 8.00% OK", by["D"]["flag"] == "OK")
    by = stats_for(
        [ret("E", date(2026, 11, 20), qty=10, condition="resold")],
        [sale("E", date(2026, 11, 20), 100)],
        condition_overrides={"E": "resold"})
    check("10/100 resold -> RED", by["E"]["flag"] == "RED")

    print("== unknown rate without sales ==")
    by = stats_for([ret("F", date(2026, 11, 20), qty=3)], [])
    check("no sales -> rate None", by["F"]["rate_seller"] is None)
    check("no sales -> flag UNKNOWN", by["F"]["flag"] == "UNKNOWN")
    check("no sales -> sold None", by["F"]["sold"] is None)

    print("== 60-day window ==")
    by = stats_for(
        [ret("G", date(2026, 9, 15), qty=9),
         ret("G", date(2026, 11, 20), qty=1)],
        [sale("G", date(2026, 11, 20), 100)])
    check("return 61 days old is ignored (1 seller return)",
          by["G"]["returns_seller"] == 1,
          f"got {by['G']['returns_seller']}")
    check("window edge 2026-10-09 is inside",
          stats_for(
              [ret("H", date(2026, 10, 9), qty=2)],
              [sale("H", date(2026, 10, 9), 100)])
          ["H"]["returns_seller"] == 2)
    check("2026-10-08 is outside (no stats row at all)",
          "I" not in stats_for(
              [ret("I", date(2026, 10, 8), qty=2)],
              [sale("I", date(2026, 10, 8), 100)]))

    print("== trend rising ==")
    by = stats_for(
        [ret("J", date(2026, 11, 20), qty=2)],
        [sale("J", date(2026, 11, 20), 30),
         sale("J", date(2026, 10, 20), 30)])
    check("recent 6.67% vs prior 0% -> rising",
          by["J"]["rising"] is True)
    check("overall 3.33% but rising -> YELLOW",
          by["J"]["flag"] == "YELLOW")
    check("recent rate 2/30",
          by["J"]["rate_recent"] == Decimal(2) / Decimal(30))
    check("prior rate 0/30",
          by["J"]["rate_prior"] == Decimal("0"))
    by = stats_for(
        [ret("K", date(2026, 11, 20), qty=1),
         ret("K", date(2026, 10, 20), qty=1)],
        [sale("K", date(2026, 11, 20), 30),
         sale("K", date(2026, 10, 20), 30)])
    check("flat 3.33% vs 3.33% -> not rising",
          by["K"]["rising"] is False)
    check("flat -> OK", by["K"]["flag"] == "OK")
    by = stats_for(
        [ret("L", date(2026, 11, 20), qty=3),
         ret("L", date(2026, 10, 20), qty=1)],
        [sale("L", date(2026, 11, 20), 30),
         sale("L", date(2026, 10, 20), 30)])
    check("10% vs 3.33% is 3x but overall 6.67% -> RED first",
          by["L"]["flag"] == "RED")
    check("rising still True", by["L"]["rising"] is True)

    print("== buyer/other/unclassified do not count as seller ==")
    by = stats_for(
        [ret("M", date(2026, 11, 20), "Changed mind", qty=5),
         ret("M", date(2026, 11, 20), "Arrived late", qty=2),
         ret("M", date(2026, 11, 20), "Something weird", qty=1),
         ret("M", date(2026, 11, 20), "Defective", qty=1)],
        [sale("M", date(2026, 11, 20), 100)])
    check("seller count is 1", by["M"]["returns_seller"] == 1)
    check("buyer count is 5", by["M"]["returns_buyer"] == 5)
    check("other count is 2", by["M"]["returns_other"] == 2)
    check("unclassified count is 1",
          by["M"]["returns_unclassified"] == 1)
    check("total returns is 9", by["M"]["returns_total"] == 9)
    check("seller rate 1% -> OK", by["M"]["flag"] == "OK")

    print("== manual units sold ==")
    by = stats_for([ret("N", date(2026, 11, 20), qty=4)], [],
                   manual_sold={"N": 50})
    check("manual 50 sold -> rate 8.00%",
          by["N"]["rate_seller"] == Decimal("0.08"))
    check("manual 50 sold -> RED (new)", by["N"]["flag"] == "RED")
    check("manual sold -> trend unknown",
          by["N"]["rate_recent"] is None
          and by["N"]["rate_prior"] is None)
    by = stats_for([ret("N", date(2026, 11, 20), qty=4)],
                   [sale("N", date(2026, 11, 20), 200)],
                   manual_sold={"N": 50})
    check("Orders report wins over manual units",
          by["N"]["sold"] == 200)

    print("== flag text never promises a safe threshold ==")
    by = stats_for(
        [ret("O", date(2026, 11, 20), qty=7)],
        [sale("O", date(2026, 11, 20), 100)])
    text = flag_text(by["O"])
    check("RED text names the account-level reference",
          "account-level" in text)
    check("RED text says Walmart has not published a threshold",
          "has not published" in text)
    check("RED text has no 'safe threshold' promise",
          "safe threshold" not in text.lower()
          and "safe limit" not in text.lower())
    by = stats_for([ret("P", date(2026, 11, 20), qty=3)], [])
    check("UNKNOWN text asks for sales data",
          "Orders report" in flag_text(by["P"]))

    print("== fix suggestions ==")
    check("damaged -> padding",
          "padding" in suggestion_for("Item arrived damaged"))
    check("wrong item -> pick/pack",
          "pick/pack" in suggestion_for("Wrong item sent"))
    check("not as described -> photos",
          "photos" in suggestion_for("Not as described"))
    check("missing parts -> checklist",
          "checklist" in suggestion_for("Missing parts"))

    print("== column auto-detection ==")
    headers = ["Order ID", "Return Date", "SKU", "Item Name",
               "Return Reason", "Condition"]
    mapping, missing = detect_columns(headers, (
        "order_id", "return_date", "sku", "amount"))
    check("Order ID detected",
          mapping.get("order_id") == "Order ID")
    check("amount missing (not invented)",
          "amount" in missing and "amount" not in mapping)
    headers2 = ["order_id", "return-date", "sku", "refund-amount"]
    mapping, missing = detect_columns(headers2, (
        "order_id", "return_date", "amount"))
    check("dashed headers detected",
          mapping.get("return_date") == "return-date"
          and mapping.get("amount") == "refund-amount")

    print("== sample CSV import ==")
    returns, errors, missing = read_returns_csv(
        os.path.join(SAMPLES, "sample_returns.csv"))
    check("returns file reads 32 rows", len(returns) == 32,
          f"got {len(returns)}")
    check("returns file has no errors", errors == [], str(errors))
    check("returns file missing nothing required", missing == [])
    check("condition Resold parsed",
          any(r["sku"] == "WM2004" and r["condition"] == "resold"
              for r in returns))
    orders, errors, missing = read_orders_csv(
        os.path.join(SAMPLES, "sample_orders.csv"))
    check("orders file reads 12 rows", len(orders) == 12,
          f"got {len(orders)}")
    check("orders file has no errors", errors == [], str(errors))

    print("== sample stats end-to-end ==")
    by = stats_for(returns, orders)
    check("7 SKUs in stats", len(by) == 7, f"got {len(by)}")
    check("WM1001 2.00% OK", by["WM1001"]["rate_seller"]
          == Decimal("0.02") and by["WM1001"]["flag"] == "OK")
    check("WM1001 total returns 6 (old one excluded)",
          by["WM1001"]["returns_total"] == 6)
    check("WM1002 1.67% OK, 1 unclassified",
          by["WM1002"]["flag"] == "OK"
          and by["WM1002"]["returns_unclassified"] == 1)
    check("WM2001 9.00% RED",
          by["WM2001"]["rate_seller"] == Decimal("0.09")
          and by["WM2001"]["flag"] == "RED")
    check("WM2002 YELLOW (rising)",
          by["WM2002"]["flag"] == "YELLOW"
          and by["WM2002"]["rising"] is True)
    check("WM2003 UNKNOWN (no sales)",
          by["WM2003"]["flag"] == "UNKNOWN")
    check("WM2004 resold 8.00% OK",
          by["WM2004"]["rate_seller"] == Decimal("0.08")
          and by["WM2004"]["flag"] == "OK")
    check("WM2006 resold 10.00% RED",
          by["WM2006"]["rate_seller"] == Decimal("0.10")
          and by["WM2006"]["flag"] == "RED")
    ordered = [s["sku"] for s in compute_sku_stats(
        returns, orders, TODAY)]
    check("risk order: WM2006, WM2001, WM2002, WM2003 first",
          ordered[:4] == ["WM2006", "WM2001", "WM2002", "WM2003"],
          f"got {ordered}")

    print("== action report + CSV export ==")
    stats = compute_sku_stats(returns, orders, TODAY)
    report = render_action_report(stats, TODAY)
    check("report flags 3 SKUs",
          "3 SKU(s) flagged" in report, report.splitlines()[2])
    check("report names WM2001", "WM2001" in report)
    check("report carries the threshold disclaimer",
          "has not published an item-level" in report)
    with tempfile.TemporaryDirectory() as tmp:
        out_path = os.path.join(tmp, "actions.csv")
        write_action_csv(out_path, stats)
        with open(out_path, newline="", encoding="utf-8") as fh:
            back = list(csv.DictReader(fh))
        check("action CSV has 7 rows", len(back) == 7)
        row = next(r for r in back if r["sku"] == "WM2001")
        check("WM2001 rate 9.00% in CSV",
              row["rate_seller"] == "9.00%")
        check("WM2001 flag RED in CSV", row["flag"] == "RED")
        check("WM2001 has a suggested fix",
              "packaging" in row["suggested_fix"].lower()
              or "padding" in row["suggested_fix"].lower())
        row = next(r for r in back if r["sku"] == "WM2003")
        check("WM2003 rate cell is empty (unknown, not 0%)",
              row["rate_seller"] == "")

    print("== CSV import errors are reported, not hidden ==")
    rows, errors, missing = read_returns_csv(
        os.path.join(SAMPLES, "sample_bad.csv"))
    check("1 good row survives", len(rows) == 1)
    check("2 bad rows reported", len(errors) == 2, str(errors))
    check("bad date row reported with line number",
          errors[0][0] == 3)
    with tempfile.TemporaryDirectory() as tmp:
        path2 = os.path.join(tmp, "noheader.csv")
        with open(path2, "w", newline="", encoding="utf-8") as fh:
            fh.write("foo,bar,baz\n1,2,3\n")
        rows, errors, missing = read_returns_csv(path2)
        check("missing order_id column reported",
              "order_id" in missing)
        check("no rows from a useless file", rows == [])

    print("== persistence round-trip ==")
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "data.json")
        data = load_data(path)
        check("missing file -> empty data",
              data["returns"] == [] and data["sales"] == [])
        save_data(path, {"returns": returns, "sales": orders,
                         "manual_sold": {"WM2003": 25},
                         "conditions": {"WM2004": "resold"},
                         "stores": ["Default store"],
                         "store": "Default store"})
        loaded = load_data(path)
        check("round-trip keeps 32 returns",
              len(loaded["returns"]) == 32)
        check("round-trip keeps 12 sales",
              len(loaded["sales"]) == 12)
        check("round-trip keeps manual units",
              loaded["manual_sold"] == {"WM2003": 25})
        check("round-trip keeps condition",
              loaded["conditions"] == {"WM2004": "resold"})
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("{not json")
        check("corrupt file -> empty data, no crash",
              load_data(path)["returns"] == [])
        with open(path, "w", encoding="utf-8") as fh:
            fh.write('{"returns": [{"order_id": "", '
                     '"return_date": "2026-12-01", "sku": "X"}], '
                     '"sales": []}')
        check("bad return row skipped, list empty",
              load_data(path)["returns"] == [])

    print("== licence key format ==")
    check("test key WALRET-00000000 valid",
          validate_key("WALRET-00000000"))
    check("lowercase key accepted",
          validate_key("walret-00000000"))
    check("key with whitespace accepted",
          validate_key("  WALRET-00000000  "))
    check("wrong prefix rejected",
          not validate_key("AMAZRET-00000000"))
    check("bad checksum rejected",
          not validate_key("WALRET-00000001"))
    check("short key rejected", not validate_key("WALRET-0000000"))
    check("non-hex rejected", not validate_key("WALRET-0000000G"))
    check("empty key rejected", not validate_key(""))
    check("WALRET-11111119 valid (digit sum 16)",
          validate_key("WALRET-11111119"))
    check("WALRET-0000000F rejected (digit sum 15)",
          not validate_key("WALRET-0000000F"))

    print(f"\n{PASSED} passed, {FAILED} failed")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
