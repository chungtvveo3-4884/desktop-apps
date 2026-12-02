# CSV Splitter & Cleaner v1.0.0

Split large seller product CSVs into import-sized chunks and clean
the structure — encoding/BOM repair, mojibake repair, whitespace
normalisation, empty-row/empty-column removal, duplicate removal
by SKU, and required-column checks per marketplace preset
(Shopify / Etsy / Amazon / Generic).

Runs fully offline. Your files never leave your computer.
No account, no subscription. Python standard library only.

## Run

    python3 app.py

Demo mode (for Store screenshots):

    python3 app.py --screenshot good|bad|pro

## Free vs Pro

- **Free:** 1 file at a time, up to 500 rows, Generic preset only
  (250-row chunks), core checks C01–C06 + basic clean (encoding
  fix, whitespace trim, empty-row/empty-column removal).
- **Pro ($9.99 one-time, offline licence key):** all 12 checks, all
  marketplace presets, duplicate removal by SKU, batch folder,
  unlimited rows.

Licence key format: `CSVSPLIT-` + 8 hex digits, digit-sum mod 16
== 0. Test key (screenshots only, never ship): `CSVSPLIT-00000000`.

## Checks (C01–C12)

| Code | Check |
|------|------------------------------|
| C01 | File encoding (UTF-8 / BOM / Windows-1252) |
| C02 | Mojibake — broken accents (UTF-8 read as Windows-1252) |
| C03 | Duplicate rows (by SKU, or whole-row without SKU) |
| C04 | Required columns for the preset |
| C05 | Empty rows |
| C06 | Empty columns (empty header + no values) |
| C07 | Extra whitespace in cells |
| C08 | Header problems (duplicate / empty headers) |
| C09 | File needs splitting (rows > chunk size) |
| C10 | Missing values in required columns |
| C11 | Inconsistent row width |
| C12 | Delimiter (comma / semicolon / tab / pipe) |

## Presets

| Preset | Required columns | Chunk size |
|--------|------------------|------------|
| Generic | — | 1,000 rows |
| Shopify | Title, Vendor, Type | 1,000 rows |
| Etsy | title, price, quantity | 250 rows |
| Amazon | SKU, Title, Price | 1,000 rows |

Chunk sizes are app presets chosen for safe imports, NOT official
platform limits — Shopify and Etsy do not publish a hard row cap.

## Honest limits

- CSV/TSV only — no Excel (.xlsx) in v1.0.
- The app never changes the *content* of a cell (prices,
  descriptions and titles stay exactly as typed, apart from
  whitespace and mojibake repair). It never invents a missing
  value, a missing column or a SKU — those stay flagged for a
  human to fill in.
- A named column is kept even when all its values are empty; only
  a column with an empty header AND no values is dropped.
- Duplicate detection uses the exact SKU value (after trimming);
  rows with an empty SKU are never treated as duplicates of each
  other.

## Files

- `csv_splitter.py` — engine: encoding, delimiter detection,
  checks, clean, split, licence-key validation.
- `app.py` — tkinter GUI, Free/Pro gating, `--screenshot` mode.
- `tests/make_samples.py` — generates the two sample CSVs.
- `test_desktop.py` — test suite (stdlib only, no GUI).
- `samples/sample_good.csv` — clean 8-row Shopify file, all
  checks pass.
- `samples/sample_bad.csv` — 320-row file with BOM, mojibake,
  duplicates, missing Vendor column, empty row/column,
  whitespace and a short row.
- `STORE_LISTING.md`, `BUILD_REPORT.md`, this file.

## Tests

    python3 test_desktop.py
    # 111/111 PASS (02/12/2026)
