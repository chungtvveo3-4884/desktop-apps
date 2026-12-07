#!/usr/bin/env python3
"""Generate sample CSV files for Returns Watcher for Walmart.

Run from the 25_WalmartReturns folder:
    python3 tests/make_samples.py
Writes samples/sample_returns.csv, sample_orders.csv,
sample_bad.csv.

The sample set is one small coherent story, all dates in
October–December 2026 (test "today" is 2026-12-07, so the
60-day window is 2026-10-09..2026-12-07):

  WM1001 Ceramic Plant Pot (new): sold 200, seller-fault 4
      -> 2.00% OK. One extra return dated 2026-09-15 sits
      OUTSIDE the window and must be ignored.
  WM1002 Cotton Throw Blanket (new): sold 120, seller-fault 2
      -> 1.67% OK. One return with reason "Other" is
      unclassified (counts in total returns, not in the
      seller-fault rate).
  WM2001 Glass Vase Set (new): sold 100, seller-fault 9
      -> 9.00% RED (above the 6% account-level reference).
  WM2002 Bluetooth Speaker (new): sold 60, seller-fault 2,
      both in the recent 30 days (2/30 = 6.67% vs 0/30 prior)
      -> rising -> YELLOW.
  WM2003 Yoga Mat Pro (new): 3 returns, NO sales data at all
      -> rate UNKNOWN.
  WM2004 Stainless Bottle (resold): sold 50, seller-fault 4
      -> 8.00% OK (resold reference is 9%).
  WM2006 Phone Stand (resold): sold 40, seller-fault 4
      -> 10.00% RED (above the 9% resold reference).

Column names follow the ASSUMED Walmart report layout
(documented in returns_watch.py — the real report export
could not be verified, so the importer maps header variants).
"""

import os

SAMPLES_DIR = os.path.join(os.path.dirname(__file__), "..", "samples")


def _return_rows():
    """(order_id, return_date, sku, item, qty, amount, reason,
    condition) — one row per returned unit."""
    rows = []
    order_no = 9000000

    def add(sku, item, day, reason, condition="New", qty=1):
        nonlocal order_no
        for _ in range(qty):
            order_no += 1
            rows.append((f"W{order_no}", day, sku, item, 1, "",
                         reason, condition))

    # WM1001 — 2 damaged recent, 2 damaged prior, 2 changed-mind,
    # 1 damaged OUTSIDE the window (2026-09-15).
    add("WM1001", "Ceramic Plant Pot", "2026-11-25",
        "Item arrived damaged", qty=2)
    add("WM1001", "Ceramic Plant Pot", "2026-10-30",
        "Item arrived damaged", qty=2)
    add("WM1001", "Ceramic Plant Pot", "2026-11-28",
        "Changed mind")
    add("WM1001", "Ceramic Plant Pot", "2026-11-02",
        "Changed mind")
    add("WM1001", "Ceramic Plant Pot", "2026-09-15",
        "Item arrived damaged")
    # WM1002 — 1 wrong-item recent, 1 prior, 1 unclassified.
    add("WM1002", "Cotton Throw Blanket", "2026-11-20",
        "Wrong item sent")
    add("WM1002", "Cotton Throw Blanket", "2026-10-28",
        "Wrong item sent")
    add("WM1002", "Cotton Throw Blanket", "2026-12-01", "Other")
    # WM2001 — 5 damaged recent, 4 damaged prior.
    add("WM2001", "Glass Vase Set", "2026-11-22",
        "Item arrived damaged", qty=5)
    add("WM2001", "Glass Vase Set", "2026-10-20",
        "Item arrived damaged", qty=4)
    # WM2002 — 2 defective, both recent.
    add("WM2002", "Bluetooth Speaker", "2026-11-18", "Defective")
    add("WM2002", "Bluetooth Speaker", "2026-11-19", "Defective")
    # WM2003 — 2 wrong-item recent, 1 prior. No sales at all.
    add("WM2003", "Yoga Mat Pro", "2026-11-15",
        "Wrong item sent", qty=2)
    add("WM2003", "Yoga Mat Pro", "2026-10-22",
        "Wrong item sent")
    # WM2004 — resold, 2 not-as-described recent, 2 prior.
    add("WM2004", "Stainless Bottle", "2026-11-24",
        "Not as described", "Resold", qty=2)
    add("WM2004", "Stainless Bottle", "2026-10-27",
        "Not as described", "Resold", qty=2)
    # WM2006 — resold, 2 missing-parts recent, 2 prior.
    add("WM2006", "Phone Stand", "2026-11-26",
        "Missing parts", "Resold", qty=2)
    add("WM2006", "Phone Stand", "2026-10-29",
        "Missing parts", "Resold", qty=2)
    return rows


def _order_rows():
    """(order_id, order_date, sku, item, qty)."""
    return [
        ("W8000001", "2026-11-20", "WM1001", "Ceramic Plant Pot",
         110),
        ("W8000002", "2026-10-25", "WM1001", "Ceramic Plant Pot",
         90),
        ("W8000003", "2026-11-20", "WM1002", "Cotton Throw Blanket",
         65),
        ("W8000004", "2026-10-28", "WM1002", "Cotton Throw Blanket",
         55),
        ("W8000005", "2026-11-22", "WM2001", "Glass Vase Set", 50),
        ("W8000006", "2026-10-20", "WM2001", "Glass Vase Set", 50),
        ("W8000007", "2026-11-18", "WM2002", "Bluetooth Speaker",
         30),
        ("W8000008", "2026-10-22", "WM2002", "Bluetooth Speaker",
         30),
        ("W8000009", "2026-11-24", "WM2004", "Stainless Bottle",
         25),
        ("W8000010", "2026-10-27", "WM2004", "Stainless Bottle",
         25),
        ("W8000011", "2026-11-26", "WM2006", "Phone Stand", 20),
        ("W8000012", "2026-10-29", "WM2006", "Phone Stand", 20),
    ]


BAD_CSV = """order-id,return-date,sku
ORD-9,2026-12-01,S9
ORD-8,not-a-date,S8
,2026-12-01,S7
"""


def main():
    os.makedirs(SAMPLES_DIR, exist_ok=True)
    ret = _return_rows()
    with open(os.path.join(SAMPLES_DIR, "sample_returns.csv"),
              "w", encoding="utf-8", newline="") as fh:
        fh.write("order-id,return-date,sku,item-name,quantity,"
                 "refund-amount,return-reason,condition\n")
        for row in ret:
            fh.write(",".join(str(v) for v in row) + "\n")
    with open(os.path.join(SAMPLES_DIR, "sample_orders.csv"),
              "w", encoding="utf-8", newline="") as fh:
        fh.write("order-id,order-date,sku,item-name,quantity\n")
        for row in _order_rows():
            fh.write(",".join(str(v) for v in row) + "\n")
    with open(os.path.join(SAMPLES_DIR, "sample_bad.csv"),
              "w", encoding="utf-8", newline="") as fh:
        fh.write(BAD_CSV)
    print(f"wrote {len(ret)} return rows, "
          f"{len(_order_rows())} order rows")


if __name__ == "__main__":
    main()
