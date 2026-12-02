# BUILD REPORT — CSV Splitter & Cleaner v1.0.0 (02/12/2026)

## Decision
Chung ordered "Làm hết tất cả" on 02/12/2026 19:24 after the
file-15 research round. This app is candidate #2 from file 15
(`15_AppStore_TopDownloaded_2026-12-02.md`): CSV-Wizard appears
steadily in both the top-free and top-paid Business charts across
many crawls, freemium at $8 one-time (SaaSHub) selling bulk/batch
work and "data never leaves your machine". No seller-specific CSV
tool exists (split by marketplace import limits + per-marketplace
required-column checks). This build is local-only: NO GitHub push,
NO Partner Center, NO workflow change (per the build order).

## Features (12 checks C01–C12)
- Encoding: UTF-8 / UTF-8 with BOM / Windows-1252 fallback
  (the encoding Excel historically writes) — re-encoded as UTF-8.
- Mojibake repair: UTF-8 read as Windows-1252 ("CÃ  phÃª" back
  to "Cà phê"), accepted only when the round-trip succeeds.
- Duplicate removal by SKU (keep first; Pro only). Rows with an
  empty SKU are never treated as duplicates. Without a SKU
  column, whole-row dedupe.
- Required columns per preset (case-insensitive match):
  Shopify Title/Vendor/Type, Etsy title/price/quantity, Amazon
  SKU/Title/Price, Generic none.
- Empty rows dropped; empty columns dropped only when the header
  is empty AND all values are empty (a named column is kept even
  if all its values are empty — the seller may need to fill it).
- Whitespace: strip + collapse internal runs; headers
  de-duplicated (second copy renamed `Title_2`) and empty
  headers renamed `Column_N`.
- Row width: short rows padded, long rows trimmed.
- Delimiter auto-detect: comma, semicolon, tab (TSV), pipe
  (csv.Sniffer + count fallback). Output is always comma CSV.
- Split into import-sized chunks, header repeated in each file:
  Shopify 1,000 / Etsy 250 / Amazon 1,000 / Generic 1,000 rows
  (Free: fixed 250-row chunks).

## Free vs Pro
- Free: 1 file at a time, up to 500 rows, Generic preset only,
  checks C01–C06 + basic clean (encoding, whitespace, empty
  rows/columns). No dedupe.
- Pro $9.99 one-time (offline licence key `CSVSPLIT-` + 8 hex,
  digit-sum mod 16 == 0; test key `CSVSPLIT-00000000`, screenshots
  only, never ship): all 12 checks, all presets, duplicate
  removal, batch folder (via output folder + repeated runs),
  unlimited rows.

## Files
`~/workspace/your_files/TrienKhai_Vong11/14_CsvSplitter/`
- `csv_splitter.py` — engine: encoding, delimiter detection,
  12 checks, clean, split, licence-key validation.
- `app.py` — tkinter GUI, Free/Pro gating, `--screenshot` demo
  mode (good/bad/pro).
- `tests/make_samples.py` — generates the two sample CSVs.
- `test_desktop.py` — 112 assertions, stdlib only.
- `samples/sample_good.csv` — clean 8-row Shopify file, all
  12 checks PASS.
- `samples/sample_bad.csv` — 320-row file, UTF-8 with BOM:
  mojibake cell, 2 duplicate SKUs, missing Vendor column,
  1 empty row, 1 empty-header column, padded cells, 1 short
  row, empty Price + empty Title cells.
- `output/sample_bad_part1.csv` + `sample_bad_part2.csv` —
  real chunks written by the Pro demo (250 + 67 rows).
- `requirements.txt` — stdlib only.
- `STORE_LISTING.md`, `README.md`, this file.

