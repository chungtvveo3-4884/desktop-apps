# Returns Watcher for Walmart — Microsoft Store listing

## App name
**Returns Watcher for Walmart**

## Short description (Store, 1 line)
Watch every SKU's seller-fault return rate before Walmart's
item-level enforcement flags it — offline, no subscription.

## Description
From January 2027, Walmart enforces Return Rate at the ITEM
level: an item with a high rate of seller-responsible returns
can be warned about or temporarily removed even when the
account's overall rate still meets the standard. The
account-level standards are unchanged — at most 6% for new
items, 9% for resold items, measured over a rolling 60 days —
but Walmart has NOT published an item-level threshold, so a
seller cannot watch this by eye. Returns Watcher does the
watching, fully offline:

- Import your Returns report CSV and your Orders report CSV
  from Seller Center (by hand — the app never downloads
  anything from Walmart and never calls any Walmart service).
  The importer maps common header variants and reports missing
  columns instead of guessing.
- Seller-fault return rate per SKU over the rolling 60-day
  window: seller-responsible returned units divided by units
  sold. Return reasons are classified by a documented table
  (damage/defect/wrong item/not as described = seller fault;
  changed mind/ordered wrong = buyer; late delivery = other).
  A reason that cannot be classified counts in total returns
  but never in the seller-fault rate, and is shown as
  unclassified.
- Flags: RED when the seller-fault rate is above the 6% (new)
  / 9% (resold) account-level reference, YELLOW when the rate
  is rising fast (recent 30 days at least 1.5x the prior 30
  days and up 2 points or more), UNKNOWN when a SKU has no
  sales data. Every flag states that the 6%/9% standards are
  account-level references — Walmart has not published an
  item-level threshold, and the app never promises an item is
  safe from removal.
- Trend per SKU: recent-30-day rate vs prior-30-day rate.
- Action list: flagged SKUs first, with the top return reason
  and a suggested fix (packaging, listing accuracy, pick/pack
  checks).
- Units sold by hand: when no Orders report covers a SKU, type
  its units sold and condition (new/resold) directly.
- Multiple stores (Pro).

The free version tracks 1 store and 10 SKUs. Pro ($19.99
one-time) unlocks unlimited SKUs, multiple stores, and
action-list CSV + action-report exports. Everything runs
offline. No account, no subscription.

Honest limits, stated in the app: the Returns/Orders report
column names could not be verified against a real Seller
Center export — the importer reports missing columns instead
of guessing, and the assumed layout is documented in the
app. A rate needs units sold; without sales data the rate is
unknown, never guessed and never 0%. The app only watches and
suggests fixes — it never predicts whether Walmart will remove
a listing and never files anything anywhere. Flags are a
heuristic: Walmart may publish an item-level threshold or add
its own warnings at any time.

## Keywords (7)
walmart returns, return rate tracker, walmart seller tools,
item return rate, seller account health, returns report,
walmart returns watcher

## Category
Productivity

## Age rating
Everyone / 3+

## Pricing
Free (Store) — Pro $19.99 one-time, unlocked in-app with an
offline licence key.

## Screenshots (1280x800, in order)
1. `walmart_returns_good.png` — Free version, 3 SKUs all
   within the reference: rates 0.00–2.00%, no flags.
2. `walmart_returns_bad.png` — Free version, trouble: 1 red
   (9.00%), 1 yellow (rising 0.0% → 6.7%), 1 rate unknown
   (no sales data).
3. `walmart_returns_pro.png` — Pro version unlocked, 12 SKUs
   tracked (Free stops at 10), action-list and report exports
   enabled.

## Privacy
The app collects no personal information and runs locally. It
reads and writes only the returns data file and the CSV files
the user chooses. It makes no network requests.
