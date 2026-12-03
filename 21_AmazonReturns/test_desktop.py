#!/usr/bin/env python3
"""Test suite for Amazon Returns Tracker (v1.0) — run from
21_AmazonReturns/:
    python3 test_desktop.py
Exit 0 = all pass. No network, no GUI. Regenerates samples first.

Hand-checks asserted line by line:
  RMA requested 2026-12-01, "today" 2026-12-03:
    label due 2026-12-08 (5 days left, OK), SAFE-T due
    2026-12-31 (28 days left). Label $7.33 < order $29.99 ->
    "Upload label", saving $22.66.
  RMA requested 2026-11-24, received 2026-11-29, today
    2026-12-03: label clock already done (status item_received),
    refund due 2026-12-03 (0 days left, DUE TODAY), SAFE-T due
    2026-12-24 (21 days left).
  $2.98 sticker, label $7.33 -> "Refund without return",
  saving $4.35.
"""

import csv
import os
import subprocess
import sys
import tempfile
from datetime import date
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import amazon_returns as ar  # noqa: E402
from amazon_returns import (  # noqa: E402
    breakeven_suggestion, clock_status, compute_clocks,
    detect_columns, due_soon_list, load_data, money,
    normalize_rma, parse_date, parse_money, read_report_csv,
    reason_by_sku, reconcile, render_reason_report, rma_overall_status,
    save_data, unreimbursed_total, validate_key, write_claim_csv)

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


def rma(**overrides):
    base = {"order_id": "111-2223334-5556667", "sku": "B07MUG1234",
            "item_name": "Handmade Ceramic Mug",
            "order_value": Decimal("29.99"),
            "request_date": date(2026, 12, 1),
            "received_date": None,
            "label_cost": Decimal("7.33"),
            "return_reason": "Item arrived damaged",
            "status": "awaiting_label"}
    base.update(overrides)
    return base


