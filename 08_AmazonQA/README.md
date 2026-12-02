# Amazon Listing QA Checker — README

Offline desktop app that checks an Amazon product listing against the
rules in force in 2026 and fixes the mechanical errors in one click.

## What it checks (30 rules, A01–A30)

**Title** — 75 characters max for non-media (Amazon's 27/07/2026
update), 200 hard cap, banned characters (`! $ ? _ { } ^ ¬ ¦`),
no word more than twice (singular/plural count as one word; brand
words and stop words exempt), no ALL CAPS, no promotional or
subjective terms, title starts with the brand name, numerals not
spelled-out numbers, title + Item Highlights combined under 200.

**Item Highlights** — 125 characters max (new field, only submittable
when the title is 75 or fewer).

**Bullets** — at least 3 bullets, each more than 10 and fewer than
255 characters; no banned characters (`™ ® € … † ‡ ¢ £ ¥ © ± ~`),
no emojis, no prohibited claims (eco-friendly, environmentally
friendly, anti-microbial, anti-bacterial, made from bamboo/soy),
no guarantee or refund language, no ASINs or placeholders
(N/A, TBD, COPY PENDING), no URLs or contact details, no duplicate
bullets, capital first letter, no trailing period.

**Description** — 2,000 characters max (HTML tags count), no phone
numbers, emails, URLs or price/delivery offers, no HTML or JavaScript
except `<br>` line breaks.

**Backend search terms** — under 250 UTF-8 bytes (over the limit
Amazon ignores the whole field silently), no words already in the
title or brand, no stop words or commas, no repeated words.

**Brand** — field filled in, under 50 characters.

## Free vs Pro

- **Free:** 10 core checks (A01–A10) + basic fix (remove banned
  characters from the title and bullets, drop empty bullets) + export.
- **Pro ($9.99 one-time):** all 30 checks + full auto-fix + export.
  The fixer trims titles, highlights, bullets and the description to
  the limits, removes banned characters, prohibited claims, guarantee
  phrases, links and duplicate bullets, and cleans search terms.
  Issues that need a human decision (promotional wording, brand order,
  bullets too short to fix, empty description, missing brand) stay
  flagged — the app never rewrites your wording for you.

Licence key format: `AMAZONQA-` + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): `AMAZONQA-00000000`.

## Input format

Paste a listing into the fields, or import a plain-text file:

```
Title: Northvale Insulated Water Bottle, 32 oz Stainless Steel, Leak-Proof Lid
Brand: Northvale
Item Highlights: Double-wall vacuum insulation, BPA-free lid, fits most car cup holders
Bullets:
- Stainless Steel Body: 18/8 steel with a powder-coated finish; dishwasher-safe lid
- Capacity: Holds 32 oz; marked at every 8 oz
Description:
Insulated stainless steel water bottle with a leak-proof twist lid.
Search Terms: hydration flask gym school hiking thermos
Media: no
```

Set `Media: yes` for books, music and video — the 75-character title
rule does not apply to media categories.

## Run

```
python3 app.py                  # GUI
python3 app.py --screenshot good|bad|pro   # demo mode (Store screenshots)
python3 test_desktop.py         # test suite (93 assertions, stdlib only)
```

## Honest limits

- The app checks listing **text only**. It cannot check product
  images (main image white background, product ≥85% of frame, longest
  side ≥1,000 px) — those need a human look.
- Amazon's category-specific limits vary (some categories cap titles
  below 200, some bullet fields allow up to 500). The app enforces
  the general limits above; category exceptions are not modelled.
- The 75-character title rule applies to all marketplaces except
  Saudi Arabia, Egypt, Turkey and UAE.
- One moderator note in the sources — that spaces and punctuation are
  not counted toward the 250-byte search-terms limit — is unverified,
  so the app counts raw UTF-8 bytes (the conservative measure).
- Amazon rewrites non-compliant titles gradually to its AI
  recommendation; brand owners get 14 days to review in Review
  Listings Changes. This app helps you fix the title first, so Amazon
  does not rewrite it for you.

## Sources (verified 02/12/2026)

- WizFalcon, "Amazon Title and Bullet Point Rules 2026"
  (updated Oct 2026, links Amazon's own Seller Central pages).
- Fecoms, "Amazon Listing Character Limits & Rules: The 2026
  Compliance Cheat Sheet".
