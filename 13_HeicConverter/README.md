# HEIC to JPG Converter — README

Offline desktop app that converts iPhone HEIC/HEIF photos to JPG in
one click — drag files or a whole folder in, get JPGs named after the
originals, with the photo date kept.

## What it does

- Converts **HEIC/HEIF** (`.heic`, `.heif`) to JPEG at quality
  **q85 / q92 / q95** (default q92).
- **Keeps EXIF** (date taken, camera) in the JPG when asked; Pro can
  also strip it.
- **Names outputs after the originals** (`photo.heic` →
  `photo.jpg`) and never overwrites: a taken name becomes
  `photo (1).jpg`, `photo (2).jpg`, …
- **Honours the orientation tag**, so the JPG comes out upright.
- **Reports per file**: converted / failed / skipped, with the reason
  for every file that did not convert (corrupt file, Free limit,
  Pro-only format).
- **Batch a whole folder** (recursive) in Pro.

## Free vs Pro

- **Free:** 3 images per run, HEIC/HEIF only, EXIF always kept.
- **Pro ($9.99 one-time):** batch whole folders, keep or strip EXIF,
  PNG/TIFF to JPG as well.

Licence key format: `HEIC2JPG-` + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): `HEIC2JPG-00000000`.

## Run

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python app.py                  # GUI
.venv/bin/python app.py --screenshot good|bad|pro   # demo mode (Store screenshots)
.venv/bin/python test_desktop.py         # test suite (65 assertions)
```

## Honest limits

- **One way only** — no JPG to HEIC conversion.
- A **10/16-bit HEIC source becomes 8-bit JPG**, so its colour range
  can narrow. The app notes this on the affected file; it does not
  pretend the output keeps the full range.
- **Conversion only** — the app never edits image content: no crop,
  resize, filter or colour change.
- HEIC files with multiple images (bursts, live photos) convert the
  main image only.
- A corrupt or truncated HEIC fails cleanly with an error row — it
  never writes a half file.

## Sources (verified 02/12/2026)

- File 13 research (`TrienKhai_Vong12/13_AppMoi_NhuCauCapThiet_
  2026-12-02.md`, #4): HEIC Convert Pro (~$4.99, free limited to
  3 images/run) in top-paid Utilities & tools; Microsoft's HEVC
  Video Extensions ($0.99) + HEIF Extensions (free) only open HEIC,
  they do not batch-convert.
- pillow-heif 1.9.0 wheel for Windows
  (`pillow_heif-1.9.0-cp312-cp312-win_amd64.whl`, 6.6 MB, bundles
  libheif) verified downloadable 02/12/2026; the Linux manylinux
  wheel was used to verify real HEIC encode/decode on this machine.
