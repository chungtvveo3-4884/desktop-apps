# Build report — Etsy Listing QA Checker, Desktop Edition v1.0

Date: 2026-11-30. Work dir: `TrienKhai_Vong11/03_EtsyQADesktop/`.

## What was built

`app.py` — tkinter GUI (stdlib only) around the verified v1.0 engine.
Window: "Etsy Listing QA Checker". Paste listing text or import
.txt/.csv; big "Check Listing" button; results table (one row per
check: PASS / WARN / FAIL / INFO); score bar; "Export Report (HTML)",
"Export Report (TXT)", "Load Sample (good)", "Load Sample (bad)",
"Add Images..." (optional listing images for the X01/X05 checks).

Free tier: 10 core hard-rule checks (E01, E02, T01, T02, P01, P02,
Q01, Q02, H01, D01). Pro ($9.99 one-time): all 36 checks — the other
21 engine checks plus 5 desktop-only checks:

- X01 image size/dimensions (Pillow; WARN < 2000 px, FAIL > 10 MB)
- X02 tag phrase repeated verbatim in the title
- X03 risky claim words (cure, guaranteed, FDA, …)
- X04 link liveness via HEAD request, 5 s timeout — the only network
  call; offline reports "could not check" (warning), never fails
- X05 image files added match the `Photos:` count

Licence: offline key file `licence.txt` next to the app. Valid key =
`ETSYPRO-` + 8 hex chars whose digit-value sum is a multiple of 16.
"Enter licence key" dialog + "Buy Pro — $9.99" note pointing to
Payhip (BlueTran shop). No server, no API. Keys are issued manually
after purchase (documented in README).

## Test results — 37/37 headless tests passed

Run: `python3 test_desktop.py` (no display needed). Exit 0.

- Engine on bundled samples (identical counts to CLI v1.0):
  - sample_good: **0 errors, 0 findings**
  - sample_bad: **6 errors + 11 warnings** (every planted error caught)
- Desktop checks: X01 warns on 100×100 image, passes 2000×2000;
  X02 flags tag-in-title and passes clean text; X03 flags
  "guaranteed"/"cure"; X04 never FAILs (offline → "could not check"
  warning), INFO with no links; X05 passes on count match, warns on
  mismatch, INFO with no Photos: line.
- Licence: `ETSYPRO-00000000` valid; `ETSYPRO-00000001` invalid;
  lowercase accepted; non-hex / wrong prefix / empty rejected;
  generated key `ETSYPRO-0000001F` validates; licence file loads as
  Pro, bad file does not, missing file does not.
- Free/Pro gate: Free runs exactly 10 checks (the 10 core codes);
  Pro runs exactly 36.
- Scores (Pro, 36 checks): sample_good **35/36** (0 errors, 1
  warning — X02: the tag "soy candle" also appears in the title,
  a genuine advisory); sample_bad **19/36** (5 FAIL rows covering
  6 error findings — T02 fires twice — plus 12 warnings and 3 INFO).
- `app.py` imports with no display and no window (GUI startup guarded
  under `if __name__ == "__main__"`).
- CSV import converts a header-based .csv to listing format and
  checks it without error.
- GUI smoke test: the real main window was built and ran for 6 s
  under Xvfb without any exception.
- Engine + samples verified byte-identical to v1.0 (md5 match).

## Files delivered

| File | Contents |
|---|---|
| `app.py` | GUI + desktop checks + licence + tier gate + export |
| `etsy_listing_qa.py` | Engine, copied unchanged from v1.0 (md5-verified) |
| `sample_good.txt`, `sample_bad.txt` | Bundled in-app samples (md5-verified) |
| `test_desktop.py` | 37 headless tests |
| `requirements.txt` | Pillow>=10.0 only (optional, for X01) |
| `README.md` | Run / build .exe (PyInstaller) / package MSIX |
| `STORE_LISTING.md` | Store title, 150-word description, keywords, price $9.99 |
| `BUILD_REPORT.md` | This file |

## Left undone (needs Windows / Chung)

- PyInstaller .exe build and MSIX packaging were **not** run — they
  need a Windows machine (documented step-by-step in README.md).
- Store screenshots (4) must be captured on Windows from the running
  app.
- Partner Center submission + Payhip Pro listing creation are Chung's
  steps (no accounts were touched; no service was contacted).
- The Payhip "Buy Pro" note names the BlueTran shop but no product
  URL, because the $9.99 Desktop Edition product does not exist yet —
  do not invent one; create the product first, then add its URL.
