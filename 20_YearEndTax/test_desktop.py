#!/usr/bin/env python3
"""Test suite for Multi-Platform Year-End Sales & Tax Summary (v1.0).

Run from 20_YearEndTax/:
    python3 test_desktop.py
Exit 0 = all pass. No network. Regenerates samples first.
121 engine checks + 7 GUI checks (GUI needs a display, e.g. Xvfb).

Hand-checked numbers (see tests/make_samples.py for the rows):
  Etsy merged:    gross 204.94, ship 29.00, tax 16.40, fees 28.79,
                  refunds 37.39, net 167.76, est 1099-K 212.95
  Amazon:         gross 89.98, ship 13.00, tax 8.24, fees 12.50,
                  refunds 37.79, net 52.69, est 1099-K 73.43
  eBay:           gross 139.98, ship 8.50, tax 11.20, fees 18.20,
                  refunds 62.49, net 67.79, est 1099-K 97.19
  Shopify merged: gross 89.98, ship 13.00, tax 7.20, fees 4.10,
                  refunds 37.39, net 61.49, est 1099-K 72.79
  TOTAL:          gross 524.88, ship 63.50, tax 43.04, fees 63.59,
                  refunds 175.06, net 349.73, est 1099-K 456.36
  January total:  gross 174.95, ship 28.50, tax 14.40, fees 21.62,
                  refunds 0, net 181.83
  Schedule C (COGS 100, shipping paid 25, other expenses 10):
                  L1 588.38, L2 175.06, L3 413.32, L4 100.00,
                  L5 313.32, L7 313.32, L10 63.59, L48 35.00,
                  L31 214.73
"""

import csv
import os
import subprocess
import sys
import tempfile
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import yearend_tax as yt  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(HERE, "samples")
D = Decimal

PASSED = 0


def check(name, got, want):
    global PASSED
    assert got == want, f"{name}: got {got!r}, want {want!r}"
    PASSED += 1
    print(f"  ok {name}")


def check_totals(name, totals, gross, ship, tax, fees, refunds, net,
                 est, sales=None, refund_count=None):
    check(f"{name} gross", totals["gross_sales"], D(gross))
    check(f"{name} shipping", totals["shipping_charged"], D(ship))
    check(f"{name} tax", totals["tax_collected"], D(tax))
    check(f"{name} fees", totals["fees"], D(fees))
    check(f"{name} refunds", totals["refunds"], D(refunds))
    check(f"{name} net", totals["net_received"], D(net))
    check(f"{name} est1099k", totals["est_1099k_gross"], D(est))
    if sales is not None:
        check(f"{name} sales", totals["sale_count"], sales)
    if refund_count is not None:
        check(f"{name} refund_count", totals["refund_count"], refund_count)


def sample(name):
    return os.path.join(SAMPLES, name)


def test_money_and_dates():
    global PASSED
    print("money/dates")
    check("money $", yt.parse_money("$1,234.56"), D("1234.56"))
    check("money parens", yt.parse_money("(12.34)"), D("-12.34"))
    check("money empty", yt.parse_money(""), D("0"))
    check("money neg", yt.parse_money("-5.00"), D("-5.00"))
    check("money half-up", yt.money(D("1.625")), D("1.63"))
    try:
        yt.parse_money("abc")
        raise AssertionError("parse_money('abc') should raise")
    except ValueError:
        PASSED += 1
        print("  ok money garbage raises")
    check("date iso", yt.parse_date("2026-03-14"), "2026-03-14")
    check("date us", yt.parse_date("01/05/2026"), "2026-01-05")
    check("date datetime", yt.parse_date("2026-01-10 08:00:00 PST"),
          "2026-01-10")
    check("date text", yt.parse_date("Mar 5, 2026"), "2026-03-05")


