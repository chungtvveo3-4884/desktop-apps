# Seller Toolkit

Eight seller tools in one app, one Pro key. A bundle of the eight
standalone seller apps — Amazon QA, eBay QA, Etsy QA, Shopify QA,
Image Resizer, CSV Splitter, Invoice Generator, Etsy Calc — merged
into a single tabbed desktop app.

## What it is

| Tab | Tool | Checks / scope | Standalone app |
| --- | --- | --- | --- |
| Amazon QA | Listing QA | 30 checks | Amazon Listing QA ($9.99) |
| eBay QA | Listing QA | 30 checks | eBay Listing QA ($9.99) |
| Etsy QA | Listing QA | 36 checks | Etsy Listing QA ($9.99) |
| Shopify QA | CSV QA | 35 checks | Shopify CSV QA ($9.99) |
| Images | Image resize | 5 presets | Product Image Resizer ($9.99) |
| CSV | CSV clean + split | 12 checks, 4 presets | CSV Splitter & Cleaner ($9.99) |
| Invoices | PDF invoices | 3 templates | Invoice Generator ($9.99) |
| Etsy Calc | Profit math | 4 fee layers | Etsy Profit Calculator ($7.99) |

Bought separately: **$77.92**. Bundle Pro: **$24.99 one-time**.
The standalone apps keep selling separately; each tool keeps the
limits of the app it came from.

## Free vs Pro ($24.99 one-time, offline licence key)

Free runs every tool at its original Free level:

- **QA tools:** the 10 core checks each + basic auto-fix.
- **Images:** Amazon preset only, up to 3 images per run, EXIF always
  stripped.
- **CSV:** Generic preset only, up to 500 rows, 6 core checks.
- **Invoices:** 3 invoices per calendar month, Classic template only.
- **Etsy Calc:** one calculation at a time, full fee breakdown.

Pro unlocks everything in all 8 tools: all 30 + 30 + 36 + 35 checks,
full auto-fix, all 5 image presets with EXIF control, all CSV presets
with no row limit, unlimited invoices with all 3 templates and batch
export, Etsy Calc scenarios, 3-price compare and batch CSV.

Activate with a key like `SELLTOOL-XXXXXXXX` (8 hex characters; the
digit sum must be a multiple of 16). The key is stored in
`licence.txt` next to the app — no internet check, no expiry.

## Run

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python app.py
```

Requirements: `Pillow`, `reportlab` (PDF invoices). Test-only:
`pypdf`, `mss` (screenshots).

## Tests

```bash
python3 tests/run_tests.py        # 44 tests; GUI smoke test needs a display
```

Under Xvfb: `DISPLAY=:97 python3 tests/run_tests.py`.

## Screenshots (demo mode)

```bash
python app.py --screenshot <out.png> good   # Amazon tab, good sample
python app.py --screenshot <out.png> bad    # Etsy tab, bad sample
python app.py --screenshot <out.png> pro    # Shopify tab, Pro + full fix
```

## Files

- `app.py` — tabbed tkinter GUI + shared licence key + demo mode.
- `amazon_qa.py`, `ebay_qa.py`, `etsy_listing_qa.py`,
  `etsy_desktop.py`, `shopify_qa.py`, `image_resizer.py`,
  `csv_splitter.py`, `invoice_gen.py`, `etsy_calc.py` — engines copied
  verbatim from the standalone apps (imports only).
- `samples/` — sample files reused from the original apps.
- `tests/` — integration tests (44).
- `STORE_LISTING.md`, `BUILD_REPORT.md`.

## Honest limits

- Every tool keeps the limits of its original app (see each tab's
  footer line). The bundle changes nothing about the checks.
- Etsy QA link-liveness check (X04) needs internet; without it, links
  are reported as unchecked, not as broken.
- Image Resizer strips EXIF in Free; Pro can keep it. HEIC input needs
  `pillow-heif` (not bundled).
- The app is a bundle, so the finished MSIX will be large (~60–70 MB)
  — that is a packaging note, not a runtime problem.
