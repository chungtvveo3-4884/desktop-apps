# BUILD REPORT — Etsy Shop Profit Calculator v1.0.0 (02/12/2026)

## Decision
Chung ordered "làm hết tất cả" (02/12/2026 19:24) after research
round 3 (file 15). This is batch 3, app #1 of that order: Etsy
Shop Profit Calculator — file 13 #6, DEMOTED in the research
because free web calculators are already very good (sellerniche
61-country fee table updated 13/11/2026, size.ly, etsyfees.com
which sells EtsyFees Pro $19 one-time). It is only worth building
as a bundle companion to the Etsy Listing QA Checker, for the same
seller audience: QA the listing text + price it profitably.
Price $7.99 (cheaper than the $9.99 QA apps, matching the
"bundle companion" role). This is a price + offline + batch play,
NOT a features play — the web calculators already do single-item
math for free.

## Files
`~/workspace/your_files/TrienKhai_Vong11/19_EtsyCalc/`
- `etsy_calc.py` — engine: Decimal money (half-up per fee line),
  US fee table (listing $0.20, transaction 6.5% of price +
  shipping charged, processing 3% + $0.25, Offsite Ads 12%/15%),
  net profit, margin, breakeven price, suggested price for a
  target margin, 3-price compare, batch CSV, scenarios JSON,
  licence-key validation.
- `app.py` — tkinter GUI, Free/Pro gating, `--screenshot` demo
  mode, honest-limits footer line.
- `tests/make_samples.py` — generates the two sample items.
- `test_desktop.py` — **100 assertions, 100/100 PASS, exit 0**
  (system python3, stdlib only).
- `samples/sample_good.txt` — Handmade Ceramic Mug $29.99,
  profit $12.39, margin 41.31%.
- `samples/sample_bad.txt` — Resin Keychain $12.00, 12% Offsite
  Ads, profit -$10.03, margin -83.58%.
- `requirements.txt` — stdlib only (mss test-only, for screenshots).
- `STORE_LISTING.md`, `README.md`, this file.
- Screenshots: `00_MSIX_Packaging/screenshots/etsycalc_free_good.png`,
  `etsycalc_free_bad.png`, `etsycalc_pro_good.png` (1280x800).

## Hand-check (verified by hand AND by test)
Item: sale price **$25.00**, materials **$5.00**, labor **1 h x $4
= $4.00**, actual shipping **$3.50**, shipping charged **$0**,
no Offsite Ads, target margin 40%:
- Revenue: $25.00
- Listing fee: $0.20
- Transaction fee: 6.5% x $25.00 = $1.625 -> **$1.63** (half-up)
- Payment processing: 3% x $25.00 + $0.25 = $0.75 + $0.25
  = **$1.00**
- Offsite Ads fee: **$0.00**
- Total Etsy fees: **$2.83**
- Total costs: $5.00 + $4.00 + $3.50 = **$12.50**
- Net profit: $25.00 - $2.83 - $12.50 = **$9.67**
- Margin: $9.67 / $25.00 = **38.68%**
- Breakeven price: **$14.31** (profit at $14.31 is $0.00;
  at $14.30 it is -$0.01)
- Suggested price for 40% margin: **$25.65** (profit $10.26,
  margin exactly 40.00%; at $25.64 the margin is 39.98%)

## Verification (02/12/2026)
- `python3 test_desktop.py` — **100/100 PASS**, exit 0.
  Covers: money parsing ("$1,234.56", empty -> 0, non-number /
  negative rejected, percent 0-100); the $25 hand-check line by
  line (each fee, total fees $2.83, costs $12.50, net $9.67,
  margin 38.68%, breakeven $14.31, suggested $25.65); breakeven
  and suggested-price guarantees (profit/margin at the printed
  price meets the target, 1 cent below fails; unreachable
  targets 95%/100% return None; 0% target == breakeven);
  shipping charged included in the fee base (price $20 + $5
  shipping -> revenue $25, same fees as the $25 hand-check);
  Offsite Ads 12% ($3.00, net $6.67) and 15% ($3.75, net
  $5.92); half-up rounding (2.675 -> 2.68, 0.005 -> 0.01,
  1.004 -> 1.00, 6.5% of $10.07 = $0.65); margin edge cases
  (zero revenue -> margin None, net -$12.95; $10 item -> net
  -$3.90; breakeven price -> net $0.00, margin 0.00%); labor
  math (0.5 h x $12 = $6.00); both samples (good: profit
  $12.39, margin 41.31%, breakeven $16.30, suggested $29.22;
  bad: profit -$10.03, margin -83.58%, breakeven $24.77);
  parse/render round-trip; rendered result text; 3-price
  compare ($20 -> $5.15, $25 -> $9.67, $30 -> $14.20,
  profits and margins rise with price); batch CSV (3 rows incl.
  one bad row -> error column, round-trip keeps values, 0-row
  batch -> 0 rows); scenarios (missing/corrupt file -> empty
  list, bad row skipped, round-trip keeps price and ads rate);
  input validation (negative price, bad ads rate rejected;
  "0"/"12%" normalize to none/12); licence keys (test key
  ETSYCALC-00000000 valid, lowercase/whitespace accepted, wrong
  prefix, bad checksum, short, non-hex, empty rejected;
  ETSYCALC-11111119 valid, digit sum 16).