def test_keys():
    print("licence keys")
    check("test key valid", yt.validate_key("YEAREND-00000000"), True)
    check("test key lowercase", yt.validate_key("yearend-00000000"), True)
    check("key sum 1 invalid", yt.validate_key("YEAREND-00000001"), False)
    check("key bad chars", yt.validate_key("YEAREND-ABCDEFGH"), False)
    check("key wrong prefix", yt.validate_key("ETSYCALC-00000000"), False)
    check("key sum 16 valid", yt.validate_key("YEAREND-0000001F"), True)


def test_detection():
    print("platform detection")
    _, headers, _ = yt._read_rows(sample("etsy_statement_2026.csv"))
    check("etsy statement", yt.detect_platform(headers),
          ("etsy", "statement"))
    _, headers, _ = yt._read_rows(sample("etsy_sold_orders_2026.csv"))
    check("etsy sold orders", yt.detect_platform(headers),
          ("etsy", "sold_orders"))
    _, headers, _ = yt._read_rows(sample("amazon_payments_2026.txt"))
    check("amazon payments", yt.detect_platform(headers),
          ("amazon", "payments"))
    _, headers, _ = yt._read_rows(sample("ebay_payments_2026.csv"))
    check("ebay payments", yt.detect_platform(headers),
          ("ebay", "payments"))
    _, headers, _ = yt._read_rows(sample("shopify_orders_2026.csv"))
    check("shopify orders", yt.detect_platform(headers),
          ("shopify", "orders"))
    _, headers, _ = yt._read_rows(sample("shopify_payouts_2026.csv"))
    check("shopify payouts", yt.detect_platform(headers),
          ("shopify", "payouts"))
    _, headers, _ = yt._read_rows(sample("bad_unknown_2026.csv"))
    check("unknown format", yt.detect_platform(headers), (None, None))


def load_all():
    """Parse all 6 sample files, merge Etsy, return transactions."""
    results = []
    for name, shop in [
            ("etsy_statement_2026.csv", "CozyCeramics"),
            ("etsy_sold_orders_2026.csv", "CozyCeramics"),
            ("amazon_payments_2026.txt", "CozyCeramics-Amazon"),
            ("ebay_payments_2026.csv", "CozyCeramics-eBay"),
            ("shopify_orders_2026.csv", "CozyCeramics"),
            ("shopify_payouts_2026.csv", "CozyCeramics")]:
        results.append(yt.parse_file(sample(name), shop, tax_year=2026))
    merged = yt.merge_etsy_files(results)
    txns = []
    for r in merged:
        txns.extend(r["transactions"])
    return merged, txns


def test_parsers():
    print("parsers")
    merged, txns = load_all()
    etsy = [r for r in merged if r["platform"] == "etsy"]
    check("etsy merged to one result", len(etsy), 1)
    check("etsy merged format", etsy[0]["format"], "merged")
    check("total txn count", len(txns), 17)
    # Amazon withheld tax counted once: tax = 2.80 + 5.44 - 2.80.
    amz = [t for t in txns if t["platform"] == "amazon"]
    check("amazon txn count", len(amz), 3)
    check("amazon tax total",
          sum(t["tax"] for t in amz), D("5.44"))
    # Shopify: order #1002 has 2 line rows but its amounts count once.
    shp = [t for t in txns if t["platform"] == "shopify"]
    check("shopify txn count", len(shp), 5)  # 3 orders + 2 payout fees
    check("shopify #1002 gross once",
          sum(t["gross"] for t in shp if t["order_id"] == "1002"),
          D("59.99"))
    # Etsy statement-only (no merge) hand-check.
    stmt = yt.parse_file(sample("etsy_statement_2026.csv"),
                         "CozyCeramics", tax_year=2026)
    check_totals("etsy statement-only",
                 yt.aggregate(stmt["transactions"], 2026)["per_platform"]["etsy"],
                 "250.34", "0.00", "0.00", "28.79", "37.39", "184.16",
                 "212.95", sales=5, refund_count=1)


