# Build report — PDF Form Filler & Signer (v1.0)
Date: 02/12/2026. Folder: `TrienKhai_Vong11/17_PdfFiller/`.
Đợt 2 chương trình "làm hết tất cả" — chỉ build + kiểm chứng local.
KHÔNG đẩy GitHub, KHÔNG động Partner Center, KHÔNG sửa workflow.

## What was built
Offline Windows desktop app (Python 3, tkinter + pypdf 7.2.0 +
reportlab 5.1.3 + Pillow 13.0.0) that fills AcroForm PDF forms and
signs them with image signatures.

- **List fields:** open a PDF → every AcroForm field listed by
  name, type (text / checkbox / dropdown / listbox / radio /
  signature), current value, page and rect. Fields are listed, not
  drawn on a page (no preview — see limits).
- **Fill:** text fields, checkboxes (on/off, any spelling),
  dropdown/listbox (validated against the option list). Values are
  verified by reading the saved PDF back with pypdf.
- **Sign:** type a name → cursive signature PNG (bundled Dancing
  Script font, SIL OFL, in `fonts/`); or draw with the mouse on a
  canvas. Save signatures to a local library; place on any page at
  5 anchors (bottom-right / bottom-left / bottom-center / top-right
  / center), width in points, optional y-offset. Overlay is built
  with reportlab and merged with pypdf.
- **Save:** always writes a NEW file — the original is never
  overwritten (refused by the engine if output == input).
- **Batch folder (Pro):** same values + placements for every PDF in
  a folder; files with no fields / XFA / encryption are skipped
  and reported, not crashed.
- **Free vs Pro:** Free = 3 fills per calendar month (local
  `data/usage.json` counter, stale month resets) + 1 saved
  signature. Pro $9.99 one-time = unlimited fills, unlimited saved
  signatures, batch mode. Licence key `PDFFILL-` + 8 hex, digit-sum
  mod 16 == 0; test key `PDFFILL-00000000` (screenshots only, never
  ship).

## Verification — test suite: 121/121 PASS
Run: `python3 test_desktop.py` (venv with requirements installed;
venv deleted after screenshots, recreate with
`python3 -m venv venv && ./venv/bin/pip install -r requirements.txt`).
Exit 0. Samples regenerated first by `tests/make_samples.py`.

Coverage (121 checks): list_fields on all 5 sample types (good 8
fields / no-form / XFA / encrypted / corrupt / missing); fill
round-trip of all 8 fields incl. page-2 fields; checkbox spellings
(yes/true/checked/off/no/True/False); dropdown validation
(rejects "France", writes no file); unknown field / empty values /
fill-on-noform / fill-on-XFA / fill-on-encrypted / overwrite refusal
/ idempotent re-fill / 300-char unicode round-trip; typed signature
render (RGBA, real transparency, Vietnamese name, single letter);
drawn signature (strokes, single dot); all 5 anchors + y_offset;
place 1 + 2 signatures (image present on the right pages, original
untouched); placement errors (page out of range, missing image, bad
anchor, zero width); fill+sign combined, sign-only, fill-only;
batch (2 done + 2 skipped, read-back + image checks); signature
library save/list/delete; usage counter (0→3 fills, blocked at 3,
stale month resets, corrupt file treated as 0); licence key format
(test key valid, 5 bad keys rejected).

## Verification — screenshots: 3/3, read by eye, layout clean
1280×800, Xvfb on display **:98** (not :99), mss grab, in
`00_MSIX_Packaging/screenshots/`:
- `pdffill_free_good.png` — Free, sample form: 8 fields listed,
  status "Free: 8 fields found…", log + limits line visible.
- `pdffill_free_bad.png` — Free, scanned-style PDF: "— No form
  fields — / Scanned or plain PDF", status "No form fields found…".
- `pdffill_pro_good.png` — Pro: 8 fields filled (blue), cursive
  "Tran Chung" signature preview, placement
  "p1 · bottom-right · 180 pt · Tran Chung", status "Pro: form
  filled + signature placed — save to export."
No overflow, no text cut at the right edge, no clipped controls in
any of the three (checked by reading the PNGs).

## Bugs found by tests / screenshot review — all fixed
1. **Engine: `width=0` silently fell back to the default 180 pt**
   (`float(place.get("width") or DEFAULT)` treats 0 as missing).
   Fixed in both `place_signatures` and `fill_and_sign`: explicit
   `None` check. Test "zero width rejected" now passes.
2. **Engine: single-point drawn signature rejected** (a lone mouse
   click). One point is a legitimate dot — now renders an ellipse.
   Test "single dot renders" now passes.
3. **Test bug: y_offset check compared against the wrong anchor**
   (reused variable after later anchor calls). Fixed the test to
   capture the bottom-right y first.
4. **Test bug: batch test copied files into a folder that was never
   created** (`shutil.copy` to non-existent dir). Added makedirs.
5. **GUI (screenshot review): Pro demo still showed the Free label.**
   `refresh_edition()` re-reads licence.txt and flipped Pro back to
   Free in demo mode. Demo now sets the edition label + title
   directly (with a comment explaining why).
6. **GUI (screenshot review): placement row showed the temp file
   name `_sig_typed.png`.** Placements now carry a friendly `label`
   (the signature name); demo shows "Tran Chung".
7. **GUI (screenshot review): log + limits label were pushed below
   the 800 px edge in the first shots.** Shrunk tree (12→8 rows),
   preview/draw canvases, log (5→2 rows) and shortened the limits
   line to one line. Final shots show everything inside the frame.
8. **reportlab 5.1.3 bug (found while making samples, not in the
   app):** `acroForm.choice()` with `options` but no `value` raises
   `UnboundLocalError` (lbextras). Workaround in
   `tests/make_samples.py`: pass a `value` that is in the option
   list. Documented in README.md.

## Honest limits (in the app + README + Store listing)
- **No page preview** — fields are listed by name, type, value,
  page and rect; they are not drawn on the page (pypdf cannot
  render a PDF page to an image).
- **A placed signature is an image, not a certified digital
  signature** — it has no legal digital-signature value.
- **XFA forms (Adobe LiveCycle) are not supported** (detected via
  the /XFA entry; the app refuses with a clear message).
- **Scanned PDFs (no form fields) cannot be filled.**
- Checkbox "on" values vary by PDF — the engine reads the field's
  `/AP /N` appearance keys to find the real on-state name instead
  of assuming `/Yes`.
- pypdf sets `/NeedAppearances` when filling; viewers render the
  new values from that flag plus regenerated appearances.

## Files shipped (in 17_PdfFiller/)
`pdf_filler.py` (engine), `app.py` (GUI + --screenshot demo),
`test_desktop.py`, `tests/make_samples.py`, `samples/` (5 PDFs),
`fonts/DancingScript.ttf`, `requirements.txt`, `README.md`,
`STORE_LISTING.md`, this report. Screenshots in
`00_MSIX_Packaging/screenshots/pdffill_*.png`. Venv deleted after
screenshots (per task instructions).

## Not done (out of scope for this task)
No GitHub push, no workflow change, no Partner Center action.
MSIX packaging + Store submission are separate steps (same kit as
the other apps in `00_MSIX_Packaging/`; the package must stage
`fonts/DancingScript.ttf` next to the exe — typed signatures fall
back to an italic serif if the file is missing).
