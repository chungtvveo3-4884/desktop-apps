# Photo Library Sorter + Duplicate Cleaner — v1.1.0

Offline Windows desktop app (Python 3, tkinter + Pillow only, no network).
Finds exact duplicates (SHA-256) and similar photos (perceptual dHash),
sorts photos into `YYYY/MM` folders by EXIF date, and deletes safely
(move to `_trash` with undo — never permanent).

**v1.1.0 (02/12/2026) adds an "All file types" scan mode:** exact
duplicates by SHA-256 for every file type (PDF, DOCX, ZIP, MP3, ...),
plus name+size "possible duplicate" hints. Images still use dHash for
similarity and EXIF for sort dates. **Free update for Pro v1 owners —
existing `PHOTOSORTER-` keys keep working, no new purchase needed.**
The MSIX package submitted later for this version will be 1.1.0.0
(the manifest version is set at packaging time, not in the code).

## Features

- Scan one or more folders (recursive). Formats: `.jpg .jpeg .png .webp
  .bmp .tif/.tiff`.
- **Exact duplicates** — SHA-256 file hash.
- **Similar photos** — dHash (grayscale, 9x8, adjacent-pixel comparison);
  Hamming distance <= 5 counts as similar.
- **All file types mode (v1.1.0)** — toggle "All file types" to scan
  every file, not just images: exact duplicates by SHA-256 for any
  type (PDF, documents, archives, audio, video, ...), with a file-type
  column in every group. A third tab, **Possible duplicates**, lists
  files with the same name AND the same size but different content —
  a hint to review, not a proven duplicate (files already proven
  exact are never listed there). Non-image files sort by their
  modification date into `YYYY/MM`; images still sort by EXIF date.
  Folders named `_trash` are never re-scanned.
- Groups show dimensions, file size and date; auto-select keeps the
  largest/newest file per group (you can change the selection).
- **Sort into YYYY/MM folders** by EXIF DateTimeOriginal (fallback: file
  modification time), with a full preview of moves before applying.
- Thumbnail grid; click a thumbnail to view it larger.
- **Safe delete** — files move to `_trash` under the app folder with a
  JSON undo log; **Undo** restores up to 50 actions.
- **Export report** (TXT or CSV) of all groups found.
- **Free vs Pro:** Free scans and shows groups (view-only). Pro ($14.99
  one-time) unlocks Delete and Sort.

## Licence (Pro)

Pro is unlocked with an offline licence key stored in `licence.txt` next to
the app. A valid key looks like `PHOTOSORTER-XXXXXXXX` — 16 characters
total, `PHOTOSORTER-` + 8 hex characters whose digit values sum to a
multiple of 16. Enter it via **Enter licence key** in the app.

Real keys are issued manually after purchase (email the buyer a key after
their payment is confirmed). There is no licence server and no online
activation — the app never contacts the internet.

## How to run

```bat
pip install -r requirements.txt
python app.py
```

## Tests

```bat
python tests\run_tests.py
```

Generates 8 test photos (2 byte-identical duplicates, 1 resized copy,
1 recompressed copy, 3 unique photos, 1 photo with an EXIF date) and
15 mixed test files (identical PDF/DOCX/ZIP/MP3 pairs, 2 same-name
same-size different-content files, 2 unique files with fixed mtimes,
3 photos) and checks: exact group of 2, similar group with the
resized/recompressed copies, no false grouping of uniques, EXIF sort
preview to `2021/05`, delete-to-trash + undo, licence validation,
report export, headless import of `app.py`, plus v2: exact groups for
PDF/DOCX/ZIP/MP3, dHash similarity still working in all-mode, the
name+size possible group (and exact members never listed there),
images-only mode seeing only the 3 photos, mtime sort for non-images
(`2023/08`, `2024/01`) including a real apply, EXIF still winning for
images in all-mode, undo of a deleted PDF, and reports carrying the
mode + possible groups + file-type column. **47/47 tests pass
(02/12/2026)** — 21 v1 tests + 26 v2 tests.

## Build a Windows .exe (on Windows, with PyInstaller)

```bat
pip install pyinstaller
pyinstaller --onefile --windowed --name PhotoSorter app.py
```

The `.exe` lands in `dist\PhotoSorter.exe`. Ship it together with
`licence.txt` handling: the app reads/writes `licence.txt` and `_trash`
next to the executable (or next to `app.py` when run from source).
Test the exe on a clean Windows VM before publishing.

## Package as MSIX (Microsoft Store)

1. Build the `.exe` with PyInstaller as above.
2. Install the **MSIX Packaging Tool** (free, from the Microsoft Store)
   on a clean Windows machine/VM.
3. In the tool: **Application package** → point it at the exe installer
   (or package the exe directly), fill in the identity (Publisher name
   must match your Store account), version **1.1.0.0** (v1.1.0 of the app).
4. Or use the command line: `MakeAppx pack /d <staging-folder> /p
   PhotoSorter.msix` after laying out the exe + assets in the staging
   folder with an `AppxManifest.xml`.
5. Upload the `.msix` in Partner Center. Microsoft signs and hosts it.

Store listing copy is in `STORE_LISTING.md`. Price: $14.99 one-time.
Free version = same package with Pro features locked until a licence
key is entered (no separate free build needed).