def test_aggregate():
    print("aggregate (hand-checked)")
    _, txns = load_all()
    summary = yt.aggregate(txns, 2026)
    pp = summary["per_platform"]
    check_totals("etsy merged", pp["etsy"], "204.94", "29.00", "16.40",
                 "28.79", "37.39", "167.76", "212.95",
                 sales=5, refund_count=1)
    check_totals("amazon", pp["amazon"], "89.98", "13.00", "8.24",
                 "12.50", "37.79", "52.69", "73.43",
                 sales=2, refund_count=1)
    check_totals("ebay", pp["ebay"], "139.98", "8.50", "11.20",
                 "18.20", "62.49", "67.79", "97.19",
                 sales=2, refund_count=1)
    check_totals("shopify", pp["shopify"], "89.98", "13.00", "7.20",
                 "4.10", "37.39", "61.49", "72.79",
                 sales=2, refund_count=1)
    check_totals("TOTAL", summary["total"], "524.88", "63.50", "43.04",
                 "63.59", "175.06", "349.73", "456.36",
                 sales=11, refund_count=4)
    jan = summary["monthly"][0]
    check_totals("january", jan, "174.95", "28.50", "14.40",
                 "21.62", "0.00", "181.83", "217.85")
    check("shops", summary["shops"],
          ["CozyCeramics", "CozyCeramics-Amazon", "CozyCeramics-eBay"])
    # A 2025 row is dropped by the tax-year filter.
    old = yt.parse_file(sample("etsy_statement_2026.csv"),
                        "CozyCeramics", tax_year=2025)
    check("year filter drops all", len(old["transactions"]), 0)


def test_reconcile_and_threshold():
    print("1099-K reconcile + threshold")
    _, txns = load_all()
    summary = yt.aggregate(txns, 2026)
    etsy = summary["per_platform"]["etsy"]
    r = yt.reconcile_1099k(etsy, D("212.95"))
    check("reconcile match", r["verdict"], "MATCH")
    check("reconcile diff 0", r["difference"], D("0.00"))
    r = yt.reconcile_1099k(etsy, D("200.00"))
    check("reconcile higher", r["verdict"], "COMPUTED HIGHER")
    check("reconcile diff", r["difference"], D("12.95"))
    r = yt.reconcile_1099k(etsy, D("250.00"))
    check("reconcile lower", r["verdict"], "COMPUTED LOWER")
    r = yt.reconcile_1099k(etsy, None)
    check("reconcile no form", r["verdict"], "NO FORM")
    check("threshold both met",
          yt.federal_1099k_required(D("25000"), 250), True)
    check("threshold gross only",
          yt.federal_1099k_required(D("25000"), 100), False)
    check("threshold txns only",
          yt.federal_1099k_required(D("15000"), 300), False)
    check("threshold exact 20000 not over",
          yt.federal_1099k_required(D("20000"), 201), False)
    check("threshold exact 200 not over",
          yt.federal_1099k_required(D("20001"), 200), False)
    # The repealed $600 rule must NOT trigger the test.
    check("threshold $600 not enough",
          yt.federal_1099k_required(D("600"), 300), False)


def test_schedule_c():
    print("schedule C (hand-checked)")
    _, txns = load_all()
    summary = yt.aggregate(txns, 2026)
    sched = yt.schedule_c(summary["total"], D("100.00"), D("0"),
                          D("25.00"), D("10.00"))
    check("L1", sched["line1_gross_receipts"], D("588.38"))
    check("L2", sched["line2_returns_allowances"], D("175.06"))
    check("L3", sched["line3_gross_minus_returns"], D("413.32"))
    check("L4", sched["line4_cogs"], D("100.00"))
    check("L5", sched["line5_gross_profit"], D("313.32"))
    check("L7", sched["line7_gross_income"], D("313.32"))
    check("L10", sched["line10_commissions_fees"], D("63.59"))
    check("L48", sched["line48_other_expenses"], D("35.00"))
    check("L31", sched["line31_net_profit"], D("214.73"))


