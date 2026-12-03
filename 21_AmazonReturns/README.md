# Amazon Returns Tracker v1.0

Two jobs in one offline desktop app for Amazon.com sellers:

1. **FBM Returns** — count the three return clocks for every
   seller-fulfilled return: 7 calendar days to upload a prepaid
   label or issue a returnless refund (rule in force 18/12/2026),
   4 days to refund after the return is scanned received, 30 days
   for a SAFE-T claim. Plus breakeven math: label cost vs order
   value, so you know whether uploading the label or refunding
   without the return is cheaper.
2. **FBA Reimbursements** — import the FBA Customer Returns,
   Reimbursements and Inventory Adjustments CSVs, match returns
   against money already paid, and list the orders Amazon has not
   reimbursed yet, with the amount and the SAFE-T days left.
   Export a claim list and file it by hand in Seller Central.

## Input — read this first

**FBM returns are entered by hand.** No Seller Central account
was available while building this app, so the Manage Returns CSV
export could NOT be verified. Manual entry is the primary input,
not a fallback. You can also import an RMA CSV with the same
columns as `samples/sample_fbm_rma.csv`.

**FBA reports are importable.** Amazon documents these exports
(Reports → Fulfillment → FBA Customer Returns / Inventory
Adjustments / Reimbursements). The importer auto-detects common
header spellings (e.g. `order-id`, `Order ID`, `order_id`) and
reports any required column it cannot find instead of guessing.
Amazon changes report formats without notice — if a column is
missing, the app says so.

## The rules (Amazon, in force 18/12/2026 for the 7-day rule)

- 7 calendar days from the return request: upload a prepaid
  label in Seller Central (Manage seller-fulfilled returns) or
  issue a full returnless refund. Otherwise Amazon may issue a
  returnless refund on your behalf and debit your account.
- Labels sent only through buyer messaging do NOT count.
- Heavy and bulky items are temporarily excluded.
- Refund due 4 days after the returned item is scanned received.
- SAFE-T claim window: 30 days from the return request.
- All clocks count calendar days — weekends and holidays included.

## What the app does NOT do

- It never files a claim. Claims are filed by hand in Seller
  Central.
- It never invents data. A return with no price column shows its
  amount as unknown, never $0. A row with a missing order id or
  an unreadable date is reported and skipped.
- It is not tax or legal advice.

## Free vs Pro

- Free: 5 open FBM returns + 5 FBA reimbursement candidates.
- Pro ($14.99 one-time, offline licence key): unlimited returns
  and candidates, return-reason report by SKU, due-soon export.

Licence key format: `AMAZRET-` + 8 hex digits, digit-sum mod 16
== 0. Test key (screenshots only, never ship):
`AMAZRET-00000000`.

## Files

- `amazon_returns.py` — engine (stdlib only): deadlines,
  breakeven, CSV import + auto-detection, reconciliation,
  persistence, licence keys.
- `app.py` — tkinter GUI (`--screenshot good|bad|pro` demo mode).
- `test_desktop.py` — test suite (run: `python3 test_desktop.py`).
- `tests/make_samples.py` — regenerates the samples.
- `samples/` — `sample_fbm_rma.csv`, `sample_fba_returns.csv`,
  `sample_reimbursements.csv`, `sample_adjustments.csv`.
- `returns_data.json` — local data file (created on first save).

## Run

```
python3 app.py
```

No third-party dependencies. Screenshots need `mss` in a venv
(test-only).
