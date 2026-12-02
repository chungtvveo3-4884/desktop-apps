# BUILD REPORT — Offline Invoice Generator v1.0.0 (02/12/2026)

## Decision
Chung ordered "làm hết tất cả" (02/12/2026 19:24) after research
round 3 (file 15). This is batch 2, app #1 of that order: Offline
Invoice Generator — file 14 NEW #2. Gap: every full-featured
Windows one-time invoicer is $49+ (LockMargin $49, InvoiceOffline
$59 but Mac-only); free tiers cap at 5 invoices/month. A $9.99
simple unlimited invoicer undercuts 5x. This is a price +
simplicity play, NOT a features play — the $49 apps have
multi-currency, compound tax, recurring billing and expenses;
this app deliberately does not.

## PDF engine choice — reportlab (not a hand-written PDF writer)
`requirements.txt` pins `reportlab==5.1.3` (verified installable
from this VM, 02/12/2026). Reasons:
- Real tables with repeating header rows, wrapped long
  descriptions, multi-page invoices — a hand-written writer would
  need all of that re-implemented (text measuring, wrapping,
  pagination) and would be the buggiest part of the app.
- reportlab is pure Python (no C extensions required at runtime),
  pip-installable on Windows, and PyInstaller-friendly — the
  MSIX workflow already installs each app's `requirements.txt`.
- pypdf (test-only) reads the output back in tests, so the PDF
  is verified by an independent library, not by the writer itself.

## Files
`~/workspace/your_files/TrienKhai_Vong11/18_InvoiceGen/`
- `invoice_gen.py` — engine: Decimal money (half-up rounding),
  customers, auto-numbered invoices (INV-0001…), one flat tax
  rate per invoice, totals, validation, JSON store, PDF export
  (reportlab platypus, 3 templates: classic/modern/minimal),
  batch export, licence-key validation.
- `app.py` — tkinter GUI, Free/Pro gating, `--screenshot` demo
  mode, item/business dialogs, honest-limits footer line.
- `tests/make_samples.py` — generates the two sample stores.
- `test_desktop.py` — 94 assertions (venv Python: reportlab +
  pypdf needed).
- `samples/sample_good.json` — business Northvale Studio, 2
  customers, invoice INV-0001 (3 lines, 10% tax, total
  $1,155.00).
- `samples/sample_limit.json` — 3 invoices in December 2026
  (Free monthly limit reached).
- `requirements.txt` — reportlab==5.1.3 (pypdf/mss test-only).
- `STORE_LISTING.md`, `README.md`, this file.

## Verification (02/12/2026)
- `venv/bin/python test_desktop.py` — **94/94 PASS**, exit 0.
  Covers: Decimal money math (2 x 150.00 = 300.00, 10% tax =
  30.00, half-up rounding 0.005 -> 0.01 and 2.675 -> 2.68, VND 0
  decimals, fractional qty 1.5); multi-line totals (subtotal
  120.98, tax 12.10, total 133.08 — per-line rounding);
  auto-numbering INV-0001/0002, due date = invoice date + 30
  days; one-tax-rate rule (set propagates to all lines, mixed
  rates flagged); validation (no customer, no items, qty 0,
  negative price, tax 150%, due before invoice date, empty
  description, unknown currency, ghost customer); Free limit
  (3 in Dec -> reached, November count 0 = month rollover, 2 ->
  not reached); customers (ids C001/C002, delete blocked when
  invoices exist, allowed otherwise); JSON round-trip (business,
  customer, invoice, next_number, EUR totals 212.48 + 42.50 =
  254.98; missing/corrupt file -> blank store, no crash);
  licence keys (test key INVOICE-00000000 valid, lowercase
  accepted, bad checksum / wrong prefix / short / non-hex /
  empty rejected); **real PDF export in all 3 templates**
  (header %PDF, size > 0, pypdf opens it, 1 page, contains
  invoice number, customer, business, total $1,155.00, a line
  description, due date; unknown template falls back to a valid
  PDF; batch export writes 1 PDF per invoice; a very long line
  description wraps and stays in the PDF); sample files
  (good = 1 invoice/2 customers, totals 1,050.00 + 105.00 =
  1,155.00; limit = 3 invoices in Dec 2026).
- Screenshots (1280x800, Xvfb display :97, **visually checked
  by reading the PNGs back**): `invoice_free_good.png` (Free,
  INV-0001, 3 items, totals $1,050.00 / $105.00 / $1,155.00),
  `invoice_free_bad.png` (Free limit reached 3/3 in December
  2026, New invoice button disabled, 3 invoices listed with
  correct totals $220.00 / $385.00 / $132.00),
  `invoice_pro_good.png` (PRO unlocked, Modern template,
  Batch export enabled). **No overflow, no text cut at the
  right edge in any shot.** Long item descriptions are shown
  truncated in the table column with the full text in the
  detail line below (Image Resizer lesson applied).

## Bugs found and fixed before shipping
1. **Cancel in the Add-item dialog still added a blank item.**
   The dialog kept `qty="1"` from the blank item, so the old
   "description or qty present" check was true even on Cancel.
   Fixed: `ItemDialog.confirmed` flag, set only in `apply()`
   (runs on OK only); Add/Edit item now check the flag.
2. **`_read_form` stripped only $, €, £ from formatted prices.**
   A VND/JPY price ("1,500,000 ₫") would have failed to parse
   back to a number on Save. Fixed: strip everything except
   digits, `.` and `-` with a regex (all currencies).
3. **(Test hygiene)** Two sloppy assertions were rewritten
   before the test run: a tautological `or True` due-date check
   (now computes expected due = invoice date + 30 days) and a
   leftover `if False else` ternary in the get_customer check.

## Pricing / licensing
Free (Store) — Pro $9.99 one-time, offline licence key.
Key: `INVOICE-` + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): `INVOICE-00000000`.

## Store status
- **Not yet submitted — and NOT to be submitted by this task.**
  Name "Offline Invoice Generator" has NOT been
  availability-checked on Partner Center — check it when
  creating the draft (the plain "Offline PDF Toolkit" name was
  taken, so do not assume this one is free).
- No GitHub push, no workflow change in this task (per order:
  build + verify local only). When it ships: add the 8th matrix
  entry to `00_MSIX_Packaging/build-store.yml` (`app_dir:
  18_InvoiceGen`, `exe_name: InvoiceGen`, `app_id:
  ChungTran.OfflineInvoiceGenerator`, `display_name: "Offline
  Invoice Generator"`).

## Honest limits
- 1 currency per invoice (USD, EUR, GBP, AUD, CAD, JPY, VND;
  default USD, changeable). No multi-currency invoices.
- 1 flat tax rate per invoice — no compound tax, no tax-on-tax,
  no regional/VAT rules. Tax is computed per line at the single
  rate, rounded half-up to the currency's minor unit.
- No recurring invoices, no expense tracking, no stock/inventory.
- PDF has no rendered preview inside the app — export and open
  the PDF to check it (the app validates the invoice before
  exporting).
- Data file is a single local JSON (`data.json` next to the app);
  no sync, no backup inside the app.
- Free: 3 invoices per calendar month (counted by invoice date),
  Classic template only. Pro: unlimited + 3 templates +
  logo/signature + batch export.
