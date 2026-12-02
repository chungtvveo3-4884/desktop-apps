# BUILD REPORT — Photo Library Sorter + Duplicate Cleaner

## v1.0 (30/11/2026) — baseline, already submitted to the Store
- Engine (`core.py`): exact duplicates by SHA-256, similar photos by
  dHash (Hamming ≤ 5, transitive via union-find), EXIF DateTimeOriginal
  sort into `YYYY/MM` (fallback: mtime), safe delete to `_trash` + JSON
  undo log (max 50 entries), offline licence key `PHOTOSORTER-` + 8 hex
  (digit-sum mod 16 == 0).
- GUI (`app.py`, tkinter + Pillow): folder list, Scan, exact/similar
  tabs with thumbnails + preview, auto-select (keeper = largest/newest),
  sort preview dialog, export TXT/CSV. Free = view-only; Pro $14.99
  unlocks Delete + Sort.
- Tests: 21/21 PASS (8 generated photos: exact pair, resized +
  recompressed similar copies, 3 uniques, 1 EXIF-dated photo).
- Submitted 30/11/2026 23:36, Product ID 9PCMZHR4VN9D, "In certification"
  as of the 02/12/2026 14:22 check. MSIX v1.0.2.0.

## v2 — v1.1.0 (02/12/2026): "All file types" mode
Done in this folder only. No GitHub push, no Partner Center change, no
workflow change (per task scope).

### What changed
- `core.py` (VERSION 1.1.0):
  - `scan(folders, mode="images"|"all", progress=None)` — default
    `"images"` preserves v1 behaviour exactly. `"all"` collects every
    file; both modes skip folders named `_trash` so trashed files are
    never re-scanned.
  - Exact duplicates by SHA-256 now cover ANY file type in all-mode.
  - Similar groups stay images-only (dHash), excluding exact members.
  - NEW `possible` groups: same file name (case-insensitive) AND same
    size but different content — a review hint, not a proven duplicate.
    Files already in an exact group are never listed as possible.
  - NEW `file_info()` / `file_type()` (Image/PDF/Document/Archive/
    Audio/Video/Other); `image_info()` kept as an alias. Non-images
    carry width/height 0, date = mtime, date_source = "mtime".
  - `sort_plan()` unchanged in code — it already sorts by `info["date"]`,
    which is EXIF for images and mtime for everything else (docstring
    updated to say so).
  - Reports: TXT gains Version + Mode + "Possible duplicate groups" and
    a POSSIBLE DUPLICATES section; CSV gains a `file_type` column.
- `app.py`:
  - Window title carries the version (`... v1.1.0`).
  - Scan-mode radiobuttons "Images only" / "All file types" (default:
    Images only) next to Scan.
  - Third notebook tab "Possible duplicates" with a warning in the
    group title ("same name + size, different content — review before
    deleting").
  - Every group row now shows a file-type column
    (`PDF | 1.1 KB | 2022-03-10 09:00`, dimensions only for images).
  - Auto-select covers possible groups too; checkbox state is shared
    per path if a file appears in two tabs.
  - Licence dialog notes "Pro v1 keys still work in v2 (free update
    for Pro owners)". Price unchanged: Pro $14.99, same key format.
- `tests/gen_files.py` (new): deterministic 15-file mixed set —
  identical PDF/DOCX/ZIP/MP3 pairs, 2 same-name same-size different-
  content `budget.xlsx` (subA/subB), unique `memo.txt` (mtime
  2023-08-15) + `clip.mp4` (mtime 2024-01-20), 3 photos copied from
  `tests/photos`.
- `tests/run_tests.py`: 26 new checks (see below).
- `screenshot_demo.py`: `--mode`, `--tab possible`, `--sort-preview`
  (opens the sort preview dialog and grabs the full 1280×800 screen),
  `DEMO_DIR` env var.
- `README.md` + `STORE_LISTING.md`: v1.1.0 noted, free-update promise
  for Pro v1 owners, MSIX for this version will be 1.1.0.0 (set at
  packaging time — manifest NOT touched here).

### Verification — tests: 47/47 PASS (02/12/2026, python3, stdlib + Pillow)
21 v1 tests unchanged and passing + 26 v2 tests:
- exact groups for PDF, DOCX, ZIP, MP3 pairs (4 groups, all-mode, 15 files)
- dHash similarity still works in all-mode (base + small + lowq group)
- exactly 1 possible group = the two `budget.xlsx`; exact members never
  listed as possible; all-mode on the pure-photo folder gives 0 possible
