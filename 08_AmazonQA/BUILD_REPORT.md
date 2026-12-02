# BUILD REPORT — Amazon Listing QA Checker v1.0.0 (02/12/2026)

## Decision
Chung chose this app at 14:30 on 02/12/2026 from the file-13
research shortlist (ranked #1: Amazon tightened title rules on
27/07/2026; ~500,000 active Amazon.com sellers; every competitor is
a monthly subscription — Helium 10 $99–$129/mo, Jungle Scout
$29–$49/mo — no offline one-time QA tool exists).

## Rules — verified 02/12/2026
Two sources were read in full and agree on the core numbers:
- WizFalcon, "Amazon Title and Bullet Point Rules 2026"
  (https://wizfalcon.com/blog/amazon-title-bullet-point-rules,
  updated Oct 2026, links Amazon's own Seller Central pages).
- Fecoms, "Amazon Listing Character Limits & Rules: The 2026
  Compliance Cheat Sheet"
  (https://fecoms.com/blog/amazon/amazon-listing-character-limits-rules-the-2026-compliance-cheat-sheet).

Key rules encoded (30 checks, A01–A30):
- Title max 75 chars (non-media) from 27/07/2026; hard cap 200.
- Item Highlights max 125 chars; title + highlights combined max 200.
- Banned title characters `! $ ? _ { } ^ ¬ ¦` (unless part of the
  brand name); no word more than twice in the title (stop words
  exempt; singular/plural count as one word; brand words exempt).
- Bullets (since 15/08/2024): at least 3, each >10 and <255 chars;
  banned `™ ® € … † ‡ ¢ £ ¥ © ± ~`, emojis, ASINs, placeholders,
  prohibited claims, guarantee language, URLs/contact details.
- Description max 2,000 chars (HTML tags count); no phone/email/URL/
  price offers; HTML/JS banned except `<br>`.
- Backend search terms under 250 UTF-8 bytes (over the limit Amazon
  ignores the whole field silently); no repeats, no stop words, no
  commas, no title/brand words.
- Brand field ~50 chars, must match the Brand Registry record.

## Files
`~/workspace/your_files/TrienKhai_Vong11/08_AmazonQA/`
- `amazon_qa.py` — engine: parse/render, 30 checks, basic + full fix.
- `app.py` — tkinter GUI, Free/Pro gating, `--screenshot` demo mode.
- `tests/make_samples.py` — generates the two sample listings.
- `test_desktop.py` — 93 assertions, stdlib only.
- `samples/sample_good.txt` — compliant Northvale bottle listing.
- `samples/sample_bad.txt` — 27 planted violations (A01, A03–A07,
  A09, A10, A12–A20, A22, A23, A25–A28).
- `requirements.txt` — stdlib only.
- `STORE_LISTING.md`, `README.md`, this file.

## Verification (02/12/2026)
- `python3 test_desktop.py` — **93/93 PASS**, exit 0. Covers:
  good listing all-PASS; bad listing per-check FAIL/WARN/PASS;
  targeted checks (media exemption, 201-char title, spelled-out
  numbers, 2 bullets, 2,001-char description, empty description,
  51-char brand, empty brand, 249 vs 250 byte search terms,
  singular/plural title repetition); full fix (20 checks move to
  PASS, fix is idempotent, promo terms + brand-first + short
  bullets correctly stay flagged for a human); basic fix (Free)
  only removes banned characters and empty bullets.
- **One real bug found by screenshot review and fixed before
  shipping:** closing HTML tags (`</b>`, `</p>`) were missed by
  both the A23 check and the fixer, because the tag regex only
  matched opening tags. Both now match closing tags; a regression
  test was added.
- Screenshots (1280×800, visually checked): `amz_free_good.png`
  (10/10 PASS), `amz_free_bad.png` (FAIL/WARN highlighted),
  `amz_pro_good.png` (Pro after full fix: 27/30 PASS, 3 issues
  left for a human decision). Saved in
  `00_MSIX_Packaging/screenshots/`.

## Pricing / licensing
Free (Store) — Pro $9.99 one-time, offline licence key.
Key: `AMAZONQA-` + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): `AMAZONQA-00000000`.

## Store status
- **Not yet submitted.** Name "Amazon Listing QA Checker" has NOT
  been availability-checked on Partner Center — check it when
  creating the draft (the plain "Offline PDF Toolkit" name was taken,
  so do not assume this one is free).
- Workflow: 6th matrix entry added to `00_MSIX_Packaging/
  build-store.yml` (`app_dir: 08_AmazonQA`, `exe_name: AmazonQA`,
  `app_id: ChungTran.AmazonListingQAChecker`, `display_name:
  "Amazon Listing QA Checker"`). It is NOT yet on GitHub — the
  workflow file changed after the 02/12 web upload (which carried
  the 5-app version), so it must be uploaded with the next batch.
- MSIX build for this app runs with the next workflow_dispatch
  after the file reaches GitHub.

## Honest limits
- Text only — no image checks (main image white background,
  product ≥85% of frame, ≥1,000 px longest side).
- General limits only; category-specific caps are not modelled.
- The 75-char rule excludes Saudi Arabia, Egypt, Turkey, UAE.
- The moderator claim that spaces/punctuation do not count toward
  the 250-byte search-terms limit is unverified — the app counts
  raw UTF-8 bytes (conservative).
