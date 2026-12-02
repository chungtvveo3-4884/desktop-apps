# Marketplace Image Resizer

One photo in, a full set of marketplace-ready images out. Pick the
marketplaces you sell on and the app exports one correctly sized
square JPEG per marketplace — pure white background, sRGB, no
re-encoding surprises.

## Presets (verified marketplace rules, 02/12/2026)

| Preset  | Size       | Notes |
|---------|------------|-------|
| Amazon  | 2000x2000  | Pure white, JPEG q95. Amazon needs min 500 px, 1,000 px+ for zoom, product 85% of frame. |
| eBay    | 1600x1600  | Under 12 MB per file. eBay needs min 500x500, ~1,600 recommended. |
| Etsy    | 2000x2000  | Plus a second file under 1 MB (Etsy warns files over 1 MB "may not finish uploading"). |
| Shopify | 2048x2048  | Shopify recommends 2048x2048, max 5,000 px / 25 MP / 20 MB. |
| Walmart | 2200x2200  | Pure white, under 5 MB. |

## Checks (R01–R10)

The app checks the source photo before exporting: under 500 px
(Amazon/eBay minimum), transparency (flattened to white — Etsy
renders transparency as black), CMYK mode, product coverage vs the
85% Amazon rule, upscaling (source smaller than the preset),
EXIF data, source file over 12 MB, extreme aspect ratio, source
over 10,000 px, and whether the export fits the size cap.

## Free vs Pro

- **Free:** Amazon preset only, max 3 images per run, EXIF always
  stripped.
- **Pro ($9.99 one-time):** all 5 presets (Etsy makes 2 files),
  batch a whole folder, keep or strip EXIF. Unlocked in-app with an
  offline licence key (`IMGRESIZE-` + 8 hex digits, digit-sum
  mod 16 == 0).

## Honest limits

- The tool resizes, pads white and flattens transparency. It does
  **NOT** cut the product out of the photo — background removal
  needs segmentation/ML, outside stdlib + Pillow.
- The 85% coverage check is a heuristic from non-white pixel
  coverage, not a guarantee.
- Upscaling never adds detail: a source under 500 px cannot meet
  Amazon/eBay rules even after resize.
- All exports are square on pure white. eBay and Shopify do not
  require white; the pad is harmless there.

## Run

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
python3 app.py
```

Tests (no GUI, no network):

```
python3 test_desktop.py   # 130 assertions
```

Screenshots for the Store: `python3 app.py --screenshot good|bad|pro`
under Xvfb, grabbed at 1280x800.

## Files

- `image_resizer.py` — engine: presets, analysis, 10 checks, export.
- `app.py` — tkinter GUI, Free/Pro gating, `--screenshot` demo mode.
- `tests/make_samples.py` — generates the 5 sample images.
- `test_desktop.py` — 130 assertions.
- `samples/` — generated samples (good/bad/noisy/EXIF/rotated).
- `requirements.txt`, `STORE_LISTING.md`, `BUILD_REPORT.md`.