- images-only mode on the mixed folder finds only the 3 photos
  (0 exact, 1 similar, 0 possible); default mode is `images`
- `file_type` labels for pdf/docx/zip/mp3/mp4/jpg/unknown
- sort non-image by mtime → `2023/08` (memo.txt) and `2024/01`
  (clip.mp4), including a real `apply_sort_plan` run (files land in
  YYYY/MM, sources gone)
- EXIF date still wins for images in all-mode (2021-05-17)
- safe delete + undo of a PDF victim
- TXT report mentions "Mode: all" + "Possible duplicate groups: 1";
  CSV header has the `file_type` column
- `core.VERSION == "1.1.0"`; `app.py` still imports headless

### Verification — screenshots: 2 new, 1280×800, read by eye
Xvfb on display :89 (own display, not :99), venv with Pillow 10.2.0 +
mss (created in the app folder, deleted afterwards). Both in
`00_MSIX_Packaging/screenshots/`:
- `photosorter_v2_all_duplicates.png` — All file types mode, Exact
  duplicates tab: 4 exact groups (ZIP, DOCX, PDF + 4th below the fold),
  file-type/size/date columns, KEEP (green) / duplicate (red) labels,
  "Scanned 15 files (All file types) — 4 exact groups, 1 similar group,
  1 possible group." Layout clean, no overflow, no clipped text.
- `photosorter_v2_all_sort.png` — Pro copy (test licence key
  `PHOTOSORTER-ABCDEF05`, screenshots only), sort preview dialog open:
  "Sort preview — 15 moves (images by EXIF date, other files by
  modification date)" with the YYYY/MM plan visible — clip.mp4 →
  2024/01, data.zip → 2021/12, memo.txt → 2023/08, notes.docx → 2023/08,
  report.pdf → 2022/03, song.mp3 → 2024/06 — proving mtime-based sort
  for non-images. "Apply sort (15 moves)" button visible. Dialog
  overlaps the main window (normal modal behaviour); all dialog text
  readable, nothing clipped inside the dialog.

### Bugs found and fixed during this build
1. **Test expectation wrong, engine right** (test bug, not app bug):
   first run 46/47 — the similar group in the mixed folder is
   {base.jpg, base_small.jpg, base_lowq.jpg}, not just the two variants,
   because base.jpg has no exact twin there (unlike the photo folder,
   where it is excluded as an exact-group member). Fixed the test to
   expect the 3-member group; engine behaviour is correct and consistent
   with v1. Re-run: 47/47.
2. **Screenshot bug (first sort shot):** the Pro copy was made with plain
   `cp -r`, which reset all mtimes to copy time — every move showed
   `2026/12`, hiding the mtime-sort feature. Fixed by re-copying with
   `cp -rp` (mtimes preserved) and re-shooting. No app code involved.
3. **Screenshot polish (sort dialog):** under bare Xvfb there are no
   window decorations, so the dialog's title bar was invisible. Added a
   header label inside the *demo script only* repeating the real window
   title + the date rule; the shipped app dialog is unchanged.
4. **Grammar wart found by eye (info line):** "1 similar groups" →
   added a `_plural()` helper in `app.py`; info line now reads
   "4 exact groups, 1 similar group, 1 possible group." Re-shot the
   duplicates screenshot after the fix.
5. **Self-match pkill (process hygiene, no app impact):** `pkill -f
   "Xvfb :89"` matched the exec command's own shell and killed it
   (SIGTERM). Recovered by checking state (venv + temp copies were
   already deleted; Xvfb :89 was already down) and finishing cleanup
   with plain commands. Lesson recorded: never `pkill -f` a pattern
   that appears in your own command line.

### Honest limits (unchanged from v1, still true in v2)
- "Possible duplicates" is name+size only — two different files can
  share a name and size by coincidence; the app says so in the tab and
  the report. It never deletes anything on its own.
- Similarity (dHash) is images-only; a recompressed MP3 or a re-saved
  PDF with the same content but different bytes is NOT detected as
  similar — only byte-identical files match.
- Sort uses EXIF for images, mtime for everything else; files with a
  wrong mtime sort into the wrong month (same limitation as v1's mtime
  fallback).
- No audio fingerprinting, no image similarity for non-image formats
  (that is Duplicate Cleaner Pro territory, $54.95 — out of scope).

### Not done here (explicitly out of scope for this task)
- No GitHub push, no workflow change, no MSIX build, no Partner Center
  submission. The MSIX for v1.1.0 (version 1.1.0.0) is a packaging-step
  job, to be done when Chung orders it.
