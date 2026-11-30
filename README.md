# BlueTran Desktop Apps — Microsoft Store

Three offline, one-time-purchase Windows desktop apps by BlueTran.

| App | Price | Free | Pro |
| --- | --- | --- | --- |
| Etsy Listing QA Checker (`03_EtsyQADesktop`) | $9.99 | 10 core checks | all 36 checks |
| Photo Library Sorter + Duplicate Cleaner (`04_PhotoSorter`) | $14.99 | scan + view groups | delete + sort |
| Podcast Show Notes QA Checker (`05_ShowNotesQADesktop`) | $9.99 | 8 core checks | all 16 checks |

## Build

GitHub Actions (`.github/workflows/build-store.yml`, `windows-latest`) builds each
app with PyInstaller (`--onefile --windowed`) and packs an unsigned `.msix` with
`00_MSIX_Packaging/build-msix.ps1`. The Store signs the package on submission.

Before the final submission build, set the repo variable `STORE_PUBLISHER` to the
Publisher ID from Partner Center (Account settings → Publisher ID), e.g. `CN=...`.

## Notes

- All three apps run fully offline (the Etsy checker has one optional link-liveness
  HEAD check that degrades gracefully offline).
- Pro licences are issued manually after purchase; the buyer drops the key into
  `licence.txt` next to the app.
- Store screenshots (1280×800, real app windows) live in `00_MSIX_Packaging/screenshots/`.
- Store listing copy for each app is in its `STORE_LISTING.md`.
