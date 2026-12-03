# Seller Toolkit — Build report

**App:** Seller Toolkit v1.0.0 — bundle of 8 seller tools, 1 Pro key.
**Price:** Free; Pro $24.99 one-time (`SELLTOOL-` licence key).
**Built:** 2026-12-03. **Folder:**
`~/workspace/your_files/TrienKhai_Vong11/22_SellerToolkit/`
**Spec:** file 16 §#3
(`~/workspace/your_files/TrienKhai_Vong12/16_AppMoi_Vong3_2026-12-03.md`).

## What was built

One tabbed tkinter app (`app.py`, ~1,830 lines) with 8 tabs, one
shared licence key, and a Free/Pro tier per tool. **No new engine was
written** — every check, fix, export and calculation comes from the
standalone apps' engines, copied verbatim.

## Engines merged (all copied verbatim, imports only)

| File in this folder | Source (original app) | What it does |
| --- | --- | --- |
| `amazon_qa.py` | `08_AmazonQA/amazon_qa.py` | 30 listing checks + fix |
| `ebay_qa.py` | `09_EbayQA/ebay_qa.py` | 30 listing checks + fix |
| `etsy_listing_qa.py` | `03_EtsyQADesktop/etsy_listing_qa.py` | Etsy check data (X01–X05 + labels) |
| `etsy_desktop.py` | `03_EtsyQADesktop/app.py` (check-runner half only: `ENGINE_CHECK_INFO`, `DESKTOP_CHECK_INFO`, `FREE_CODES`, `_parse_listing`, `RISKY_WORDS`, `_check_x01`–`_check_x05`, `_desktop_checks`, `run_checks`, `score`) | 36 Etsy checks |
| `shopify_qa.py` | `15_ShopifyQA/shopify_qa.py` | 35 CSV checks + fix |
| `image_resizer.py` | `10_ImageResizer/image_resizer.py` | 5 presets, EXIF, size caps |
| `csv_splitter.py` | `14_CsvSplitter/csv_splitter.py` | 12 checks, 4 presets, split |
| `invoice_gen.py` | `18_InvoiceGen/invoice_gen.py` | Store, invoices, PDF export |
| `etsy_calc.py` | `19_EtsyCalc/etsy_calc.py` | 4 fee layers, breakeven, compare, batch |

Diff-verified: every copied file is identical to its source except
`etsy_desktop.py`, which is the extracted check-runner half (GUI and
licence parts removed, new docstring).

## Samples (16 files, reused from the original apps)

`amazon_good/bad.txt`, `ebay_good/bad.txt`, `etsy_good/bad.txt`,
`shopify_good/bad.csv`, `image_good.png`, `image_bad.png`,
`image_exif.jpg`, `csv_good/bad.csv`, `invoice_sample.json`,
`invoice_limit.json`, `calc_good/bad.txt`.

## Tests — 44/44 PASS

`python3 tests/run_tests.py` (venv: Pillow 13.0.0, reportlab 5.1.3,
pypdf 7.2.0, mss 10.2.0; GUI smoke test under Xvfb :97).

Verified by running code, not by claims:

- **Licence:** `SELLTOOL-00000000` valid; bad checksum, wrong prefix,
  empty all invalid; lowercase accepted.
- **Amazon:** good 30 rows 0 FAIL/0 WARN; bad 12 FAIL/11 WARN; full
  fix → 1 FAIL/2 WARN (27/30 pass).
- **eBay:** good 0/0; bad 11 FAIL/10 WARN; full fix → 3 FAIL/7 WARN
  (20/30 pass).