TODAY = date(2026, 12, 3)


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
        parse_date("01-12-2026")
        check("ambiguous DD-MM-YYYY rejected", False)
    except ValueError:
        check("ambiguous DD-MM-YYYY rejected", True)
    try:
        parse_date("not a date")
        check("garbage date raises", False)
    except ValueError:
        check("garbage date raises", True)

    print("== clock_status boundaries ==")
    check("None -> None", clock_status(None) is None)
    check("5 days -> OK", clock_status(5) == "OK")
    check("3 days -> OK", clock_status(3) == "OK")
    check("2 days -> DUE SOON", clock_status(2) == "DUE SOON")
    check("1 day -> DUE SOON", clock_status(1) == "DUE SOON")
    check("0 days -> DUE TODAY", clock_status(0) == "DUE TODAY")
    check("-1 day -> OVERDUE", clock_status(-1) == "OVERDUE")
    check("-30 days -> OVERDUE", clock_status(-30) == "OVERDUE")

    print("== label clock hand-check (request 12-01, today 12-03) ==")
    clocks = compute_clocks(rma(), TODAY)
    check("label due 2026-12-08",
          clocks["label_due"] == date(2026, 12, 8))
    check("label 5 days left", clocks["label_days_left"] == 5)
    check("label status OK", clocks["label_status"] == "OK")
    check("no refund clock yet", clocks["refund_due"] is None)
    check("refund status None", clocks["refund_status"] is None)
    check("SAFE-T due 2026-12-31",
          clocks["safet_due"] == date(2026, 12, 31))
    check("SAFE-T 28 days left", clocks["safet_days_left"] == 28)
    check("SAFE-T status OK", clocks["safet_status"] == "OK")

    print("== label clock boundaries ==")
    # Requested 7 days ago exactly: due today.
    clocks = compute_clocks(rma(request_date=date(2026, 11, 26)),
                            TODAY)
    check("requested 7 days ago -> 0 days left",
          clocks["label_days_left"] == 0)
    check("requested 7 days ago -> DUE TODAY",
          clocks["label_status"] == "DUE TODAY")
    # Requested 8 days ago: overdue by 1.
    clocks = compute_clocks(rma(request_date=date(2026, 11, 25)),
                            TODAY)
    check("requested 8 days ago -> -1 day",
          clocks["label_days_left"] == -1)
    check("requested 8 days ago -> OVERDUE",
          clocks["label_status"] == "OVERDUE")
    # Requested 5 days ago: 2 days left -> DUE SOON.
    clocks = compute_clocks(rma(request_date=date(2026, 11, 28)),
                            TODAY)
    check("requested 5 days ago -> 2 days left",
          clocks["label_days_left"] == 2)
    check("requested 5 days ago -> DUE SOON",
          clocks["label_status"] == "DUE SOON")
    # Calendar days: request Friday 2026-11-27, today Thu 12-03.
    # Deadline Fri 12-04 — the weekend does NOT extend it.
    clocks = compute_clocks(rma(request_date=date(2026, 11, 27)),
                            TODAY)
    check("Friday request -> deadline next Friday 12-04",
          clocks["label_due"] == date(2026, 12, 4))
    check("Friday request -> 1 day left (weekend counted)",
          clocks["label_days_left"] == 1)

    print("== refund clock hand-check (received 11-29, today 12-03) ==")
    clocks = compute_clocks(rma(
        request_date=date(2026, 11, 24),
        received_date=date(2026, 11, 29),
        status="item_received"), TODAY)
    check("label clock off once received",
          clocks["label_days_left"] is None)
    check("refund due 2026-12-03",
          clocks["refund_due"] == date(2026, 12, 3))
    check("refund 0 days left", clocks["refund_days_left"] == 0)
    check("refund DUE TODAY", clocks["refund_status"] == "DUE TODAY")
    check("SAFE-T due 2026-12-24",
          clocks["safet_due"] == date(2026, 12, 24))
    check("SAFE-T 21 days left", clocks["safet_days_left"] == 21)
    # Received 5 days ago: refund overdue by 1.
    clocks = compute_clocks(rma(
        request_date=date(2026, 11, 24),
        received_date=date(2026, 11, 28),
        status="item_received"), TODAY)
    check("received 5 days ago -> refund -1",
          clocks["refund_days_left"] == -1)
    check("received 5 days ago -> refund OVERDUE",
          clocks["refund_status"] == "OVERDUE")
    # Label uploaded but not yet received: label clock off,
    # refund clock not started, SAFE-T still running.
    clocks = compute_clocks(rma(status="label_uploaded"), TODAY)
    check("label uploaded -> label clock off",
          clocks["label_days_left"] is None)
    check("label uploaded -> no refund clock yet",
          clocks["refund_due"] is None)
    check("label uploaded -> SAFE-T still running",
          clocks["safet_days_left"] == 28)
    # Closed RMA: all clocks off.
    clocks = compute_clocks(rma(status="refunded",
                                received_date=date(2026, 11, 29)),
                            TODAY)
    check("refunded -> all clocks off",
          clocks["label_days_left"] is None
          and clocks["refund_days_left"] is None
          and clocks["safet_days_left"] is None)

    print("== breakeven suggestion ==")
    suggestion, saving = breakeven_suggestion(rma())
    check("$29.99 item, $7.33 label -> Upload label",
          suggestion == "Upload label")
    check("saving $22.66", saving == Decimal("22.66"),
          f"got {saving}")
    suggestion, saving = breakeven_suggestion(rma(
        order_value=Decimal("2.98")))
    check("$2.98 sticker, $7.33 label -> Refund without return",
          suggestion == "Refund without return")
    check("saving $4.35", saving == Decimal("4.35"),
          f"got {saving}")
    suggestion, saving = breakeven_suggestion(rma(
        order_value=Decimal("7.33")))
    check("label == value -> Refund without return",
          suggestion == "Refund without return")
    check("tie saving $0.00", saving == Decimal("0.00"))
    suggestion, saving = breakeven_suggestion(rma(
        order_value=Decimal("7.34")))
    check("$7.34 item, $7.33 label -> Upload label",
          suggestion == "Upload label")
    check("1-cent margin saving $0.01", saving == Decimal("0.01"))

    print("== overall status ==")
    check("healthy RMA -> Awaiting label",
          rma_overall_status(rma(), TODAY) == "Awaiting label")
    check("overdue RMA -> OVERDUE",
          rma_overall_status(
              rma(request_date=date(2026, 11, 25)), TODAY)
          == "OVERDUE")
    check("due-soon RMA -> DUE SOON",
          rma_overall_status(
              rma(request_date=date(2026, 11, 28)), TODAY)
          == "DUE SOON")
    check("due-today RMA -> DUE TODAY",
          rma_overall_status(
              rma(request_date=date(2026, 11, 26)), TODAY)
          == "DUE TODAY")
    check("refunded RMA -> Refunded",
          rma_overall_status(rma(status="refunded",
                                 received_date=date(2026, 11, 29)),
                             TODAY) == "Refunded")

    print("== due-soon list ==")
    items = [
        rma(order_id="A-1", request_date=date(2026, 12, 1)),
        rma(order_id="A-2", request_date=date(2026, 11, 28)),
        rma(order_id="A-3", request_date=date(2026, 11, 25)),
        rma(order_id="A-4", request_date=date(2026, 11, 20),
            status="refunded", received_date=date(2026, 11, 25)),
    ]
    due = due_soon_list(items, TODAY)
    check("due-soon list has 2 (A-2, A-3)",
          [d["rma"]["order_id"] for d in due] == ["A-3", "A-2"],
          f"got {[d['rma']['order_id'] for d in due]}")
    check("soonest is the overdue one",
          due[0]["days_left"] == -1 and due[0]["clock"] == "Label")
    check("refunded RMA excluded from due-soon",
          all(d["rma"]["order_id"] != "A-4" for d in due))
    check("empty list when nothing due",
          due_soon_list([rma()], TODAY) == [])

    print("== RMA validation ==")
    try:
        normalize_rma({"order_id": "", "request_date": "2026-12-01"})
        check("empty order_id rejected", False)
    except ValueError:
        check("empty order_id rejected", True)
    try:
        normalize_rma({"order_id": "X", "request_date": "bogus"})
        check("bad request date rejected", False)
    except ValueError:
        check("bad request date rejected", True)
    try:
        normalize_rma({"order_id": "X", "request_date": "2026-12-01",
                       "status": "item_received"})
        check("item_received without received_date rejected", False)
    except ValueError:
        check("item_received without received_date rejected", True)
    try:
        normalize_rma({"order_id": "X", "request_date": "2026-12-01",
                       "received_date": "2026-11-30",
                       "status": "item_received"})
        check("received before request rejected", False)
    except ValueError:
        check("received before request rejected", True)
    try:
        normalize_rma({"order_id": "X", "request_date": "2026-12-01",
                       "status": "teleported"})
        check("unknown status rejected", False)
    except ValueError:
        check("unknown status rejected", True)
    check("string money coerced",
          normalize_rma({"order_id": "X",
                         "request_date": "2026-12-01",
                         "order_value": "$29.99"})["order_value"]
          == Decimal("29.99"))
    check("missing label cost -> default $7.33",
          normalize_rma({"order_id": "X",
                         "request_date": "2026-12-01"})
          ["label_cost"] == Decimal("7.33"))

    print("== reason by SKU ==")
    grouped = reason_by_sku([
        rma(sku="B07MUG1234", return_reason="Damaged"),
        rma(sku="B07MUG1234", return_reason="Damaged"),
        rma(sku="B07MUG1234", return_reason="Wrong item"),
        rma(sku="B08STICKER01", return_reason=""),
    ])
    check("mug has 2 damaged + 1 wrong item",
          grouped["B07MUG1234"]["Damaged"] == 2
          and grouped["B07MUG1234"]["Wrong item"] == 1)
    check("empty reason counted as (no reason given)",
          grouped["B08STICKER01"]["(no reason given)"] == 1)
    report = render_reason_report([
        rma(sku="B07MUG1234", return_reason="Damaged")])
    check("reason report names the SKU and count",
          "B07MUG1234 — 1 return(s)" in report
          and "1x Damaged" in report)

    print("== persistence round-trip ==")
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "data.json")
        check("missing file -> empty data",
              load_data(path) == {"rmas": [],
                                  "label_cost": Decimal("7.33")})
        save_data(path, [rma()], Decimal("7.33"))
        loaded = load_data(path)
        check("round-trip keeps 1 RMA", len(loaded["rmas"]) == 1)
        check("round-trip keeps order value",
              loaded["rmas"][0]["order_value"] == Decimal("29.99"))
        check("round-trip keeps request date",
              loaded["rmas"][0]["request_date"] == date(2026, 12, 1))
        check("round-trip keeps label cost",
              loaded["label_cost"] == Decimal("7.33"))
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("{not json")
        check("corrupt file -> empty data, no crash",
              load_data(path)["rmas"] == [])
        with open(path, "w", encoding="utf-8") as fh:
            fh.write('{"rmas": [{"order_id": "", '
                     '"request_date": "2026-12-01"}], '
                     '"label_cost": "7.33"}')
        check("bad RMA row skipped, list empty",
              load_data(path)["rmas"] == [])

    print("== column auto-detection ==")
    headers = ["Order ID", "Return Date", "SKU", "ASIN",
               "Item Name", "Qty", "Return Reason", "Disposition"]
    mapping, missing = detect_columns(headers, (
        "order_id", "return_date", "sku", "amount"))
    check("Order ID detected",
          mapping.get("order_id") == "Order ID")
    check("Return Date detected",
          mapping.get("return_date") == "Return Date")
    check("amount missing (not invented)",
          "amount" in missing and "amount" not in mapping)
    headers2 = ["order_id", "return-date", "sku", "amount",
                "reason"]
    mapping, missing = detect_columns(headers2, (
        "order_id", "return_date", "amount", "reason"))
    check("underscored/dashed headers detected",
          mapping.get("order_id") == "order_id"
          and mapping.get("return_date") == "return-date"
          and mapping.get("amount") == "amount")

    print("== sample FBA CSV import ==")
    returns, errors, missing = read_report_csv(
        os.path.join(SAMPLES, "sample_fba_returns.csv"), "returns")
    check("returns file reads 4 rows", len(returns) == 4,
          f"got {len(returns)}")
    check("returns file has no errors", errors == [], str(errors))
    check("returns file missing nothing required", missing == [])
    check("US-style order id kept",
          returns[0]["order_id"] == "111-2223334-5556667")
    check("return date parsed",
          returns[1]["return_date"] == date(2026, 11, 27))
    check("whitespace in asin stripped",
          returns[3]["asin"] == "B10LAMP777",
          f"got {returns[3]['asin']!r}")
    check("returns amount is None (no price column)",
          returns[0]["amount"] is None)
    reimbs, errors, missing = read_report_csv(
        os.path.join(SAMPLES, "sample_reimbursements.csv"),
        "reimbursements")
    check("reimbursements file reads 2 rows", len(reimbs) == 2)
    check("reimbursement amount $2.98",
          reimbs[0]["amount"] == Decimal("2.98"))
    check("reimbursement amount $12.50",
          reimbs[1]["amount"] == Decimal("12.50"))
    adjs, errors, missing = read_report_csv(
        os.path.join(SAMPLES, "sample_adjustments.csv"),
        "adjustments")
    check("adjustments file reads 2 rows", len(adjs) == 2)
    check("adjustment reason kept",
          adjs[0]["reason"] == "Damaged at warehouse")

    print("== reconciliation on the samples ==")
    cands = reconcile(returns, reimbs, TODAY, adjs)
    check("reconciliation returns 4 rows", len(cands) == 4)
    by_order = {c["order_id"]: c for c in cands}
    check("sticker order reimbursed",
          by_order["111-2223334-5556667"]["reimbursed"] is True)
    check("sticker reimbursed amount $2.98",
          by_order["111-2223334-5556667"]["reimbursed_amount"]
          == Decimal("2.98"))
    check("cable order reimbursed",
          by_order["113-4455667-9988776"]["reimbursed"] is True)
    check("mug order NOT reimbursed",
          by_order["112-7654321-0099887"]["reimbursed"] is False)
    check("lamp order NOT reimbursed",
          by_order["114-5566778-1122334"]["reimbursed"] is False)
    check("mug SAFE-T due 2026-12-27",
          by_order["112-7654321-0099887"]["safet_due"]
          == date(2026, 12, 27))
    check("mug SAFE-T 24 days left",
          by_order["112-7654321-0099887"]["safet_days_left"] == 24)
    check("mug adjustment reason shown",
          by_order["112-7654321-0099887"]["adjustment_reasons"]
          == ["Damaged at warehouse"])
    check("lamp SAFE-T 17 days left (return 11-20)",
          by_order["114-5566778-1122334"]["safet_days_left"] == 17)
    check("candidates marked checked",
          all(c["checked"] for c in cands))
    total, known, unknown = unreimbursed_total(cands)
    check("unreimbursed total $0.00 (amounts unknown)",
          total == Decimal("0.00"), f"got {total}")
    check("0 known amounts, 2 unknown",
          known == 0 and unknown == 2, f"{known}/{unknown}")

    print("== reconciliation with known amounts ==")
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "returns.csv")
        with open(path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=[
                "order-id", "return-date", "sku", "amount", "reason"])
            writer.writeheader()
            writer.writerow({"order-id": "ORD-1",
                             "return-date": "2026-12-01", "sku": "S1",
                             "amount": "34.99", "reason": "Damaged"})
            writer.writerow({"order-id": "ORD-2",
                             "return-date": "2026-11-25", "sku": "S2",
                             "amount": "19.50", "reason": "Defective"})
        rets, _, _ = read_report_csv(path, "returns")
        cands = reconcile(rets, [], TODAY)
        check("no reimbursements file rows -> both candidates",
              len([c for c in cands if not c["reimbursed"]]) == 2)
        total, known, unknown = unreimbursed_total(cands)
        check("known total $54.49",
              total == Decimal("54.49"), f"got {total}")
        check("2 known, 0 unknown", known == 2 and unknown == 0)
        out_path = os.path.join(tmp, "claims.csv")
        write_claim_csv(out_path, cands)
        with open(out_path, newline="", encoding="utf-8") as fh:
            back = list(csv.DictReader(fh))
        check("claim CSV has 2 rows", len(back) == 2)
        check("claim CSV keeps amount $34.99",
              back[0]["amount"] == "34.99")
        check("claim CSV keeps SAFE-T days",
              back[0]["safet_days_left"] == "28")

    print("== reconciliation without reimbursements file ==")
    cands = reconcile(returns, None, TODAY)
    check("no reimb file -> nothing marked reimbursed",
          all(not c["reimbursed"] for c in cands))
    check("no reimb file -> checked is False",
          all(not c["checked"] for c in cands))
    check("no reimb file -> still 4 candidates",
          len(cands) == 4)

    print("== CSV import errors are reported, not hidden ==")
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "bad.csv")
        with open(path, "w", newline="", encoding="utf-8") as fh:
            fh.write("order-id,return-date,sku\n")
            fh.write("ORD-9,not-a-date,S9\n")
            fh.write(",2026-12-01,S8\n")
            fh.write("ORD-7,2026-12-01,S7\n")
        rows, errors, missing = read_report_csv(path, "returns")
        check("1 good row survives", len(rows) == 1)
        check("2 bad rows reported", len(errors) == 2,
              str(errors))
        check("bad date row reported with line number",
              errors[0][0] == 2)
        path2 = os.path.join(tmp, "noheader.csv")
        with open(path2, "w", newline="", encoding="utf-8") as fh:
            fh.write("foo,bar,baz\n1,2,3\n")
        rows, errors, missing = read_report_csv(path2, "returns")
        check("missing order_id column reported",
              "order_id" in missing)
        check("no rows from a useless file", rows == [])

    print("== sample FBM RMA CSV ==")
    with open(os.path.join(SAMPLES, "sample_fbm_rma.csv"),
              newline="", encoding="utf-8") as fh:
        raw = list(csv.DictReader(fh))
    check("FBM sample has 3 rows", len(raw) == 3)
    parsed = [normalize_rma(row) for row in raw]
    check("FBM sample parses cleanly", len(parsed) == 3)
    check("FBM sticker value $2.98",
          parsed[0]["order_value"] == Decimal("2.98"))
    check("FBM mug due soon on 12-03 (requested 11-28)",
          compute_clocks(parsed[1], TODAY)["label_days_left"] == 2)

    print("== licence key format ==")
    check("test key AMAZRET-00000000 valid",
          validate_key("AMAZRET-00000000"))
    check("lowercase key accepted",
          validate_key("amazret-00000000"))
    check("key with whitespace accepted",
          validate_key("  AMAZRET-00000000  "))
    check("wrong prefix rejected",
          not validate_key("ETSYCALC-00000000"))
    check("bad checksum rejected",
          not validate_key("AMAZRET-00000001"))
    check("short key rejected", not validate_key("AMAZRET-0000000"))
    check("non-hex rejected", not validate_key("AMAZRET-0000000G"))
    check("empty key rejected", not validate_key(""))
    check("AMAZRET-11111119 valid (digit sum 16)",
          validate_key("AMAZRET-11111119"))
    check("AMAZRET-0000000F rejected (digit sum 15)",
          not validate_key("AMAZRET-0000000F"))

    print(f"\n{PASSED} passed, {FAILED} failed")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
