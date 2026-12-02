# Etsy Shop Profit Calculator — v1.0.0

Work out the real profit on every Etsy sale before you price it.
Enter the sale price, shipping charged, materials, labor and actual
shipping, tick Offsite Ads if the order came from an ad — the app
breaks down every Etsy fee (US table), the net profit per item,
the margin, the breakeven price and the price that hits your
target margin.

## Fee table (US, in force in 2026)
- Listing fee: $0.20 per item sold
- Transaction fee: 6.5% of the total charged to the buyer
  (sale price + shipping charged)
- Payment processing: 3% of the total charged + $0.25
- Offsite Ads fee: 12% (under $10,000/year) or 15% of the total
  charged, only for orders that came from an Offsite Ad

Money is Decimal, rounded half-up to the cent per fee line.
Breakeven and suggested prices are rounded UP to the cent, then
nudged until the app's own rounded fee math meets the target — so
a printed breakeven price always gives profit >= $0 and a printed
suggested price always delivers at least the target margin.

## Free vs Pro ($7.99 one-time, offline licence key)
- Free: calculate one item at a time, full fee breakdown, net
  profit, margin, breakeven price, suggested price, export result.
- Pro: everything in Free + save/load named scenarios, compare
  3 prices side by side, batch CSV (import a list of items,
  export a profit table).

Key format: `ETSYCALC-` + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): `ETSYCALC-00000000`.

## Run
    python3 app.py

Screenshots (Store listing):
    python3 app.py --screenshot good|bad|pro

Tests (stdlib only, no GUI, no network):
    python3 test_desktop.py

## Honest limits (also shown in the app footer)
- Fees use the US table. Etsy fees vary by country and change
  over time — check Etsy's site before using the numbers to set
  real prices.
- No income tax, no Etsy Ads (separate daily budget), no
  regulatory operating fees (vary by country/state).
- No shop data import — enter numbers by hand (or batch CSV
  in Pro). The app never contacts Etsy.
- Fully offline. No account, no subscription.
