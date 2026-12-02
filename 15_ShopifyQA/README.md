# Shopify Product QA Checker

Check a Shopify `products_export` CSV file against 35 rules before
you import it — titles, handles, descriptions, SEO fields, vendor,
type, tags, prices, SKUs, barcodes, inventory, images, variant
options and publish status — and fix the mechanical errors in one
click.

## Run

```sh
python3 app.py
```

Open a CSV export from Shopify admin (Products → Export), or load
a bundled sample. No account, no network, no Shopify API: the file
never leaves your computer.

## Free vs Pro

- **Free:** 10 core checks (S01–S10: file structure, titles,
  handles) + basic fix (trim whitespace, drop empty rows,
  normalise Handle slugs, drop duplicate header columns).
- **Pro ($9.99 one-time):** all 35 checks + full auto-fix + batch
  folder (fix every CSV in a folder at once). Unlock in-app with an
  offline licence key (`SHOPIFYQA-` + 8 hex digits, digit-sum
  mod 16 == 0). Test key for screenshots only, never ship:
  `SHOPIFYQA-00000000`.

## What the fixer does — and does not do

Mechanical fixes only: whitespace, empty rows, handle slugs,
missing handles (generated from the Title, exactly as Shopify does
on import), title/SEO trims, tag dedupe + 250 cap, stripping active
elements and broken tags from Body HTML.

It never invents a title, price, SKU, image or description.
Missing prices, duplicate SKUs, compare-at prices below the price,
invalid image URLs, invalid statuses and empty descriptions stay
flagged for you to decide.

## Honest limits

- Checks a CSV export file only. No Shopify API, no storefront or
  theme check, no image download — only the image URLs are checked.
- A barcode is checked for shape (8/12/13/14 digits) only, not
  against a GTIN registry.
- SEO length limits (70 / 160 characters) are Google display
  best practice, not Shopify rules.

## Tests

```sh
python3 test_desktop.py
```

Regenerates the samples, then runs the full suite (parse, all 35
checks on both samples, targeted boundary tests, fixer behaviour
including idempotency and no-invention assertions, licence keys).
Exit 0 = all pass.

## Files

- `shopify_qa.py` — engine: CSV parsing, 35 checks, auto-fix.
- `app.py` — tkinter GUI, Free/Pro gating, demo modes
  (`--screenshot good|bad|pro`).
- `test_desktop.py` — test suite. `tests/make_samples.py` —
  sample generator.
- `samples/sample_good.csv` — 4 products, all 35 checks pass.
- `samples/sample_bad.csv` — 9 products, fires every check except
  the file-structure checks S01–S04 (discrimination).
- `STORE_LISTING.md` — the Microsoft Store listing copy.
- `BUILD_REPORT.md` — build report: check list + rule sources,
  test results, screenshots, limits, bugs found and fixed.