- **Etsy:** good Pro 36 rows 0 FAIL/1 WARN (X02: tag phrase "soy
  candle" also in the title — a real warning in the original sample);
  bad Free 10 rows 5 FAIL.
- **Shopify:** good 35 rows 0/0; bad 14 FAIL/17 WARN; full fix →
  9 FAIL/14 WARN (12 checks return to PASS).
- **Images:** good 2400 px, Amazon preset 0/0; export writes JPEG;
  `export_all` writes 6 files (Etsy yields 2).
- **CSV:** bad 320 rows, 12 checks, 2 FAIL/6 WARN; Free blocks
  >500 rows and non-Generic presets.
- **Invoice:** sample totals subtotal $1,050.00 + tax $105.00 =
  $1,155.00; PDF export valid (pypdf reads INV-0001, "1,155.00");
  limit sample (3 invoices, Dec 2026) → limit reached.
- **Etsy Calc:** good sample net $12.39, margin 41.31%, breakeven
  $16.30, suggested $29.22 (matches the standalone app's verified
  numbers exactly); bad sample net −$10.03; compare 3 prices and
  batch CSV verified.
- **GUI smoke:** 8 tabs in order, FREE label, Pro refresh updates all
  tabs.

## Screenshots — 3/3 taken, eye-checked

1280×800, Xvfb :97, in
`~/workspace/your_files/TrienKhai_Vong11/00_MSIX_Packaging/screenshots/`:

1. `selltool_free_good.png` — Amazon tab, Free, good sample, all 10
   core checks PASS.
2. `selltool_free_bad.png` — Etsy tab, Free, bad sample, 5 FAIL rows
   in red with the full detail line.
3. `selltool_pro_good.png` — Shopify tab, Pro, bad sample + full
   auto-fix applied, batch folder unlocked.

Three different tabs visible across the three images (Amazon, Etsy,
Shopify). Footer bundle text fully visible in all three.

## Integration bugs found and fixed

1. **Invoice Free limit always blocked (app bug).**
   `invoice_gen.free_limit_reached()` returns a **tuple**
   `(reached, used)`, not a bool. The GUI tested the tuple's
   truthiness, so Free users could never create an invoice. Fixed:
   unpack the tuple (`reached, _used = ...`). Covered by
   `test_free_limit`.
2. **Image export "ok" key does not exist (test + GUI bug).**
   `image_resizer.export_preset` / `export_all` report success by
   returning dimensions/byte counts — there is no `"ok"` key. The
   GUI's export counter and the tests both read `r.get("ok")` and
   counted 0. Fixed: count results whose `path` file exists.
   Covered by `test_export_preset_writes_jpeg` /
   `test_export_all_five_presets`.
3. **Etsy good sample has 1 real WARN (test expectation wrong).**
   X02 warns that tag phrase "soy candle" also appears verbatim in
   the title. The test expected 0 WARN; corrected to (0 FAIL, 1 WARN)
   and score (35, 36, 0, 1). No engine change — the sample is the
   original app's sample.
4. **Footer clipped at 800 px (layout).** The first screenshots cut
   the two-line footer in half. Fixed by shortening the results
   tables (11→9 rows, Shopify 13→10) and the Etsy paste box (10→8
   lines). Re-shot and verified.
5. **Long status lines ran off the right edge (layout).** The
   Shopify "Fixed: …" line and the Etsy instruction label overflowed
   1280 px. Fixed with a word-boundary `short_status()` helper (150
   chars + "…") and a shorter label. Re-shot and verified.
6. **Check column truncated long Etsy labels.** Widened Check
   300→330 px, narrowed Details 440→410 px. Empty detail line now
   reads "No problem found." instead of "A01 —".

## Bundle pricing note

The spec (§#3) estimated the eight apps at "~$60 bought separately".
The actual Store prices are 7 × $9.99 + 1 × $7.99 (Etsy Calc) =
**$77.92**, so the listing states $77.92, not ~$60. Bundle Pro is
$24.99 — a $52.93 saving. The standalone apps keep selling separately
at their own prices; nothing about them changes.

## Known notes (not defects)

- **Size:** the finished MSIX will be large (~60–70 MB) because it
  carries 8 engines + Pillow + reportlab. Packaging concern only;
  runtime is unaffected.
- Etsy QA link-liveness check (X04) needs internet; offline it reports
  links as unchecked, not broken.
- HEIC input needs `pillow-heif`, not bundled (same as the standalone
  Image Resizer).
- Test key `SELLTOOL-00000000` is for screenshots only; never ship it.
- `requirements.txt` lists only the runtime deps (Pillow, reportlab);
  `pypdf` and `mss` are test/screenshot-only.

## Not done (out of scope, per task)

No GitHub push, no Partner Center, no workflow edits, no changes to
the original 8 apps. MSIX packaging is the parent agent's step.