## Verification (02/12/2026)
- `python3 test_desktop.py` — **112/112 PASS**, exit 0
  (system python3, stdlib only). Covers: key validation (valid /
  bad checksum / wrong prefix / lowercase / non-hex); encoding
  (plain UTF-8, BOM, cp1252 fallback, empty + whitespace-only
  files raise); mojibake (repair cases + non-cases: "café",
  French "Âge", plain text); delimiter detection (comma /
  semicolon / tab / pipe / single-column fallback) + quoted
  fields; header utils; cleaning (strip/collapse, empty rows,
  empty columns, named-empty-column kept, SKU dedupe incl.
  empty-SKU rule, whole-row dedupe, dedupe off, short/long rows,
  mojibake in clean, duplicate/empty header rename,
  idempotency, cell-content preservation); checks on both
  samples under Generic + Shopify + Etsy + Amazon presets;
  splitting (chunk counts, header in every chunk, 0 rows ->
  no files, round-trip reassembly); full pipeline Free vs Pro
  (row counts, stats, chunk counts, post-clean check states,
  report rendering); Free limits (501 rows blocked, Pro
  allowed, Shopify preset blocked in Free); chunk files are
  UTF-8 without BOM and re-parse all-PASS.
- **3 screenshots 1280x800, read by eye, no layout overflow,
  no clipped text:**
  `00_MSIX_Packaging/screenshots/csvsplit_free_good.png` (Free,
  6/6 PASS), `csvsplit_free_bad.png` (Free, 1 failed + 4
  warnings), `csvsplit_pro_good.png` (Pro after full clean:
  10/12 PASS, C04 FAIL + C10 WARN remain for a human).
  Shot on Xvfb display :93 with mss; venv deleted afterwards.
- Split verified by hand: part1 = 250 rows + header, part2 =
  67 rows + header, total 317 (320 − 1 empty − 2 dupes);
  mojibake cell reads "Cà phê sữa đá" in the output.

## Bugs found by tests / screenshot review — all fixed
1. **Mojibake destroyed by whitespace collapsing (real bug).**
   The broken sequence contains a non-breaking space (U+00A0 —
   part of "à" misread as "Ã ") and `_clean_cell` collapsed
   `\s+` to a regular space BEFORE repairing, so the repair
   could never match. Fixed: repair mojibake FIRST, then
   strip/collapse — in both `_clean_cell` and the row-cleaning
   loop (which had its own inline copy of the logic). The
   mojibake counter now compares `repair_mojibake(raw cell)`
   against the raw cell. Regression tests: mojibake in clean +
   pro pipeline "1 mojibake cell fixed".
2. **Test key with a bad checksum (my own test bug).**
   `CSVSPLIT-0000000F` sums to 15, not 0 mod 16. Changed to
   `CSVSPLIT-0000002E` (2 + 14 = 16).
3. **Sample design vs engine rule (sample bug, not engine).**
   The bad sample's 7th column was named "Note" with all-empty
   values; the engine deliberately keeps named columns (a
   seller may need to fill them), so C06 never fired. Fixed
   the sample: 7th header is now empty, which fires C06
   (empty column) and C08 (empty header) as designed.
4. **C09 named the preset chunk size, not the real one
   (found by screenshot review).** With a custom chunk size
   (Pro demo: Shopify preset + 250 rows), the post-clean
   message said "at most 1000 rows" while the files were
   250 max. Fixed: `analyze_bytes` takes a `chunk_size`
   override, threaded from `process_bytes` and from the GUI's
   Analyze. Regression test asserts "250 rows" in the C09
   message. Pro screenshot re-shot and re-checked by eye.

## Honest limits (also in the app footer + Store listing)
- CSV/TSV only — no Excel (.xlsx) in v1.0.
- The app never changes cell content (prices, descriptions,
  titles stay exactly as typed, apart from whitespace and
  mojibake repair) and never invents a missing value, a
  missing column or a SKU — those stay flagged (C04 FAIL,
  C10 WARN in the Pro screenshot) for a human to fill in.
- Per-preset chunk sizes are app presets chosen for safe
  imports, NOT official platform limits — Shopify and Etsy do
  not publish a hard row cap.
- Duplicate detection uses the exact SKU value after
  trimming (case-sensitive); empty SKUs are never deduped.
- The name "CSV Splitter & Cleaner" has NOT been checked /
  reserved in Partner Center yet — that step belongs to the
  submit run, out of scope for this build.
- Batch folder in Pro means repeated runs into one output
  folder (no multi-file picker in v1.0); the GUI processes
  one input file per run.
