# Offline Shift Scheduler for Small Shops — Build Report (v1.0)

Built 04/12/2026 from file 18 (mobile top-10 research, app #1 —
modelled on HotSchedules, #2 top paid iOS + #3 top paid Google Play,
$2.99 mobile). Desktop version: offline, one-time $9.99 Pro unlock.

## What was built

`~/workspace/your_files/TrienKhai_Vong11/24_ShiftScheduler/`

- `shift_sched.py` — engine (stdlib + reportlab for PDF only).
  Staff roster (name, role, weekly hour cap, default 40 h),
  locations, shift templates (name, start/end HH:MM, min staff for
  cover), assignments in one local `data.json`. Three conflict
  checks: OVERLAP (absolute-minute intervals, so an overnight
  shift ending after midnight overlaps correctly), OVERTIME
  (week total over the person's cap), UNDERSTAFFED (a shift with
  min_staff > 0 has too few people on a day, per location).
  CSV export (9 columns, sorted by date/start) and a printable
  PDF rota (landscape A4: staff × days grid, hours vs cap,
  conflict list). Copy-previous-week (Pro, duplicates skipped).
- `app.py` — tkinter GUI: week grid (7 days × shift templates),
  click a cell to tick who works it; staff panel with weekly
  hours vs cap; conflicts panel with coloured tags; amber cells
  for understaffed, red bold for overlap. Free/Pro gating,
  licence key `SHIFT-` + 8 hex (digit-sum mod 16 == 0; test key
  `SHIFT-00000000`, screenshots only). Screenshot mode:
  `app.py --screenshot <output-path> good|bad|pro`.
- `test_desktop.py` — **108 checks, 108 passed** (fresh venv,
  reportlab 5.1.3 + pypdf 7.2.0). Covers keys, time parsing and
  overnight durations, week-Monday math, Free/Pro caps (5 staff /
  1 location / 1 week vs 30 / multi / unlimited), assignment
  validation, all three conflict types incl. the overnight
  edge cases, hours math, week summary, CSV + PDF contents
  (verified with pypdf), JSON round-trip and corrupt-file
  recovery, copy-week rules.
- `tests/make_samples.py` + `samples/` — Bean & Leaf Cafe:
  `sample_good.json` (5 staff, 28 assignments, 0 conflicts) and
  `sample_limit.json` (exactly 1 OVERLAP + 1 OVERTIME + 1
  UNDERSTAFFED, verified by the engine).
- `requirements.txt` (reportlab==5.1.3), `STORE_LISTING.md`,
  `README.md`, this report.
- Screenshots 1280×800 in `00_MSIX_Packaging/screenshots/`:
  `shift_good.png`, `shift_bad.png`, `shift_pro.png` — all three
  read by eye (see below).

## Free vs Pro (implemented)

| | Free | Pro ($9.99 one-time) |
|---|---|---|
| Locations | 1 | multiple |
| Staff | up to 5 | up to 30 |
| Weeks | a single week | unlimited |
| Export | CSV | CSV + PDF |
| Copy previous week | — | yes |

## Bugs found and fixed during the build

- Two failing assertions were wrong expectations in my own
  tests, not engine bugs — verified by hand before correcting
  the tests: the understaffed count for a near-empty week is 20
  (not 6 — Morning 7 days + Afternoon 6 + Evening 7), and
  `overlap_keys` flags 3 cells for the overnight test (Night Mon
  20:00–00:00 also overlaps Late Mon 22:00–02:00, as it should).
- Cleaned up two rough spots in the first engine draft: a
  redundant branch in the staff-cap check, and a leftover
  `h_style.text if False else ...` expression in the PDF
  conflicts heading.
- Screenshot review found two real layout defects, both fixed
  and re-shot: the staff Hours column was clipped ("24.0 / 4C"
  — panel widened 250→285 px, Hours column 62→82 px) and the
  "Activate Pro" button was squeezed to "A" in Pro mode (the
  button is now hidden once Pro is unlocked; the Pro status
  line was also shortened so it fits).

## Hand checks (by eye, not just tests)

- `shift_good.png`: clean grid, all names readable, "No
  conflicts" in green, status line complete.
- `shift_bad.png`: Monday Morning cell red bold (Ana overlaps),
  Dan's hours red (80.0 / 40h), Tuesday Evening amber
  (understaffed), all three conflict lines visible.
- `shift_pro.png`: "PRO version — unlocked" in green, PDF and
  Copy buttons enabled, status line complete.
- Fresh launch with no `data.json`: app starts, seeds one
  location + 4 standard shifts, creates no file until the user
  changes something.

## Honest limits (in the listing, the README and the app footer)

- Manual assignment + conflict warnings only — no automatic
  scheduler or optimiser in v1.0.
- No cloud sync, no mobile app, no time-clock.
- No payroll or tax computation — hours only, no pay math.
- Homebase offers a free web-based scheduler; this app sells on
  being offline, one-time payment, and needing no account.

## Notes

- One transient `EDQUOT` (disk quota) error interrupted an
  engine edit mid-build; the file was intact and the write
  succeeded on retry — no data lost.
- Not done here (separate step, by design): GitHub push,
  MSIX packaging workflow edit, Partner Center submission.
