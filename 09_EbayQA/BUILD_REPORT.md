# BUILD REPORT — eBay Listing QA Checker v1.0.0 (02/12/2026)

## Decision
Chung chose this app at 15:51 on 02/12/2026 from the file-14
research shortlist (ranked #2 in file 13, next build after Amazon
QA: eBay has 136 million active buyers, ~2.5 billion live listings;
every competitor is a monthly subscription — ZIK $39.90/mo,
3Dsellers $19/mo, Nifty $25/mo — no offline one-time QA tool
exists).

## Rules — verified 02/12/2026
Two sources were read in full and agree on the core numbers:
- OC Designs Online, "eBay Titles" (Oct 2026)
  (https://www.ocdesignsonline.com/blog/2026/10/ebay-titles/).
- easync, "Optimize eBay Listings for SEO"
  (https://easync.io/articles/optimize-ebay-listings-for-seo/).

Key rules encoded (30 checks, E01–E30):
- Title max 80 chars; subtitle max 55 (paid feature); title order
  brand, model/product, type, key details, part/model number.
- Title bans: question marks, comparisons with other products,
  unrelated brand names, vehicle lists on parts (use the fitment
  tool), special characters/filler, all-caps words, asterisks/
  symbols between words, "L@@K"-style filler.
- Item specifics drive filtered search: fill every required +
  recommended field; UPC/EAN/ISBN/MPN where they exist, else
  "Does not apply" (only identifiers that exactly match the item).
- Photos: up to 24 free; min 500 px longest side; 800–1600 px
  recommended; plain white/neutral background; no borders, text,
  "Free Shipping" banners, logos or watermarks; no stock photos as
  main image for pre-owned items (except books/movies/music/games).
- Description: short scannable lines (what it is, what's included,
  size, compatibility, condition); no long HTML walls; no contact
  info or off-eBay transaction attempts.
- Best Match factors: search-term match, popularity, price, listing
  quality, completeness, listing terms (return policy, handling
  time), seller track record.

## Files
`~/workspace/your_files/TrienKhai_Vong11/09_EbayQA/`
- `ebay_qa.py` — engine: parse/render, 30 checks, basic + full fix.
- `app.py` — tkinter GUI, Free/Pro gating, `--screenshot` demo mode.
- `tests/make_samples.py` — generates the two sample listings.
- `test_desktop.py` — 168 assertions, stdlib only.
- `samples/sample_good.txt` — compliant Nike Air Force 1 listing
  (78-char title, real example from easync).
- `samples/sample_bad.txt` — 21 planted violations (E01, E04–E07,
  E09–E12, E14, E15, E20–E23, E25–E30).
- `requirements.txt` — stdlib only.
- `STORE_LISTING.md`, `README.md`, this file.

## Verification (02/12/2026)
- `python3 test_desktop.py` — **168/168 PASS**, exit 0. Covers:
  parse/render round-trips (both samples); good listing all-PASS;
  bad listing per-check FAIL/WARN/PASS (21 fire, 9 discriminate);
  targeted checks (title 80/81 chars, subtitle 55/56 chars and
  the 60% overlap boundary, placeholder values incl. "Does not
  apply" for identifier vs non-identifier keys, missing Brand
  specific, no identifier, empty category/description, wall-text
  boundaries, phone/email/URL, script/iframe/form tags, 0/2/3
  photos, 499/500 px, photo text vs background severity, return
  policy, handling time, price missing/zero/negative/unparseable);
  full fix (11 checks move to PASS, fix is idempotent, 10 issues
  correctly stay flagged for a human); basic fix (Free) only
  strips "?" and decorative symbols and drops empty/placeholder
  specifics.
- **One real bug found by testing and fixed before shipping:**
  the parser dropped every item specific, because a specific named
  "Brand:" matched the top-level Brand field header and reset the
  section. The parser now checks the section-ending headers
  (Description, Photos, Price, …) before the specifics section,
  and only then the top-level headers. A regression test (9
  specifics parsed from the good sample) covers it.
- Screenshots (1280×800, visually checked): `ebay_free_good.png`
  (10/10 PASS), `ebay_free_bad.png` (FAIL red / WARN yellow with
  details), `ebay_pro_good.png` (Pro after full fix: 20/30 PASS,
  10 issues left for a human decision — status line states the
  count). Saved in `00_MSIX_Packaging/screenshots/`.
- Screenshot note: the task text's `Xvfb:99` does not run as a
  command (`nohup: failed to run command 'Xvfb:99'`) — the working
  form is `Xvfb :99` (space). The venv used for screenshots was
  deleted afterwards, as with Amazon QA (recreate with
  `python3 -m venv` + `pip install mss` if more screenshots are
  needed; tests run on system python3, stdlib only).

## Pricing / licensing
Free (Store) — Pro $9.99 one-time, offline licence key.
Key: `EBAYQA-` + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): `EBAYQA-00000000`.

## Store status
- **Not yet submitted.** Name "eBay Listing QA Checker" has NOT
  been availability-checked on Partner Center — check it when
  creating the draft (the plain "Offline PDF Toolkit" name was
  taken, so do not assume this one is free).
- Workflow: 7th matrix entry added to `00_MSIX_Packaging/
  build-store.yml` (`app_dir: 09_EbayQA`, `exe_name: EbayQA`,
  `app_id: ChungTran.EbayListingQAChecker`, `display_name:
  "eBay Listing QA Checker"`); header comment updated to seven
  apps; YAML verified to parse with 7 entries. It is NOT yet on
  GitHub — the workflow file changed after the 02/12 web upload
  (which carried the 5-app version), so it must be uploaded with
  the next batch (together with the 08_AmazonQA code).
- MSIX build for this app runs with the next workflow_dispatch
  after the files reach GitHub.

## Honest limits
- Text only — no image analysis (main image white background,
  product filling the frame, ≥500 px longest side). Photo facts
  are user-entered; a human still has to look at the photos.
- Category-specific required specifics are not modelled: the app
  checks presence/completeness, not the per-category rule table.
- Price is checked for presence only — market range needs live
  sold-item data, which an offline app cannot see.
- eBay rules change without notice; rule version recorded in the
  app (verified 02/12/2026).
- Duplicate identical fixed-price listings are limited by eBay
  policy, and Best Match also weighs seller track record and
  popularity — neither can be checked offline.
