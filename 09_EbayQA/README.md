# eBay Listing QA Checker — README

Offline desktop app that checks an eBay listing against the rules in
force in 2026 and fixes the mechanical errors in one click.

## What it checks (30 rules, E01–E30)

**Title** — 80 characters max, never empty, at least 40 characters
of real search words, no question mark (eBay treats it as
misleading), no ALL CAPS, no decorative symbols (`* ! ~ ^ | @`,
stars, emojis, "L@@K"-style filler), no word more than twice
(singular/plural count as one word; brand words and stop words
exempt), title starts with the brand name, no comparisons with
another product ("better than", "vs.", "cheaper than", "beats",
"outperforms"), no vehicle makes (Ford, Toyota, Honda, Chevrolet,
BMW, Mercedes, Nissan, Hyundai, Kia, Jeep, Ram, GMC, Volkswagen,
Audi, Subaru, Mazda, Lexus — they belong in the fitment tool).

**Subtitle** — 55 characters max (a paid feature); no more than 60%
of its words repeated from the title.

**Item specifics** — at least one specific, at least 4 filled, no
empty or placeholder values ("N/A", "TBD", "unknown", "-"); "Does
not apply" is legitimate only for product identifier keys
(UPC/EAN/ISBN/MPN); Brand specific present when the Brand field is
set; a product identifier present or marked "Does not apply".

**Category** — filled in, most specific category for the item.

**Description** — never empty, not one unbroken wall of text (under
3 line breaks and over 500 characters), no phone numbers, emails or
URLs, no `<script>`, `<iframe>` or `<form>` elements, no vehicle
makes typed in the text.

**Photos** — at least 1 photo (3+ recommended, up to 24 free),
longest side at least 500 px (800–1600 px recommended), plain
white/neutral background, no added text, borders, logos or
watermarks.

**Listing terms + price** — return policy set, handling time set,
price present and above zero.

## Free vs Pro

- **Free:** 10 core checks (E01–E10) + basic fix (strip "?" and
  decorative symbols from the title, drop empty/placeholder
  specifics) + export.
- **Pro ($9.99 one-time):** all 30 checks + full auto-fix + batch
  folder. The fixer trims the title and subtitle to the limits,
  de-caps ALL-CAPS words, drops 3rd+ occurrences of a repeated
  title word, removes comparison phrases, adds a missing Brand
  specific, splits the description into one sentence per line, and
  strips links, contact details and dangerous tags. Issues that
  need a human decision (vehicle makes, subtitle overlap, missing
  specifics, photos, return policy, handling time, price) stay
  flagged — the app never invents words, prices, photos or
  specifics.

Licence key format: `EBAYQA-` + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): `EBAYQA-00000000`.

## Input format

Paste a listing into the fields, or import a plain-text file:

```
Title: Nike Air Force 1 '07 Mens White Leather Sneakers Size 10 CW2288-111 New In Box
Subtitle: 
Brand: Nike
Category: Men's Shoes > Athletic Shoes
Item Specifics:
Brand: Nike
Model: Air Force 1 '07
Color: White
Size: 10
Style Code: CW2288-111
Material: Leather
Condition: New
MPN: CW2288-111
UPC: Does not apply
Description:
Nike Air Force 1 '07 men's sneakers in white leather.
Size 10, style code CW2288-111, brand new in box.
Includes original laces and box.
Ships from a smoke-free home.
Photos: 8
Photo Longest Side: 1600
Photo Background: white
Photo Text: no
Return Policy: 30-day returns
Handling Time: 1 day
Price: 89.99
```

Photo facts (count, longest side, background, text/borders) are
entered by the user — the app checks text only and cannot analyse
image pixels.

## Run

```
python3 app.py                  # GUI
python3 app.py --screenshot good|bad|pro   # demo mode (Store screenshots)
python3 test_desktop.py         # test suite (168 assertions, stdlib only)
```

## Honest limits

- The app checks listing **text only**. It cannot check product
  images (main image white background, product filling the frame,
  longest side ≥500 px) — photo facts are user-entered, and a human
  still has to look at the photos.
- Category-specific required specifics are **not modelled**: the app
  checks that specifics exist and are filled, not the per-category
  rule table (eBay requires different fields per category).
- Price is checked for **presence only** — whether a price is in the
  right market range needs live sold-item data, which an offline
  app cannot see.
- eBay rules change without notice. Rule version recorded in the
  app: eBay rules as verified 02/12/2026.
- Duplicate identical fixed-price listings are limited by eBay
  policy, and Best Match also weighs seller track record and
  popularity — neither can be checked offline.

## Sources (verified 02/12/2026)

- OC Designs Online, "eBay Titles" (Oct 2026)
  (https://www.ocdesignsonline.com/blog/2026/10/ebay-titles/).
- easync, "Optimize eBay Listings for SEO"
  (https://easync.io/articles/optimize-ebay-listings-for-seo/).
