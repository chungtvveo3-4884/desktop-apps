# Build report — Etsy Listing QA Checker, Desktop Edition v1.1.0

Date: 2026-11-30 (v1.0); v1.1.0: 2026-12-03. Work dir:
`TrienKhai_Vong11/03_EtsyQADesktop/`.

## v1.1.0 — photo-compliance checks E31–E34 (2026-12-03)

Source: research file 16, candidate #5 (Etsy Listing Photo Compliance
Checker) — built as a v2 feature of this app instead of a separate
app, as the file recommends. Etsy listing rules (Oct 2026) require at
least one unedited photo of the actual item, and Etsy flags AI-looking
images in the listing form.

### What changed

- **Engine (`etsy_listing_qa.py`, v1.1.0):** recognises an optional
  `Real photo: <filename>` line (added to `FIELD_RE`/`FIELDS`, name
  normalised to `realphoto`); no finding is emitted for it. Check
  count unchanged: 31. The engine still reads text only — it never
  touches image files.
- **App (`app.py`, v1.1.0):** 4 new Pro photo checks, one row each,
  run on the images added with "Add Images...":
  - **E31** — at least one real photo (original camera EXIF: Make /
    Model / DateTime / DateTimeOriginal). If the seller flags one
    photo (via a `Real photo:` line or the new "Real photo" field in
    the GUI), E31 verifies that photo against EXIF + E33 + E34 and
    passes only if all three hold; missing flagged file → WARN.
  - **E32** — per photo: metadata names a known AI generator
    (Midjourney, DALL-E, Stable Diffusion, Firefly, Leonardo,
    Ideogram, DreamStudio, NightCafe, Playground, OpenAI, ChatGPT,
    Bing Image Creator, Imagen, Flux, Grok, Recraft, Krea) → WARN;
    no metadata at all → WARN. Both messages state metadata is only
    a signal, not proof.
  - **E33** — every photo ≥ 635 px on its shortest side (Etsy
    minimum): FAIL below 635 px, WARN below the 2000 px Etsy
    recommends.
  - **E34** — no photo over 1 MB (Etsy upload warning): WARN. Needs
    no Pillow — it only reads file sizes.
  - X01 kept unchanged: its < 2000 px WARN / > 10 MB FAIL rules are
    complementary (recommendation / hard cap), not duplicates of
    E33 (minimum) / E34 (upload warning).
  - No image auto-fix was added — there is no fixer in this app, by
    design. E31–E34 only advise in words; the app never edits an
    image, never invents EXIF, never upscales. Stated in the app
    (label under the images row), README, and Store listing.
  - Free tier unchanged: 10 core checks. Pro: **36 → 40 checks**.
  - "Real photo" GUI field + a "never edits your images" note label.
  - Screenshot demo mode (`--screenshot`) now accepts extra image
    paths after the sample argument, so the pro screenshot can show
    E31–E34.
- **Licence:** unchanged. `ETSYPRO-` + 8 hex, digit-sum mod 16 == 0.
  v1.1.0 is a free update for Pro v1 owners — v1 keys keep working.
- **Docs:** README (40 checks, E31–E34 table, `Real photo:` format,
  honest limits), STORE_LISTING (v1.1.0 paragraph, 40 checks,
  screenshot list), requirements.txt comment (Pillow powers X01 +
  E31–E33).

### Test results — 64/64 headless tests passed (37 old + 27 new)

Run: `python3 test_desktop.py` (no display needed). Exit 0.

- Old suite unchanged in behaviour: sample_good 0 findings,
  sample_bad 6 errors + 11 warnings; X01–X05, licence, CSV import
  all pass as before.
- New counts: Free runs exactly 10 checks (no E31–E34 rows); Pro
  runs exactly 40. Pro sample_good **39/40** (0 errors, 1 warning —
  X02 only; the 4 photo checks are INFO with no images added).
  Pro sample_bad **23/40** (5 FAIL rows, 12 warnings).
- E31: PASS with an EXIF photo; WARN with stripped-only photos
  (message states "only a signal"); INFO with no images; flag via
  `Real photo:` line and via the `run_checks(real_photo=...)`
  argument both PASS; flagged stripped photo → WARN; flagged
  missing file → WARN.
- E32: WARN naming "Midjourney" on a PNG whose Software chunk says
  so; WARN on a fully stripped photo; PASS on an EXIF photo with no
  AI marker; INFO with no images.
- E33: FAIL on 634 px, WARN on 1000 px, PASS on 2000 px, INFO with
  no images.
- E34: WARN on a 4.13 MB noise PNG (verified > 1 MB on disk), PASS
  on a small file, INFO with no images.
- Without Pillow (monkeypatched `app._PILImage = None`): E31/E32/E33
  WARN gracefully; E34 still passes a small file (file sizes only).
- Engine: a `Real photo:` line causes no F02 finding.

### Bugs found during v1.1.0 work

- None in the old code. One test-design fix: an early draft test
  asserted `True` unconditionally for the `Real photo:` field parse
  (a tautology) — removed; the F02-absence assertion already covers
  the parsing.
- Noted, not a bug: E33 and X01 both mention the 2000 px
  recommendation with different severities (E33 WARN, X01 WARN) —
  kept, because E33's FAIL below 635 px is a distinct hard rule.
- GUI label fix found by screenshot review: the "Real photo"
  explanatory label ran off the right edge of the 1280 px window —
  shortened to "Filename of the unedited photo of the actual item
  (e.g. IMG_1234.jpg)."; all 3 screenshots re-taken after the fix.

### Screenshots (v1.1.0, 1280x800, Xvfb :97)

Re-took all three into `00_MSIX_Packaging/screenshots/`, overwriting
the v1.0 files (`etsy_free_good.png`, `etsy_free_bad.png`,
`etsy_pro_good.png`):
- `etsy_free_good.png` — Free, good sample, 10/10 core checks.
- `etsy_free_bad.png` — Free, bad sample, FAIL rows shown.
- `etsy_pro_good.png` — Pro (temporary `ETSYPRO-00000000` licence
  file, removed afterwards), demo listing (Photos: 2) + 2 demo
  images: `real_photo.jpg` (2000x2000 JPEG, Canon EXIF, 62 KB,
  flagged as the real photo) and `edited_photo.png` (2000x2000 PNG,
  no EXIF). Shows E31 PASS ("Real photo confirmed"), E32 WARN
  (stripped photo flagged), E33 PASS, E34 PASS.

## v1.0 (2026-11-30) — as built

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
| `app.py` | GUI + desktop checks (X01–X05) + photo checks (E31–E34, v1.1.0) + licence + tier gate + export |
| `etsy_listing_qa.py` | Engine v1.1.0 (31 checks; recognises the `Real photo:` field) |
| `sample_good.txt`, `sample_bad.txt` | Bundled in-app samples (md5-verified) |
| `test_desktop.py` | 64 headless tests (37 v1.0 + 27 v1.1.0) |
| `requirements.txt` | Pillow>=10.0 only (optional, for X01 + E31–E33) |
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
