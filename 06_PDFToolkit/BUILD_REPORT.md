# BUILD REPORT — Offline PDF Toolkit Desktop v1.0

Date: 01/12/2026. Built by Muse (R&D) on Chung's order "Làm PDF Toolkit
trước" (01/12/2026 01:39, after research file 12 ranked it #1 app).

## What was built

`~/workspace/your_files/TrienKhai_Vong11/06_PDFToolkit/`

- `pdf_toolkit.py` — engine: merge, split (each/range/every-N),
  optimize (rebuild + strip metadata), extract text, rotate, pdf_info,
  10 QA checks P01–P10. pypdf 7.2.0, no network.
- `app.py` — tkinter GUI: file list with reorder, 6 operations,
  split/rotate/batch/output options, QA results table, log, HTML/TXT
  report export, Free/Pro licence gating, `--screenshot` demo mode.
- `tests/make_samples.py` — generates 6 sample PDFs by hand (valid xref).
- `test_desktop.py` — **66/66 tests pass** (exit 0, run twice).
- `samples/` — sample_good (4p), sample_mixed (5p), sample_bad (3p
  blank), sample_big (~11 MB), sample_encrypted (password `secret`),
  sample_corrupt (not a PDF).
- `requirements.txt` — `pypdf==7.2.0` (only dependency).
- `STORE_LISTING.md`, `README.md` (this report).

## Verification (01/12/2026)

- Test suite: **66/66 PASS**, including: merge 9 pages, split
  each/range/every, optimize keeps pages + strips metadata, extract
  text exact, rotate 90/180 + page-select, encrypted/corrupt handled
  with clear errors, licence key validation (test key
  `PDFTOOL-00000000` valid, bad checksum/format rejected).
- One honest correction during testing: a hand-minimal sample rebuilt
  slightly LARGER (pypdf adds producer objects), so the "optimize
  never grows" assertion was replaced with validity + same-pages +
  metadata-stripped. The app reports exact before/after bytes and
  states plainly that images are not recompressed.
- Screenshots (1280×800, real app under Xvfb, checked by eye):
  `00_MSIX_Packaging/screenshots/pdf_free_good.png` (Free, 4/4 PASS),
  `pdf_free_bad.png` (Free, warnings on the bad sample),
  `pdf_pro_good.png` (Pro with test key, 10/10 PASS). One layout fix
  applied after the first shots: operation radios moved to a 2-row grid
  (the single row overflowed the window edge).
- `licence.txt` with the test key was created only for the Pro
  screenshot and deleted immediately afterwards. It is NOT in the app
  folder and must NOT be shipped.

## Free vs Pro

Free: Merge, Split, Info + QA (P01, P02, P03, P08). Pro $9.99 one-time:
+ Optimize, Extract Text, Rotate, Batch-folder mode + all 10 checks.
Key format `PDFTOOL-` + 8 hex, digit-sum mod 16 == 0.

## Store packaging (next step)

- MSIX: add a 4th matrix entry to `00_MSIX_Packaging/build-store.yml`
  (app_dir 06_PDFToolkit, exe PDFToolkit) + copy the samples folder in
  the Stage step; the workflow already installs `requirements.txt`.
- Partner Center: create the draft first to reserve the name
  "Offline PDF Toolkit Pro" — the required package Identity Name follows
  the reserved product name (expected `ChungTran.OfflinePDFToolkitPro`,
  verify at upload time like the previous 3 apps).
- Privacy: the app collects nothing; Partner Center forces a "Yes"
  privacy answer because of runFullTrust, so supply the privacy policy
  text (same pattern as the 3 submitted apps) + a runFullTrust
  justification at submission.