- Screenshots (1280x800, Xvfb display :88, **visually checked
  by reading the PNGs back**): `etsycalc_free_good.png` (Free,
  Handmade Ceramic Mug, net profit $12.39 green, margin 41.31%,
  breakeven $16.30, suggested $29.22),
  `etsycalc_free_bad.png` (Free, Resin Keychain, Offsite Ads
  12% line $1.44, net profit -$10.03 red, margin -83.58%,
  breakeven $24.77, suggested $50.52),
  `etsycalc_pro_good.png` (PRO unlocked, Pro buttons enabled,
  Compare 3 prices table $12 -> -$10.03 / -83.58%, $18 ->
  -$5.32 / -29.56%, $24 -> -$0.61 / -2.54% — all three rows
  re-checked by hand). **No overflow, no text cut at the right
  edge in any shot.** All breakdown lines are short on purpose;
  the long fee-table note lives in the footer with wraplength
  1260, not in a table column (Image Resizer lesson applied).

## Bugs found and fixed before shipping
1. **Sample parser used field names, samples use labels.**
   `parse_sample` checked `key in SAMPLE_FIELDS` ("labor_rate")
   but the sample files (and `render_sample`) use labels
   ("Labor rate ($/h)"). Every sample field parsed as blank, so
   the good sample calculated as a $0-cost item. Fixed: build a
   label -> field map from `LABELS` and parse by label. Caught by
   the test suite (10 failures), not by eye.
2. **Two hand-computed test expectations were wrong.**
   Compare row 1 ($20 item): I wrote net $4.67, the correct
   value is $5.15 ($20 - $2.35 fees - $12.50 costs). Row 3 ($30
   item): I wrote $14.67, the correct value is $14.20
   ($30 - $3.30 - $12.50). Fixed the expectations; the engine
   was right both times.
3. **(Test hygiene)** A sloppy loss-making assertion ("net
   -$5.42") was rewritten before the run: the correct value is
   -$3.90 ($10 - $1.40 fees - $12.50 costs).
4. **Breakeven could overshoot by 1 cent.** The formula rounds
   the breakeven price UP to the cent, but the rounded fee lines
   can make the cent below also break even (bad sample: formula
   said $24.78, $24.77 already gives exactly $0.00). Fixed: after
   finding a working price, step back down while the rounded fee
   math still breaks even (same for suggested price). The printed
   price is now the lowest one that works.

## Pricing / licensing
Free (Store) — Pro $7.99 one-time, offline licence key.
Key: `ETSYCALC-` + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): `ETSYCALC-00000000`.

## Store status
- **Not yet submitted — and NOT to be submitted by this task.**
  Name "Etsy Shop Profit Calculator" has NOT been
  availability-checked on Partner Center — check it when
  creating the draft (the plain "Offline PDF Toolkit" name was
  taken, so do not assume this one is free).
- No GitHub push, no workflow change in this task (per order:
  build + verify local only). When it ships: add a matrix entry
  to `00_MSIX_Packaging/build-store.yml` (`app_dir:
  19_EtsyCalc`, `exe_name: EtsyCalc`, `app_id:
  ChungTran.EtsyShopProfitCalculator`, `display_name: "Etsy
  Shop Profit Calculator"`). The app is stdlib-only, so no
  requirements change is needed in the workflow.

## Honest limits
- Fees use the US table (listing $0.20, transaction 6.5%,
  processing 3% + $0.25, Offsite Ads 12%/15%). Etsy fees vary
  by country and change over time — verify on Etsy before using
  the numbers to set real prices.
- Transaction, processing and Offsite Ads fees are charged on
  price + shipping charged (the total paid by the buyer) — that
  is Etsy's rule and the app applies it.
- No income tax, no Etsy Ads spend, no regulatory operating
  fees (vary by country/state).
- No shop data import — numbers are entered by hand, or batch
  CSV in Pro. The app never contacts Etsy.
- Fully offline. No account, no subscription.
