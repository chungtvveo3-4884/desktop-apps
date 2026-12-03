# Amazon Returns Tracker — Build Report v1.0

## What it is
One offline desktop app (Python stdlib + tkinter) for Amazon.com
sellers, merging file-16 candidates #2 (FBM Returns Deadline
Tracker) and #4 (FBA Reimbursement Finder) into a single Pro
$14.99 app, as decided in the "Làm tất cả" order of 03/12/2026.

- **Tab 1 — FBM Returns:** manual RMA list with the three
  return clocks (7-day label / 4-day refund after receipt /
  30-day SAFE-T) + breakeven suggestion (upload label vs
  returnless refund).
- **Tab 2 — FBA Reimbursements:** import the FBA Customer
  Returns, Reimbursements and Inventory Adjustments CSVs,
  reconcile returns against money already paid, list
  unreimbursed orders with amount + SAFE-T days left, export a
  claim list (CSV) to file by hand in Seller Central.

## Tests: 137/137 PASS
Run: `python3 test_desktop.py` (exit 0, no network, no GUI).
Hand-checks asserted line by line:

- RMA requested 2026-12-01, "today" 2026-12-03: label due
  2026-12-08 (5 days left, OK), SAFE-T due 2026-12-31
  (28 days left). Label $7.33 < order $29.99 → "Upload label",
  saving $22.66.
- RMA requested 2026-11-24, received 2026-11-29, today
  2026-12-03: label clock off, refund due 2026-12-03
  (0 days left, DUE TODAY), SAFE-T due 2026-12-24 (21 days).
- $2.98 sticker, label $7.33 → "Refund without return",
  saving $4.35. Tie ($7.33 == $7.33) → returnless.
- Clock boundaries: 7 days ago → 0 days left (DUE TODAY);
  8 days → −1 (OVERDUE); 5 days → 2 left (DUE SOON). Weekend
  test: request Friday 2026-11-27 → deadline Friday 2026-12-04
  (calendar days — the weekend does NOT extend it).
- Reconciliation on the samples: 4 returns, 2 reimbursed
  ($2.98, $12.50), 2 candidates (mug SAFE-T 24 days left,
  lamp 17 days left); unknown amounts shown as unknown, never
  $0; total known owed $0.00 with 2 unknown.
- CSV auto-detection: `order-id` / `Order ID` / `order_id`
  all map; missing columns reported, never guessed; bad rows
  reported with line numbers.
- Licence key: `AMAZRET-00000000` valid; bad checksum, wrong
  prefix, short key, non-hex all rejected.

## Real bugs found by tests / screenshots — all fixed

1. **Inventory Adjustments has no order id (engine bug,
   caught by tests).** The first version required `order_id`
   on every report row, so the Adjustments file read 0 rows.
   Real Adjustments reports are keyed by FNSKU/SKU, not order
   id. Fixed: adjustments require fnsku-or-sku, and
   `reconcile()` indexes adjustments by FNSKU (fallback SKU).
   Regression-tested (sample adjustments now read 2 rows; the
   mug candidate shows "Damaged at warehouse").
2. **pack inside a grid-managed frame (GUI crash, caught by
   the screenshot run).** The "Load FBM sample" button used
   `.pack()` inside a LabelFrame whose other children use
   `.grid()` → `TclError`. Fixed to `.grid()`.
3. **Details-column truncation (caught by eye-checking the
   screenshots).** First shots cut the Order ID, SKU, clock
   cells and the last button ("Export due..."). Fixed with the
   established pattern: compact clock cells (`12-01 · 2d
   overdue`), fixed column widths summing ≤ ~935px, full
   detail line under the table (default-selects first OVERDUE,
   else first DUE SOON), button bars split into two rows,
   "Cheaper move" header shortened to "Cheaper", long Notes
   cells shortened at a word boundary (44 chars + " …").
   All 3 screenshots re-taken and eye-checked clean.
4. **Sibling subagent's window captured in one screenshot.**
   The first `amazret_free_good.png` showed the parallel
   Seller Toolkit build — both subagents were using Xvfb :97.
   Fixed by moving this app's screenshots to a fresh display
   :95 and re-shooting; the bad file was replaced, not kept.

## Honest limits (in the app footer, README and listing)

- FBM returns are entered BY HAND. No Seller Central account
  was available while building, so the Manage Returns CSV
  export could NOT be verified — manual entry is the primary
  input, stated as such in all three files. Do not present
  the app as auto-importing FBM returns.
- The app only FINDS money and counts deadlines; it never
  files a claim — claims are filed by hand in Seller Central.
- Labels sent only through buyer messaging do not count
  toward the 7-day rule; heavy/bulky items are temporarily
  excluded from that rule.
- Amounts are unknown when the report has no price column —
  shown as unknown, never $0.
- Amazon changes report formats without notice; the importer
  reports missing columns instead of guessing.
- Default label cost $7.33 (USPS Ground Advantage, ~4 oz,
  per file 16) is editable per RMA; real label cost varies by
  weight, size and zone.
- The 7-day rule is in force 18/12/2026; the refund and
  SAFE-T clocks are the pre-existing Amazon clocks.

## Files
- `amazon_returns.py` — engine (stdlib only)
- `app.py` — tkinter GUI (`--screenshot good|bad|pro`)
- `test_desktop.py` — 137 tests
- `tests/make_samples.py`, `tests/shoot.py`,
  `tests/check_fba_tab.py` (FBA-tab verification only)
- `samples/` — 4 CSV samples
- `requirements.txt` (stdlib only), `STORE_LISTING.md`,
  `README.md`, `BUILD_REPORT.md` (this file)

## Screenshots (1280x800, eye-checked)
- `amazret_free_good.png` — Free, 3 returns all on time.
- `amazret_free_bad.png` — Free, 2 overdue + 1 due today;
  $2.98 sticker shows "Returnless".
- `amazret_pro_good.png` — Pro, 7 open returns (Free stops
  at 5), Pro buttons enabled.
- FBA tab verified separately (`/tmp/fba_tab_check.png`,
  not a Store shot): 4 returns, 2 reimbursed, 2 candidates,
  amounts unknown shown as "—".

## Packaging notes (for the main agent)
- App dir `21_AmazonReturns`, exe name `AmazonReturns`,
  suggested Identity `ChungTran.AmazonReturnsTracker`,
  display name "Amazon Returns Tracker", version 1.0.2.0.
- No extra_data, no ffmpeg. Stdlib only.
