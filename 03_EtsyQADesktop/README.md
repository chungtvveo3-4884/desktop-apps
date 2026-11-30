# Etsy Listing QA Checker — Desktop Edition v1.0

Check your Etsy listing before you publish — offline, in seconds, in a
Windows desktop app. Paste your title, tags, price, quantity, category
and description, press **Check Listing**, and get one row per check:
PASS / WARN / FAIL / INFO, plus a score bar and an exportable report.

## Free vs Pro

| Tier | Checks | Price |
|---|---|---|
| **Free** | 10 core checks — the hard Etsy rules (title ≤140 chars, ≤13 tags, ≤20 chars/tag, price/quantity present and valid, at least one photo, description present) | $0 |
| **Pro** | All **36 checks** — the other 21 listing checks plus 5 desktop-only checks (image size, title/tag duplicates, risky words, link liveness, image count) | **$9.99 one-time** (no subscription) |

Pro is unlocked with an offline licence key. Buy Pro on Payhip
(BlueTran shop — search "Etsy Listing QA Checker Desktop Edition"),
then paste the key with **Enter licence key**. The app saves it to
`licence.txt` next to the app and checks it offline. No account, no
server, no API call. Keys are issued manually after purchase.

Licence key format: `ETSYPRO-` followed by 8 hex characters
(0-9, A-F). A key is accepted when the sum of its hex digit values
is a multiple of 16. This is a simple offline check by design — it
stops a mistyped or random string, it is not DRM.

## The 36 checks

31 come from the verified CLI engine (`etsy_listing_qa.py`, unchanged):
title (E01–E06), tags (T01–T06), price (P01–P04), quantity (Q01–Q02),
category (C01), materials (M01), photos (H01–H04), description
(D01–D05), field format (F01–F02). See the engine README in
`../02_EtsyListingQAChecker/README.md` for the full table.

5 desktop-only checks (Pro):

| Code | Check | Result |
|---|---|---|
| X01 | Listing image size/dimensions | WARN if under 2000 px on a side; FAIL if over Etsy's 10 MB per-image limit; INFO if no image was added |
| X02 | Tag phrase repeated verbatim in the title | WARN (wasted tag slot) |
| X03 | Risky claim words (cure, guaranteed, FDA, …) | WARN — check Etsy's prohibited-items policy |
| X04 | Links in the description respond (HEAD request) | WARN if a link is dead or cannot be checked; **never FAIL** |
| X05 | Image files added match the `Photos:` count | WARN on mismatch |

X04 is the **only** network call the app ever makes: one HEAD request
per distinct URL in the description, 5-second timeout. If the machine
is offline, links are reported as "could not check" (warning), never
as failures. Everything else runs fully offline.

## How to run

```bash
python app.py            # Python 3.8+; tkinter is in the standard library
python3 test_desktop.py  # headless tests (no display needed)
```

Optional: `pip install -r requirements.txt` (Pillow, for the X01
image-dimensions check).

Input format (same as the CLI tool):

```
Title: Hand Poured Soy Candle, Lavender Vanilla Scent, 8oz Ceramic Jar
Tags: soy candle, lavender candle, handmade candle
Price: 24.99 USD
Quantity: 10
Category: Home & Living > Candles
Materials: soy wax, cotton wick
Photos: 8
Description:
<free text, as many lines as you like>
```

You can also import a `.txt` file in this format, or a `.csv` with
columns Title / Tags / Price / Quantity / Category / Materials /
Photos / Description. `sample_good.txt` and `sample_bad.txt` are
bundled and loadable from the app ("Load Sample (good/bad)").

## How to build a Windows .exe (on Windows)

```powershell
pip install pyinstaller Pillow
pyinstaller --onefile --windowed --name "EtsyListingQAChecker" ^
  --add-data "etsy_listing_qa.py;." ^
  --add-data "sample_good.txt;." ^
  --add-data "sample_bad.txt;." app.py
```

The .exe reads `licence.txt` from the folder it sits in, so ship the
licence file next to it (or let the user paste a key in the app, which
writes the file there). Test the .exe on a clean Windows install or VM
before submitting — SmartScreen will warn on a first-run unsigned .exe;
the Microsoft Store build below avoids that.

## How to package MSIX for the Microsoft Store

1. Build the .exe above, or use the **MSIX Packaging Tool**
   (free from the Microsoft Store) to capture the app install.
   Alternative without a VM: `MakeAppx.exe` from the Windows SDK:
   `MakeAppx pack /d <staging-folder> /p EtsyQAChecker.msix`.
2. The staging folder needs `AppxManifest.xml` (identity, display
   name "Etsy Listing QA Checker", publisher matching your Partner
   Center account, MinVersion Windows 10 17763+), the .exe, and the
   sample files.
3. Submit the .msix in Partner Center. **Microsoft signs the package
   for you** on Store submission — you do not need to buy a code
   signing certificate for Store distribution.
4. Store registration is free (individual and company accounts, new
   onboarding flow via storedeveloper.microsoft.com). Store fee on
   sales: 15% for apps via Microsoft commerce, 0% for non-game apps
   using their own checkout. The $9.99 Pro price is charged through
   the Store; the in-app "Buy Pro" note points buyers to the Payhip
   listing as a second channel.
5. Required Store assets: 4 screenshots (1280×720 or 1366×768),
   a 150-word description and keywords — see `STORE_LISTING.md`.

## Honest limits

- Does not query Etsy's live category list or search-volume data.
- Does not check trademark conflicts or keyword competition.
- Checks the text (and image files) you give it; it does not log into
  Etsy or publish anything.
- The 20-character title / 50-word description / 5-photo thresholds
  are practical advice, not Etsy rules. The hard limits enforced are
  140 characters per title, 13 tags, 20 characters per tag.
- The X03 risky-words list is a warning heuristic, not a legal ruling
  — always read Etsy's current prohibited-items policy before listing.
- Licence keys are a simple offline checksum, not DRM; a determined
  user can forge one. That is accepted for a $9.99 offline tool.
