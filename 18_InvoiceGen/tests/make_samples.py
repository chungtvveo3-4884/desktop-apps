#!/usr/bin/env python3
"""Generate sample stores for Offline Invoice Generator.

sample_good.json — 1 business, 2 customers, 1 complete invoice
    (INV-0001, 3 lines, 10% tax).
sample_limit.json — 1 business, 1 customer, 3 invoices already made
    in December 2026 (the Free monthly limit is 3).
Run from 18_InvoiceGen/:  python3 tests/make_samples.py
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

import invoice_gen  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "samples")


def business():
    return {"name": "Northvale Studio",
            "email": "hello@northvale.example",
            "address": "12 Market Street, Springfield",
            "phone": "+1 555-014-2200",
            "logo_text": "Northvale Studio",
            "signature_text": "A. North, Northvale Studio"}


def good_store():
    store = invoice_gen.blank_store()
    store["business"] = business()
    c1 = invoice_gen.add_customer(
        store, "Acme Corp", "billing@acme.example",
        "48 Industrial Way, Rivertown")
    invoice_gen.add_customer(
        store, "Bella's Bakery", "orders@bellas.example",
        "7 Rose Lane, Old Town")
    invoice_gen.create_invoice(
        store, c1["id"], currency="USD", tax_rate="10",
        items=[
            {"description": "Logo design — primary + 2 variants",
             "qty": "1", "unit_price": "450.00"},
            {"description": "Brand guidelines document (24 pages)",
             "qty": "1", "unit_price": "300.00"},
            {"description": "Social media templates (12 pieces)",
             "qty": "12", "unit_price": "25.00"},
        ],
        notes="Payment by bank transfer within 30 days. Thank you!",
        inv_date="2026-12-02", due_date="2027-01-01")
    return store


def limit_store():
    store = invoice_gen.blank_store()
    store["business"] = business()
    c1 = invoice_gen.add_customer(
        store, "Acme Corp", "billing@acme.example",
        "48 Industrial Way, Rivertown")
    for n, (desc, price) in enumerate([
            ("Website audit", "200.00"),
            ("Product photos — 20 shots", "350.00"),
            ("Newsletter design", "120.00")], 1):
        invoice_gen.create_invoice(
            store, c1["id"], currency="USD", tax_rate="10",
            items=[{"description": desc, "qty": "1",
                    "unit_price": price}],
            notes=f"Monthly job #{n}.",
            inv_date="2026-12-02", due_date="2027-01-01")
    return store


def main():
    os.makedirs(SAMPLES, exist_ok=True)
    for name, store in (("sample_good.json", good_store()),
                        ("sample_limit.json", limit_store())):
        path = os.path.join(SAMPLES, name)
        invoice_gen.save_store(store, path)
        print(f"wrote {path} "
              f"({len(store['invoices'])} invoice(s), "
              f"{len(store['customers'])} customer(s))")


if __name__ == "__main__":
    main()
