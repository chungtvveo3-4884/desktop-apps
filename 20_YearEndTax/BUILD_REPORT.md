# BUILD REPORT — Multi-Platform Year-End Sales & Tax Summary v1.0

File 16 candidate #1. Pro $14.99 one-time. Folder `20_YearEndTax/`.
Built 2026-12-03. Test suite: **128 checks PASS, 0 failed**
(121 engine checks + 7 GUI checks under Xvfb :98).

## What it does

- Parses CSV exports from **Etsy** (monthly statements + Sold
  Orders, merged by order id), **Amazon** (Payments Transaction
  View, CSV or tab-delimited), **eBay** (Payments Transaction
  report + Orders), **Shopify** (orders + payouts).
- Totals by platform/month: gross sales, shipping charged, sales
  tax collected by the marketplace (separate — not income),
  platform fees, refunds, net received. Decimal ROUND_HALF_UP.
- 1099-K reconciliation (Pro): computed gross vs the form figure
  → MATCH / COMPUTED HIGHER / COMPUTED LOWER / NO FORM, $0.01
  tolerance, with the likely cause in the note.
- Schedule C mapping: L1 gross receipts, L2 returns, L3, L4 COGS
  (typed by the seller), L5, L6, L7, L10 commissions/fees, L48
  other expenses, L31 net profit.
- Export PDF (reportlab, accountant-ready), XLSX (openpyxl:
  Summary / Monthly / Schedule C / 1099-K), CSV (stdlib).
- State thresholds tab: lower 1099-K thresholds by state, with
  the VT/MD/VA conflicts flagged. Federal 2026: over $20,000 AND
  over 200 transactions (OBBBA repealed the $600 rule — the app
  never presents $600 as the current threshold).

## Hand-checked totals (tax year 2026, all 4 platforms merged)

| Platform | Gross | Ship | Tax | Fees | Refunds | Net | Est. 1099-K |
|----------|-------|------|-----|------|---------|-----|-------------|
| Etsy     | 204.94 | 29.00 | 16.40 | 28.79 | 37.39 | 167.76 | 212.95 |
| Amazon   |  89.98 | 13.00 |  8.24 | 12.50 | 37.79 |  52.69 |  73.43 |
| eBay     | 139.98 |  8.50 | 11.20 | 18.20 | 62.49 |  67.79 |  97.19 |
| Shopify  |  89.98 | 13.00 |  7.20 |  4.10 | 37.39 |  61.49 |  72.79 |
| **TOTAL**| **524.88** | **63.50** | **43.04** | **63.59** | **175.06** | **349.73** | **456.36** |

January total: gross 174.95, ship 28.50, tax 14.40, fees 21.62,
refunds 0, net 181.83, est 217.85. Schedule C (COGS 100, shipping
paid 25, other expenses 10): L1 588.38, L2 175.06, L3 413.32,
L4 100.00, L5 313.32, L7 313.32, L10 63.59, L48 35.00, L31 214.73.
Etsy statement-only (no Sold Orders): gross 250.34, net 184.16,
est 212.95. PDF export read back with pypdf (contains 524.88,
"Schedule C", 212.95, shop name); XLSX verified with openpyxl
(Summary total gross 524.88, net 349.73, Schedule C L31 214.73).

## Model decisions (verified consistent)

- **gross_sales = sale rows only; refunds are a separate
  magnitude** (Schedule C style: L1 = gross + shipping, L2 =
  refunds). An early hand-check error subtracted refunds from
  gross and was corrected — the engine was right.
- Amazon "marketplace withheld tax" is the same tax as the
  sales-tax columns — counted ONCE as tax, never added to fees.
- Etsy statement bundles shipping + sales tax into the sale
  amount; the Sold Orders export supplies the split (warning
  shown when only the statement is loaded).
- Shopify orders exports have no fee column; fees come from the
  payouts CSV (warning shown when only orders are loaded).
- eBay export limited to 90 days per file (stated in the app).

## Bugs found + fixed (engine)

1. `_read_rows` returned rows keyed by the export's ORIGINAL
   headers ("Date") while `_pick` looked up normalised keys
   ("date") — every parser skipped all rows with "missing date".
   Fixed by re-keying each row with normalised headers.
2. Shopify multi-line orders: the 2nd line-item row created a
   zero-amount transaction, inflating sale_count/transactions.
   Fixed by skipping non-first rows of an order entirely.
3. Etsy merge failed silently: statement order IDs are
   "Order #1001" vs Sold Orders "1001". Fixed with
   `_norm_order_id()` (strips "Order #"/leading "#"; keeps
   dashes in Amazon/eBay IDs).
4. Test-file bug (twice): `PASSED += 1` inside test functions
   without `global PASSED` → UnboundLocalError.
5. My own hand-math errors in sample docstrings/tests (Etsy
   merged shipping/tax, Amazon fees/refunds, Shopify net, and
   the gross-vs-refunds model) — corrected against the engine's
   consistent Schedule C model; the engine was right.

## Bugs found + fixed (GUI, from screenshot review)

6. **Free limit kept the wrong platform.** With Etsy + eBay
   files, Free analysed eBay (alphabetically first) instead of
   Etsy (the file added first). Fixed: platforms are kept in
   file-add order. Regression test added (`test_gui_free_limit`).
7. **Layout overflow at 1280x800.** The export bar + honest-
   limits footer were pushed below the fold (total 817 px).
   Fixed by trimming table heights (files 5→3 rows, tab trees
   5→4) and paddings; recon notes shortened to one line per
   platform (full explanation stays in the engine note and in
   the exported PDF). All 3 screenshots re-checked by eye.

## Files

- `yearend_tax.py` (~700 lines) — engine.
- `app.py` — tkinter GUI, Free/Pro gating, `--screenshot
  good|bad|pro` demo modes.
- `test_desktop.py` — 128 checks (run `python3
  test_desktop.py`; GUI part needs a display, e.g. Xvfb).
- `tests/make_samples.py`, `tests/shoot.py` (Xvfb :98),
  `samples/` (6 realistic exports for all 4 platforms + 1 bad
  file).
- `requirements.txt` — reportlab==5.1.3, openpyxl==3.1.5
  (pypdf + mss are test-only, not shipped).
- `STORE_LISTING.md`, `README.md`, `BUILD_REPORT.md`.

## Screenshots (1280x800, checked by eye)

- `00_MSIX_Packaging/screenshots/yearend_free_good.png` — Free,
  Etsy 2026: gross $250.34, net $184.16, est. 1099-K $212.95.
- `00_MSIX_Packaging/screenshots/yearend_free_bad.png` — Free,
  Etsy + eBay + bad file: Etsy analysed, eBay skipped (limit),
  bad file + statement warning on the Warnings tab.
- `00_MSIX_Packaging/screenshots/yearend_pro_good.png` — Pro,
  4 platforms, TOTAL $524.88, 1099-K tab showing Etsy MATCH.

## Licence key

Prefix `YEAREND-` + 8 hex, digit-sum mod 16 == 0. Test key
`YEAREND-00000000` (screenshots only, never ship).

## Honest limits (in the app, the listing and the README)

Not tax advice; does not compute taxable income — only totals
the seller's own CSV numbers. COGS is whatever the seller types
in. eBay exports cover max 90 days per file. 1099-K thresholds
differ by state. Platform fees change over time.

## MSIX notes (for the packaging step)

- Runtime deps: reportlab + openpyxl only (installed from
  requirements.txt). No extra_data, no ffmpeg, no fonts.
- GUI is tkinter; entry point `app.py`. Version 1.0.2.0 pattern
  as the other apps.
