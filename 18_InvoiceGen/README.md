# Offline Invoice Generator v1.0.0

Offline invoice PDFs for freelancers and micro-sellers. Customers +
invoices in local JSON, PDF export with reportlab. No account, no
cloud, no subscription.

## Run

```bat
python app.py
```

Requires Python 3.11+ and the packages in `requirements.txt`
(`pip install -r requirements.txt`). Data is stored in `data.json`
next to the app; invoices export to PDF anywhere you choose.

## Free vs Pro

- **Free:** 3 invoices per calendar month, Classic PDF template.
- **Pro ($9.99 one-time):** unlimited invoices, Classic + Modern +
  Minimal templates, logo/signature text on the PDF, batch export
  of all invoices to PDF.

Pro unlocks with an offline licence key: `INVOICE-` + 8 hex digits,
digit-sum mod 16 == 0. Test key for screenshots only (never ship):
`INVOICE-00000000`.

## Honest limits

- 1 currency per invoice (USD, EUR, GBP, AUD, CAD, JPY, VND).
- 1 flat tax rate per invoice — no compound tax, no regional tax.
- No recurring invoices, no expense or stock tracking.
- The app makes simple invoices offline, nothing else.

## Files

- `invoice_gen.py` — engine: money (Decimal), customers, invoices,
  totals, validation, JSON store, PDF export (reportlab).
- `app.py` — tkinter GUI, Free/Pro gating, `--screenshot` demo mode.
- `tests/make_samples.py` — generates the two sample stores.
- `test_desktop.py` — 94 assertions; run with the venv Python:
  `venv/bin/python test_desktop.py` (reportlab + pypdf needed).
- `samples/sample_good.json` — 1 business, 2 customers, 1 invoice.
- `samples/sample_limit.json` — 3 invoices in December 2026
  (Free monthly limit reached).
- `requirements.txt` — reportlab==5.1.3 (pypdf/mss are test-only).
- `STORE_LISTING.md`, `BUILD_REPORT.md`.

## Screenshots

1280x800, in `00_MSIX_Packaging/screenshots/`:
`invoice_free_good.png`, `invoice_free_bad.png`,
`invoice_pro_good.png` — all visually checked, no overflow.
