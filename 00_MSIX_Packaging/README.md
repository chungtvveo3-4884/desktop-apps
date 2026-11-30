# MSIX packaging kit — 3 desktop apps → Microsoft Store

Shared pipeline for: Etsy Listing QA Checker ($9.99), Photo Sorter + Duplicate
Cleaner ($14.99), Podcast Show Notes QA Checker ($9.99). All three apps are
built and tested (see their folders); the .exe and .msix cannot be produced on
this Linux VM — they are built on a Windows runner by the workflow below.

## Files
- `AppxManifest.xml.template` — Store manifest with placeholders. `Publisher`
  must match the Partner Center account exactly.
- `build-msix.ps1` — fills the manifest, adds placeholder gold logos if the
  app has none, packs an **unsigned** .msix with MakeAppx (Windows SDK).
  The Store signs the package on submission, so unsigned is correct here.
- `build-store.yml` — GitHub Actions workflow (windows-latest, matrix of 3
  apps): PyInstaller `--onefile --windowed` → stage → `build-msix.ps1` →
  upload `.msix` artifact per app.

## Store screenshots — DONE (9 files, 30/11/2026)
In `screenshots/` (1280×800 PNG, real app windows captured under Xvfb with
`mss`, not mockups):
- `etsy_free_good.png`, `etsy_free_bad.png`, `etsy_pro_good.png`
- `shownotes_free_good.png`, `shownotes_free_bad.png`, `shownotes_pro_good.png`
- `photosorter_free_exact.png`, `photosorter_free_similar.png`,
  `photosorter_pro_exact.png`
Regenerate: Etsy/ShowNotes support `python app.py --screenshot OUT.png
[sample_good.txt|sample_bad.txt]` (Pro shots need a valid `licence.txt`
next to app.py — test keys: `ETSYPRO-00000000`, `SHOWNOTES-00000000`,
`PHOTOSORTER-ABCDEF05`); PhotoSorter uses `screenshot_demo.py OUT.png
[--tab exact|similar]` with `PHOTOS_DIR` env var for the scanned folder.
Needs `pip install mss` + an X server (Xvfb on Linux). The Store asks for
at least 1 screenshot per app; 3 per app are ready here.

## Steps (Chung's side)
1. Create a GitHub repo (e.g. `desktop-apps`) and push these folders:
   `03_EtsyQADesktop/`, `04_PhotoSorter/`, `05_ShowNotesQADesktop/`,
   `00_MSIX_Packaging/`.
2. Copy `00_MSIX_Packaging/build-store.yml` to `.github/workflows/build-store.yml`.
3. In Partner Center, reserve the three app names and copy the **Publisher ID**
   (Account settings, format `CN=...`). Set it as a repo variable
   `STORE_PUBLISHER` (Settings → Secrets and variables → Variables).
4. Run the workflow (Actions → Build Store packages → Run workflow).
   Download the three `.msix` artifacts.
5. On a Windows PC, double-click each `.msix` to install-test, run the app,
   capture the 4 Store screenshots per app, and check the Free/Pro gate
   (free = core checks only; a valid `licence.txt` unlocks Pro).
6. Submit each `.msix` in Partner Center with the title/description/keywords
   from each app's `STORE_LISTING.md`. Price: $9.99 / $14.99 / $9.99 one-time.
   Microsoft takes 15% on app sales through its commerce.

## What was verified on this VM (30/11/2026)
- All three apps' own test suites re-run and passing: Etsy 37/37,
  Show Notes all passed, Photo Sorter 21/21.
- The manifest template parses as XML after placeholder substitution; the
  workflow YAML parses (checked with python yaml).
- The `msix` PyPI package is NOT available from this VM's pip index
  (tried venv install 30/11/2026 — "No matching distribution found"), so the
  kit uses MakeAppx from the Windows SDK instead — the standard documented
  path, already present on `windows-latest` runners.

## Still needs Windows / Chung
- **Repo creation (BLOCKER, Chung's step, ~1 minute on his phone):** the
  GitHub token on this machine cannot create repos (`createRepository`
  not accessible — same block as 27/11/2026). Chung creates an empty
  public repo `desktop-apps` on github.com (or the GitHub app), then Muse
  pushes the 4 folders + runs the workflow and downloads the .msix files.
- Real .exe + .msix build (workflow above), install test, 4 screenshots/app.
- Real app icons/logos (the kit generates plain gold placeholder PNGs).
- Partner Center registration (free) + Publisher ID + Store submission.
- Payhip mirror listings for the Pro licence keys (keys are issued manually
  after purchase; the apps only validate the key format offline).
