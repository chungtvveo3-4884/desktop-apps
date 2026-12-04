# Offline Shift Scheduler for Small Shops

Build a small shop's weekly rota offline: staff roster, shift
templates, a Monday–Sunday grid, and three conflict checks
(overlap, overtime, understaffed) before you print or export.

## Run

```bash
python3 -m venv venv
venv/bin/pip install -r requirements.txt
venv/bin/python app.py
```

Data is stored in `data.json` next to the app (created on first
run, seeded with one location — "Main Street" — and the four
standard shifts: Morning 08:00–12:00, Afternoon 12:00–16:00,
Evening 16:00–20:00, Night 20:00–00:00).

## Use

- **Staff** (left panel): Add staff with a name, role and weekly
  hour cap (default 40 h). The hours column shows this week's
  total against the cap; over-cap staff show in red.
- **Grid** (centre): click a cell to tick who works that shift on
  that day. Cells that need cover and have too few people turn
  amber; a person caught in an overlap shows in red bold.
- **Conflicts** (bottom): every problem in the week, with type:
  OVERLAP, OVERTIME, UNDERSTAFFED. Fix them before printing.
- **Week**: ◀ Prev / Next ▶ move a week; "This week" jumps back.
- **Export CSV**: the whole week, one row per assignment.
- **Export PDF (Pro)**: printable rota — staff × days grid with
  hours and the conflict list.
- **Copy previous week (Pro)**: copies last week's assignments
  into this week (duplicates skipped).

## Free vs Pro

| | Free | Pro ($9.99 one-time) |
|---|---|---|
| Locations | 1 | multiple |
| Staff | up to 5 | up to 30 |
| Weeks | a single week | unlimited |
| Export | CSV | CSV + PDF |
| Copy previous week | — | yes |

Pro is unlocked in-app with an offline licence key:
`SHIFT-` + 8 hex digits, digit-sum mod 16 == 0. Test key for
screenshots only (never ship): `SHIFT-00000000`.

## Honest limits

- Manual assignment + conflict warnings only — v1.0 has no
  automatic scheduler or optimiser.
- No cloud sync, no mobile app, no time-clock.
- No payroll or tax computation — hours only, no pay math.
- One location per rota view; staff hours are per week.

## Tests

```bash
venv/bin/python test_desktop.py   # 108 checks, no GUI, no network
```

## Screenshots (Store)

```bash
Xvfb :91 -screen 0 1280x800x24 &
DISPLAY=:91 venv/bin/python app.py --screenshot /path/shift_good.png good
DISPLAY=:91 venv/bin/python app.py --screenshot /path/shift_bad.png bad
DISPLAY=:91 venv/bin/python app.py --screenshot /path/shift_pro.png pro
```

## Files

- `shift_sched.py` — engine: roster, templates, assignment rules,
  conflict detection, CSV/PDF export, JSON storage.
- `app.py` — tkinter GUI + screenshot demo mode.
- `test_desktop.py` — test suite (108 checks).
- `tests/make_samples.py` — regenerates `samples/*.json`.
- `samples/` — Bean & Leaf Cafe demo stores (clean + conflicts).
