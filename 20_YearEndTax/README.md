# Year-End Sales & Tax Summary (v1.0)

Turn a year of marketplace CSV exports into one year-end summary —
offline, on your own computer.

## What it does

- Reads CSV exports from **Etsy** (monthly statements + Sold
  Orders), **Amazon** (Payments Transaction View), **eBay**
  (Payments Transaction report + Orders), and **Shopify** (orders
  + payouts).
- Totals by platform and by month: gross sales, shipping charged,
  sales tax collected by the marketplace, platform fees, refunds,
  net received — exact decimal arithmetic (half-up to the cent).
- **1099-K reconciliation (Pro):** the app estimates the gross
  each platform reports; type the figure from the actual Form
  1099-K and it shows the difference and the likely cause.
- **Schedule C mapping:** gross receipts, returns and allowances,
  COGS (you enter it), gross profit, commissions and fees, net
  profit — the lines you hand to your accountant.
- **Export (Pro):** PDF for your accountant, XLSX workbook, CSV.
- **State thresholds tab:** the lower 1099-K thresholds some
  states use (federal 2026: over $20,000 AND over 200 transactions).

## Free vs Pro

- **Free:** 1 platform, 1 tax year, view on screen.
- **Pro ($14.99 one-time, offline licence key):** multi-platform
  and multi-shop, PDF/XLSX/CSV export, 1099-K reconciliation.
  Key format: `YEAREND-` + 8 hex digits, digit-sum mod 16 == 0.
  Test key (screenshots only): `YEAREND-00000000`.

## How to use

1. Export your CSVs from each marketplace (Shop Manager /
   Seller Central / Seller Hub / Shopify Admin).
2. Add the files, type your shop name and the tax year, press
   **Analyse**.
3. Check the totals, enter your COGS on the Schedule C tab, and
   (Pro) type each 1099-K figure on the Reconciliation tab.
4. Export the PDF for your accountant.

## Honest limits

- **Not tax advice.** This app only totals your own CSV numbers;
  it does not compute taxable income.
- COGS is whatever you type in — the app never invents it.
- eBay exports cover at most 90 days per file, so a full year
  needs 4–5 files.
- 1099-K thresholds differ by state; the federal 2026 threshold
  is over $20,000 AND over 200 transactions — the old $600
  threshold was repealed (OBBBA) and never took effect.
- Platform fees change over time; verify before filing.
- Etsy monthly statements bundle shipping + sales tax into the
  sale amount — add the Sold Orders export for the split (the app
  merges the two by order id). Shopify orders exports have no fee
  column — add the payouts CSV for Shopify fees. Amazon's
  "marketplace withheld tax" is the same tax as the sales-tax
  columns, counted once.

## Run the tests

```
python3 test_desktop.py        # 121 checks, exit 0 = all pass
# DISPLAY=:98 python3 test_desktop.py  # +7 GUI checks under Xvfb
```

## Files

- `yearend_tax.py` — engine: parsers, aggregation, 1099-K
  reconciliation, Schedule C, PDF/XLSX/CSV export.
- `app.py` — tkinter GUI (`--screenshot good|bad|pro` demo modes).
- `tests/make_samples.py` — regenerates `samples/*.csv`.
- `tests/shoot.py` — takes the 3 Store screenshots (Xvfb :98).
- `samples/` — realistic exports for all 4 platforms.
