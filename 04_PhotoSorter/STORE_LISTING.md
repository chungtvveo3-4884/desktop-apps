# Microsoft Store listing — Photo Library Sorter + Duplicate Cleaner

## Title
Photo Sorter + Duplicate Cleaner

## Price
$14.99 one-time (Free version included: scan and view groups; Pro licence
unlocks Delete and Sort.)

## Description (150 words)
Your photo library is full of copies you never meant to keep: the same shot
saved twice, a resized version for email, a recompressed copy from a chat
app. Photo Sorter + Duplicate Cleaner finds them all — offline, on your own
computer, with no uploads and no account.

It scans your folders and groups exact duplicates (SHA-256) and similar
photos (perceptual hash), so near-copies are caught too. Each group shows
dimensions, size and date, and the app auto-keeps the largest, newest file
while you review the rest. Sort your library into tidy YYYY/MM folders using
the original EXIF date, previewing every move before it happens. Deleting is
always safe: files go to a trash folder with one-click undo, never deleted
permanently. Export a full report of everything found.

**New in v1.1.0 — All file types mode:** switch from "Images only" to
"All file types" and the same engine finds exact duplicates of every kind
of file — PDFs, documents, archives, music, videos — plus name+size hints
for files that look like duplicates but aren't byte-identical. Non-image
files sort into YYYY/MM by their modification date. Free update for
existing Pro owners: your v1 licence key keeps working.

Pay once, own it forever. No subscription, no cloud, no tracking — your
photos never leave your PC.

## Keywords
photo duplicate finder, duplicate photo cleaner, sort photos by date,
EXIF organizer, photo library cleaner, find similar photos, offline photo
organizer, delete duplicate pictures, YYYY MM folders, duplicate file
finder, find duplicate files, duplicate cleaner all file types, remove
duplicate documents

## Category
Utilities & tools / Photo

## Notes for the publisher
- Screenshots needed: 4 (main window with groups, thumbnail preview,
  sort preview, licence dialog). Capture on Windows 11, 1920x1080.
  v2 adds 2 new screenshots in `00_MSIX_Packaging/screenshots/`:
  `photosorter_v2_all_duplicates.png` (All file types mode, exact
  duplicates incl. ZIP/DOCX/PDF) and `photosorter_v2_all_sort.png`
  (sort preview, YYYY/MM plan for mixed files).
- Free vs Pro is handled in-app via an offline licence key file; no
  separate free build. **v1.1.0 is a free update for existing Pro
  owners — v1 keys (`PHOTOSORTER-`) keep working; no new purchase.**
- The app makes no network calls (verifiable in source: core.py, app.py).
