#!/usr/bin/env python3
"""Test suite for Offline Invoice Generator (v1.0) — run from
18_InvoiceGen/ with the app venv (reportlab + pypdf needed):

    venv/bin/python test_desktop.py

Exit 0 = all pass. No network, no GUI. Regenerates samples first.
"""

import os
import subprocess
import sys
import tempfile
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import invoice_gen  # noqa: E402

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


def item(desc="Design work", qty="2", price="150.00", tax="10"):
    return {"description": desc, "qty": qty, "unit_price": price,
            "tax_rate": tax}


def store_with_invoice(**overrides):
    store = invoice_gen.blank_store()
    cust = invoice_gen.add_customer(store, "Acme Corp",
                                    "billing@acme.example", "1 Main St")
    inv = invoice_gen.create_invoice(
        store, cust["id"], currency="USD", tax_rate="10",
        items=[item()], inv_date="2026-12-02", due_date="2027-01-01")
    inv.update(overrides)
    return store, cust, inv


def main():
    subprocess.run([sys.executable, "tests/make_samples.py"],
                   cwd=ROOT, check=True)

    # ---------------------------------------------------------- money
    check("line amount 2 x 150.00 = 300.00",
          invoice_gen.line_amount(item()) == Decimal("300.00"))
    check("line tax 10% of 300.00 = 30.00",
          invoice_gen.line_tax(item()) == Decimal("30.00"))
    check("rounding half-up: 0.005 -> 0.01",
          invoice_gen.money("0.005", "USD") == Decimal("0.01"))
    check("rounding half-up: 2.675 -> 2.68",
          invoice_gen.money("2.675", "USD") == Decimal("2.68"))
    check("VND has 0 decimals",
          invoice_gen.money("1234567.89", "VND") == Decimal("1234568"))
    check("format USD", invoice_gen.format_money("1234.5", "USD")
          == "$1,234.50")
    check("format VND", invoice_gen.format_money("1500000", "VND")
          == "1,500,000 \u20ab")
    check("format EUR", invoice_gen.format_money("99.9", "EUR")
          == "\u20ac99.90")
    check("bad money input -> None",
          invoice_gen.to_decimal("abc") is None)
    check("money() of bad input -> 0",
          invoice_gen.money("abc", "USD") == Decimal("0.00"))
    check("fractional qty 1.5 x 100 = 150.00",
          invoice_gen.line_amount(item(qty="1.5", price="100.00"))
          == Decimal("150.00"))
    check("zero tax line -> 0 tax",
          invoice_gen.line_tax(item(tax="0")) == Decimal("0.00"))

    # ---------------------------------------------------------- totals
    store, cust, inv = store_with_invoice()
    totals = invoice_gen.invoice_totals(inv)
    check("totals subtotal 300.00",
          totals["subtotal"] == Decimal("300.00"))
    check("totals tax 30.00", totals["tax"] == Decimal("30.00"))
    check("totals total 330.00", totals["total"] == Decimal("330.00"))
    store2, _, inv2 = store_with_invoice()
    inv2["items"] = [item("A", "1", "19.99", "10"),
                     item("B", "3", "0.33", "10"),
                     item("C", "1", "100.00", "10")]
    t2 = invoice_gen.invoice_totals(inv2)
    # 19.99 + 0.99 + 100.00 = 120.98; tax 2.00 + 0.10 + 10.00 = 12.10
    check("multi-line subtotal 120.98",
          t2["subtotal"] == Decimal("120.98"),
          f"got {t2['subtotal']}")
    check("multi-line tax 12.10", t2["tax"] == Decimal("12.10"),
          f"got {t2['tax']}")
    check("multi-line total 133.08",
          t2["total"] == Decimal("133.08"))
    check("empty invoice totals are 0",
          invoice_gen.invoice_totals(invoice_gen.blank_invoice())
          == {"subtotal": Decimal("0.00"), "tax": Decimal("0.00"),
              "total": Decimal("0.00")})

    # ------------------------------------------------- invoice numbers
    s = invoice_gen.blank_store()
    c = invoice_gen.add_customer(s, "Acme")
    i1 = invoice_gen.create_invoice(s, c["id"], items=[item()])
    i2 = invoice_gen.create_invoice(s, c["id"], items=[item()])
    check("first number INV-0001", i1["number"] == "INV-0001")
    check("second number INV-0002", i2["number"] == "INV-0002")
    check("next number preview INV-0003",
          invoice_gen.next_invoice_number(s) == "INV-0003")
    from datetime import date as _date, timedelta as _td
    expected_due = (_date.fromisoformat(i1["date"])
                    + _td(days=30)).isoformat()
    check("default due = invoice date + 30 days",
          i1["due_date"] == expected_due,
          f"got {i1['due_date']} want {expected_due}")
    s3 = invoice_gen.blank_store()
    c3 = invoice_gen.add_customer(s3, "Acme")
    i3 = invoice_gen.create_invoice(s3, c3["id"], items=[item()],
                                    inv_date="2026-12-02")
    check("due defaults to +30d from invoice date",
          i3["due_date"] == "2027-01-01",
          f"got {i3['due_date']}")

    # ------------------------------------------------- tax rate (1/invoice)
    s4, _, inv4 = store_with_invoice()
    inv4["items"].append(item("Extra", "1", "50.00", "10"))
    check("set_invoice_tax_rate propagates to all lines",
          invoice_gen.set_invoice_tax_rate(inv4, "20")
          and all(it["tax_rate"] == "20" for it in inv4["items"]))
    check("set_invoice_tax_rate rejects garbage",
          invoice_gen.set_invoice_tax_rate(inv4, "abc") is False)
    inv4["items"][0]["tax_rate"] = "5"
    errs = invoice_gen.validate_invoice(inv4)
    check("mixed tax rates flagged",
          any("one tax rate" in e for e in errs), str(errs))

    # ------------------------------------------------------- validation
    _, _, good = store_with_invoice()
    check("good invoice validates clean",
          invoice_gen.validate_invoice(good, store) == [])
    bad = invoice_gen.blank_invoice()
    errs = invoice_gen.validate_invoice(bad)
    check("blank invoice: no customer flagged",
          any("customer" in e for e in errs))
    check("blank invoice: no items flagged",
          any("no line items" in e for e in errs))
    _, _, no_items = store_with_invoice()
    no_items["items"] = []
    check("no items flagged",
          any("no line items" in e
              for e in invoice_gen.validate_invoice(no_items)))
    _, _, bad_qty = store_with_invoice()
    bad_qty["items"] = [item(qty="0")]
    check("qty 0 flagged",
          any("quantity" in e
              for e in invoice_gen.validate_invoice(bad_qty)))
    _, _, bad_price = store_with_invoice()
    bad_price["items"] = [item(price="-5")]
    check("negative price flagged",
          any("negative" in e
              for e in invoice_gen.validate_invoice(bad_price)))
    _, _, bad_tax = store_with_invoice()
    bad_tax["items"] = [item(tax="150")]
    check("tax 150% flagged",
          any("tax rate" in e
              for e in invoice_gen.validate_invoice(bad_tax)))
    _, _, bad_dates = store_with_invoice()
    bad_dates["due_date"] = "2026-11-01"
    check("due before invoice date flagged",
          any("Due date" in e
              for e in invoice_gen.validate_invoice(bad_dates)))
    _, _, bad_desc = store_with_invoice()
    bad_desc["items"] = [item(desc="")]
    check("empty line description flagged",
          any("description" in e
              for e in invoice_gen.validate_invoice(bad_desc)))
    _, _, bad_cur = store_with_invoice()
    bad_cur["currency"] = "XXX"
    check("unknown currency flagged",
          any("currency" in e
              for e in invoice_gen.validate_invoice(bad_cur)))
    _, _, ghost = store_with_invoice()
    ghost["customer_id"] = "C999"
    check("ghost customer flagged",
          any("does not exist" in e
              for e in invoice_gen.validate_invoice(ghost, store)))

    # ------------------------------------------------------- free limit
    s5 = invoice_gen.blank_store()
    c5 = invoice_gen.add_customer(s5, "Acme")
    for _ in range(3):
        invoice_gen.create_invoice(s5, c5["id"], items=[item()],
                                   inv_date="2026-12-02")
    reached, used = invoice_gen.free_limit_reached(s5, "2026-12-02")
    check("3 invoices in Dec -> limit reached", reached and used == 3)
    reached_nov, used_nov = invoice_gen.free_limit_reached(
        s5, "2026-11-15")
    check("November count is 0 (month rollover)",
          not reached_nov and used_nov == 0)
    check("2 invoices -> limit not reached",
          invoice_gen.free_limit_reached(s5, "2026-12-02")[1] == 3
          and invoice_gen.invoices_in_month(s5, 2026, 12) == 3)
    s6 = invoice_gen.blank_store()
    c6 = invoice_gen.add_customer(s6, "Acme")
    for _ in range(2):
        invoice_gen.create_invoice(s6, c6["id"], items=[item()],
                                   inv_date="2026-12-02")
    check("2 invoices -> not reached",
          invoice_gen.free_limit_reached(s6, "2026-12-02") == (False, 2))

    # --------------------------------------------------------- customers
    s7 = invoice_gen.blank_store()
    a = invoice_gen.add_customer(s7, "Acme", "a@x.example", "1 Main St")
    b = invoice_gen.add_customer(s7, "Beta LLC")
    check("customer ids C001, C002",
          a["id"] == "C001" and b["id"] == "C002")
    check("get_customer finds by id",
          invoice_gen.get_customer(s7, "C001")["name"] == "Acme")
    ok, _ = invoice_gen.delete_customer(s7, "C002")
    check("delete unused customer works", ok)
    invoice_gen.create_invoice(s7, "C001", items=[item()])
    ok2, msg2 = invoice_gen.delete_customer(s7, "C001")
    check("delete customer with invoices refused",
          ok2 is False and "invoices" in msg2)

    # ------------------------------------------------------- JSON round-trip
    s8 = invoice_gen.blank_store()
    s8["business"] = {"name": "Northvale Studio",
                      "email": "hello@northvale.example",
                      "address": "12 Market Street", "phone": "",
                      "logo_text": "", "signature_text": ""}
    c8 = invoice_gen.add_customer(s8, "Acme Corp", "b@acme.example",
                                  "48 Industrial Way")
    invoice_gen.create_invoice(
        s8, c8["id"], currency="EUR", tax_rate="20",
        items=[item("Design", "2", "99.99", "20"),
               item("Hosting", "1", "12.50", "20")],
        notes="Merci!", inv_date="2026-12-02", due_date="2027-01-01")
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "store.json")
        invoice_gen.save_store(s8, path)
        back = invoice_gen.load_store(path)
        check("JSON round-trip keeps business name",
              back["business"]["name"] == "Northvale Studio")
        check("JSON round-trip keeps customer",
              len(back["customers"]) == 1
              and back["customers"][0]["email"] == "b@acme.example")
        check("JSON round-trip keeps invoice + number",
              len(back["invoices"]) == 1
              and back["invoices"][0]["number"] == "INV-0001")
        check("JSON round-trip keeps next_number",
              back["next_number"] == 2)
        check("JSON round-trip keeps EUR + totals",
              back["invoices"][0]["currency"] == "EUR"
              and invoice_gen.invoice_totals(back["invoices"][0])
              == {"subtotal": Decimal("212.48"),
                  "tax": Decimal("42.50"),
                  "total": Decimal("254.98")},
              str(invoice_gen.invoice_totals(back["invoices"][0])))
        check("missing file -> blank store",
              invoice_gen.load_store(os.path.join(tmp, "nope.json"))
              == invoice_gen.blank_store())
        corrupt = os.path.join(tmp, "bad.json")
        with open(corrupt, "w", encoding="utf-8") as fh:
            fh.write("{not json")
        check("corrupt file -> blank store (no crash)",
              invoice_gen.load_store(corrupt)
              == invoice_gen.blank_store())

    # ------------------------------------------------------- licence keys
    check("test key INVOICE-00000000 valid",
          invoice_gen.validate_key("INVOICE-00000000"))
    check("lowercase key accepted",
          invoice_gen.validate_key("invoice-00000000"))
    check("bad checksum rejected",
          not invoice_gen.validate_key("INVOICE-00000001"))
    check("wrong prefix rejected",
          not invoice_gen.validate_key("AMAZONQA-00000000"))
    check("short key rejected",
          not invoice_gen.validate_key("INVOICE-0000000"))
    check("non-hex rejected",
          not invoice_gen.validate_key("INVOICE-0000000G"))
    check("empty key rejected",
          not invoice_gen.validate_key(""))
    check("checksum math: ABCDEF05 sums to 64 (mod 16 == 0)",
          invoice_gen.validate_key("INVOICE-ABCDEF05"))

    # ------------------------------------------------------- PDF export
    from pypdf import PdfReader  # noqa: E402

    store, cust, inv = store_with_invoice()
    inv["items"] = [item("Logo design — primary + 2 variants", "1",
                         "450.00", "10"),
                    item("Brand guidelines document (24 pages)", "1",
                         "300.00", "10"),
                    item("Social media templates (12 pieces)", "12",
                         "25.00", "10")]
    inv["notes"] = "Payment by bank transfer within 30 days."
    store["business"] = {"name": "Northvale Studio",
                         "email": "hello@northvale.example",
                         "address": "12 Market Street, Springfield",
                         "phone": "+1 555-014-2200",
                         "logo_text": "Northvale Studio",
                         "signature_text": "A. North"}
    with tempfile.TemporaryDirectory() as tmp:
        for template in ("classic", "modern", "minimal"):
            out = os.path.join(tmp, f"inv_{template}.pdf")
            invoice_gen.export_pdf(inv, cust, store["business"], out,
                                   template)
            with open(out, "rb") as fh:
                header = fh.read(5)
            check(f"PDF {template}: header %PDF", header == b"%PDF-")
            size = os.path.getsize(out)
            check(f"PDF {template}: size > 0 ({size} B)", size > 0)
            reader = PdfReader(out)
            text = "\n".join((pg.extract_text() or "")
                             for pg in reader.pages)
            check(f"PDF {template}: opens with pypdf, 1 page",
                  len(reader.pages) == 1)
            check(f"PDF {template}: contains invoice number",
                  "INV-0001" in text)
            check(f"PDF {template}: contains customer name",
                  "Acme Corp" in text)
            check(f"PDF {template}: contains business name",
                  "Northvale Studio" in text)
            check(f"PDF {template}: contains total $1,155.00",
                  "$1,155.00" in text, text[-400:])
            check(f"PDF {template}: contains a line description",
                  "Logo design" in text)
            check(f"PDF {template}: contains due date",
                  "2027-01-01" in text)
        bad_template = os.path.join(tmp, "inv_weird.pdf")
        invoice_gen.export_pdf(inv, cust, store["business"],
                               bad_template, "nope")
        check("unknown template falls back (still a PDF)",
              open(bad_template, "rb").read(5) == b"%PDF-")
        # batch export
        outdir = os.path.join(tmp, "batch")
        paths = invoice_gen.batch_export(store, outdir, "classic")
        check("batch export writes 1 PDF per invoice",
              len(paths) == 1 and os.path.exists(paths[0])
              and paths[0].endswith("INV-0001.pdf"))
        # long descriptions wrap instead of overflowing
        long_inv = invoice_gen.blank_invoice()
        long_inv["number"] = "INV-0099"
        long_inv["customer_id"] = cust["id"]
        long_inv["items"] = [item(
            "A very long line-item description that keeps going and "
            "going: quarterly brand refresh, full identity system, "
            "stationery set, slide deck template and icon library",
            "1", "999.00", "10")]
        long_out = os.path.join(tmp, "inv_long.pdf")
        invoice_gen.export_pdf(long_inv, cust, store["business"],
                               long_out, "classic")
        reader = PdfReader(long_out)
        text = "\n".join((pg.extract_text() or "")
                         for pg in reader.pages)
        check("long description wraps and stays in PDF",
              "quarterly brand refresh" in text)

    # ------------------------------------------------------- sample files
    import json as _json  # noqa: E402
    with open(os.path.join(SAMPLES, "sample_good.json"),
              encoding="utf-8") as fh:
        good_store = _json.load(fh)
    check("sample_good: 1 invoice, 2 customers",
          len(good_store["invoices"]) == 1
          and len(good_store["customers"]) == 2)
    good_inv = good_store["invoices"][0]
    check("sample_good: totals 1,050.00 + 105.00 = 1,155.00",
          invoice_gen.invoice_totals(good_inv)
          == {"subtotal": Decimal("1050.00"),
              "tax": Decimal("105.00"),
              "total": Decimal("1155.00")},
          str(invoice_gen.invoice_totals(good_inv)))
    with open(os.path.join(SAMPLES, "sample_limit.json"),
              encoding="utf-8") as fh:
        limit_store = _json.load(fh)
    check("sample_limit: 3 invoices in Dec 2026",
          len(limit_store["invoices"]) == 3
          and invoice_gen.invoices_in_month(limit_store, 2026, 12)
          == 3)

    print(f"\n{PASSED} passed, {FAILED} failed.")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