def test_errors():
    global PASSED
    print("errors")
    try:
        yt.parse_file(sample("bad_unknown_2026.csv"), "X", tax_year=2026)
        raise AssertionError("unknown format should raise")
    except ValueError as exc:
        assert "unrecognised" in str(exc)
        PASSED += 1
        print("  ok unknown format raises")
    try:
        yt.parse_file(sample("does_not_exist.csv"), "X")
        raise AssertionError("missing file should raise")
    except ValueError:
        PASSED += 1
        print("  ok missing file raises")


def test_exports(tmpdir):
    global PASSED
    print("exports")
    _, txns = load_all()
    summary = yt.aggregate(txns, 2026)
    sched = yt.schedule_c(summary["total"], D("100.00"), D("0"),
                          D("25.00"), D("10.00"))
    recon = {p: yt.reconcile_1099k(summary["per_platform"][p],
                                  D("212.95") if p == "etsy" else None)
             for p in yt.PLATFORMS}
    # CSV summary.
    csv_path = os.path.join(tmpdir, "summary.csv")
    yt.export_summary_csv(summary, csv_path)
    with open(csv_path, encoding="utf-8") as fh:
        text = fh.read()
    assert "524.88" in text and "349.73" in text, text[:500]
    PASSED += 1
    print("  ok csv export totals")
    # XLSX.
    xlsx_path = os.path.join(tmpdir, "summary.xlsx")
    yt.export_xlsx(summary, sched, recon, xlsx_path)
    import openpyxl
    wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    ws = wb["Summary"]
    total_row = [c.value for c in ws[ws.max_row]]
    check("xlsx total gross", total_row[1], 524.88)
    check("xlsx total net", total_row[6], 349.73)
    check("xlsx schedule C L31",
          wb["Schedule C"]["B11"].value, 214.73)
    # PDF — read back with pypdf.
    pdf_path = os.path.join(tmpdir, "summary.pdf")
    yt.export_pdf(summary, sched, recon, pdf_path)
    import pypdf
    reader = pypdf.PdfReader(pdf_path)
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "524.88" in text, text[:1000]
    assert "Schedule C" in text, text[:1000]
    assert "212.95" in text, text[:1000]
    assert "CozyCeramics" in text, text[:1000]
    PASSED += 1
    print("  ok pdf export readable")


def test_gui_free_limit():
    """GUI: Free keeps the FIRST file's platform (regression).

    Needs a display — run under Xvfb, e.g. DISPLAY=:98.
    Bad demo adds Etsy first, then eBay: Free must analyse Etsy,
    not the alphabetically-first eBay.
    """
    global PASSED
    print("gui free limit")
    if not os.environ.get("DISPLAY"):
        print("  skip (no DISPLAY; run with Xvfb)")
        return
    import app as gui
    bad = gui.App(demo="bad")
    try:
        plats = [p for p in yt.PLATFORMS
                 if bad.summary["per_platform"][p]["transactions"] > 0]
        check("free keeps first platform", plats, ["etsy"])
        check("free etsy statement-only gross",
              bad.summary["total"]["gross_sales"], D("250.34"))
        check("free not pro", bad.pro, False)
    finally:
        bad.destroy()
    pro = gui.App(demo="pro")
    try:
        check("pro total gross",
              pro.summary["total"]["gross_sales"], D("524.88"))
        check("pro is pro", pro.pro, True)
        check("pro etsy recon",
              pro.recon["etsy"]["verdict"], "MATCH")
        check("pro schedule C L31",
              pro.sched["line31_net_profit"], D("214.73"))
    finally:
        pro.destroy()


def main():
    print("Year-End Tax test suite")
    subprocess.run([sys.executable,
                    os.path.join(HERE, "tests", "make_samples.py")],
                   check=True)
    test_money_and_dates()
    test_keys()
    test_detection()
    test_parsers()
    test_aggregate()
    test_reconcile_and_threshold()
    test_schedule_c()
    test_errors()
    with tempfile.TemporaryDirectory() as tmpdir:
        test_exports(tmpdir)
    test_gui_free_limit()
    print(f"\n{PASSED} checks passed, 0 failed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
