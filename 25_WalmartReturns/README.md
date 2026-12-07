# Returns Watcher for Walmart

Watch every SKU's seller-fault return rate before Walmart's
item-level enforcement (from January 2027) flags it. Offline
desktop app, no account, no subscription.

## The rule (Walmart, announced 06/11/2026)

From 01/2027 Walmart enforces Return Rate per ITEM: an item
with a high rate of seller-responsible returns can be warned
about or temporarily removed even when the account's overall
rate still meets the standard. Account-level standards are
unchanged: at most **6% for new items, 9% for resold items**,
measured over a rolling 60-day window.

**What Walmart has NOT published:** no item-level threshold,
no exact start date inside January 2027, no minimum sample
size. This app therefore **never shows a "safe threshold"**
and never promises an item is safe. Flags use the 6%/9%
account-level standards as a **reference only**, and every
flag says so.

## How it works

1. Export two CSV files by hand from Walmart Seller Center:
   the **Returns report** (what came back) and the **Orders
   report** (what sold — the denominator of every rate).
2. Import them. The importer maps common header variants and
   reports missing columns instead of guessing.
3. Per SKU, over the rolling 60 days, the app computes:
   seller-fault returned units / units sold.
4. Flags: **RED** (rate above the 6%/9% reference), **YELLOW**
   (rate rising fast: recent 30 days ≥ 1.5× prior 30 days and
   up ≥ 2 points), **UNKNOWN** (no sales data), **OK**.
5. Action List tab: flagged SKUs first, top return reason +
   suggested fix (packaging, listing accuracy, pick/pack).

No Orders report for a SKU? Type its units sold + condition
(new/resold) by hand in the "Units sold by hand" form. No
sales data at all → the rate is UNKNOWN, never guessed.

## Free vs Pro

- **Free:** 1 store, 10 SKUs tracked.
- **Pro ($19.99 one-time):** unlimited SKUs, multiple stores,
  action-list CSV + action-report TXT exports. Unlock with an
  offline licence key: `WALRET-` + 8 hex digits, digit-sum mod
  16 == 0. Test key (screenshots only, never ship):
  `WALRET-00000000`.

## Run

```bash
python3 app.py            # normal use (data in returns_data.json)
python3 app.py --screenshot <output-path> <mode>   # mode: good|bad|pro
python3 test_desktop.py   # full test suite, 110 checks
```

Standard library only — no third-party dependencies.
Screenshots use `mss` (test-only, in a venv).

## Honest limits

- The Returns/Orders report column names could NOT be
  verified against a real Seller Center export (no account
  was available). The assumed layout is documented in
  `returns_watch.py`; the importer reports missing columns
  instead of guessing, and bad rows are reported with line
  numbers, never silently fixed.
- A rate needs units sold; without sales data the rate is
  unknown, never 0%.
- Return reasons are classified by a documented keyword
  table; an unclassifiable reason counts in total returns
  but not in the seller-fault rate.
- The app only watches and suggests fixes. It never predicts
  whether Walmart will remove a listing, never downloads data
  from Walmart, and never files anything anywhere.
- Flags are a heuristic. Walmart may publish an item-level
  threshold or add its own warnings at any time.

## Files

- `returns_watch.py` — engine: CSV import, reason
  classification, rates, trends, flags, exports, licence key.
- `app.py` — tkinter GUI, Free/Pro gating, demo modes.
- `test_desktop.py` — 110 checks, all hand-computed.
- `tests/make_samples.py` — regenerates the sample CSVs.
- `tests/shoot.py` — takes the 3 Store screenshots (Xvfb :96).
- `samples/` — sample Returns + Orders CSVs + a bad CSV.
- `STORE_LISTING.md` — Store listing copy (name "Returns
  Watcher for Walmart" — the "...for Walmart" form, never
  opening with the platform name, per the 10.1.1.1 lesson).
