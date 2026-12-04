#!/usr/bin/env python3
"""Offline Shift Scheduler for Small Shops — engine (v1.0).

A small shop (cafe, nail salon, small restaurant, 3-30 staff) builds
its weekly rota offline: staff roster, shift templates, a Monday-
Sunday grid, and three checks before the week is printed:

- OVERLAP: one person assigned two shifts whose times intersect
  (times are compared as absolute minutes, so an overnight shift
  ending after midnight is handled correctly).
- OVERTIME: a person's total hours in the week exceed their weekly
  cap (default 40 h, set per person).
- UNDERSTAFFED: a shift template that needs cover (min_staff > 0)
  has fewer people assigned than it needs on a day.

All data lives in one local JSON file; no account, no cloud.
Exports: CSV (every plan) and a printable PDF rota (Pro).

Free: 1 location, up to 5 staff, scheduling in a single week.
Pro ($9.99 one-time, offline licence key): up to 30 staff, multiple
locations, PDF export + print, copy-previous-week.
Key: SHIFT- + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): SHIFT-00000000.

v1.0 is manual assignment + conflict warnings only: no automatic
scheduler, no time-clock, no payroll or tax computation.
"""

import csv
import json
import os
import re
from datetime import date, timedelta

KEY_PREFIX = "SHIFT-"
KEY_RE = re.compile(r"^SHIFT-[0-9A-F]{8}$")
FREE_MAX_STAFF = 5
PRO_MAX_STAFF = 30
FREE_MAX_LOCATIONS = 1
DEFAULT_MAX_HOURS = 40
MIN_SHIFT_MINUTES = 30
MAX_SHIFT_MINUTES = 16 * 60
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
TEMPLATE_COLORS = ("#1f77b4", "#2ca02c", "#d62728", "#9467bd",
                   "#ff7f0e", "#17becf", "#8c564b", "#e377c2")


def validate_key(key):
    """Offline licence key: SHIFT- + 8 hex, digit-sum mod 16 == 0."""
    key = (key or "").strip().upper()
    if not KEY_RE.match(key):
        return False
    return sum(int(ch, 16) for ch in key.split("-")[1]) % 16 == 0


# ------------------------------------------------------------------- time
def parse_minutes(text):
    """'HH:MM' (24 h) -> minutes after midnight, or None if invalid."""
    if not isinstance(text, str):
        return None
    m = re.match(r"^(\d{1,2}):(\d{2})$", text.strip())
    if not m:
        return None
    hours, minutes = int(m.group(1)), int(m.group(2))
    if hours > 23 or minutes > 59:
        return None
    return hours * 60 + minutes


def format_minutes(total):
    """Minutes after midnight -> 'HH:MM' (24 h, wraps past 24 h)."""
    total = int(total) % (24 * 60)
    return f"{total // 60:02d}:{total % 60:02d}"


def shift_duration(start, end):
    """Minutes from start to end; end <= start means overnight."""
    s, e = parse_minutes(start), parse_minutes(end)
    if s is None or e is None:
        return None
    if e <= s:
        e += 24 * 60
    return e - s


def week_monday(day):
    """The Monday of the week containing `day` (a date object)."""
    return day - timedelta(days=day.weekday())


def week_dates(monday):
    """The 7 dates (Mon..Sun) of the week starting on `monday`."""
    return [monday + timedelta(days=i) for i in range(7)]


def _abs_interval(day, start, end):
    """(start, end) in absolute minutes from a fixed epoch day.

    A shift assigned on `day` runs from day+start to day+start+duration,
    so an overnight shift correctly overlaps a shift early the next day.
    """
    ordinal = day.toordinal()
    s = parse_minutes(start)
    dur = shift_duration(start, end)
    start_abs = ordinal * 24 * 60 + s
    return start_abs, start_abs + dur


# ------------------------------------------------------------------ store
def blank_store():
    return {"business": {"name": ""},
            "locations": [], "staff": [], "templates": [],
            "assignments": [], "next_staff": 1, "next_location": 1,
            "next_template": 1}


def _next_id(store, key, prefix):
    num = int(store.get(key, 1))
    store[key] = num + 1
    return f"{prefix}{num:02d}"


def get_staff(store, staff_id):
    for person in store.get("staff", []):
        if person.get("id") == staff_id:
            return person
    return None


def get_location(store, location_id):
    for loc in store.get("locations", []):
        if loc.get("id") == location_id:
            return loc
    return None


def get_template(store, template_id):
    for tpl in store.get("templates", []):
        if tpl.get("id") == template_id:
            return tpl
    return None


def staff_count(store):
    return len(store.get("staff", []))


def free_staff_limit_reached(store):
    return staff_count(store) >= FREE_MAX_STAFF


def free_location_limit_reached(store):
    return len(store.get("locations", [])) >= FREE_MAX_LOCATIONS


def add_staff(store, name, role="", max_hours=DEFAULT_MAX_HOURS,
              pro=False):
    """Append a staff member. Returns (person, error)."""
    name = (name or "").strip()
    if not name:
        return None, "Staff name is empty."
    if not pro and free_staff_limit_reached(store):
        return None, (f"Free plan allows {FREE_MAX_STAFF} staff — "
                      "upgrade to Pro ($9.99 one-time) for up to "
                      f"{PRO_MAX_STAFF}.")
    if staff_count(store) >= PRO_MAX_STAFF:
        return None, f"Pro allows up to {PRO_MAX_STAFF} staff."
    try:
        cap = int(max_hours)
    except (TypeError, ValueError):
        return None, "Weekly hour cap must be a whole number."
    if cap < 1 or cap > 80:
        return None, "Weekly hour cap must be 1-80 hours."
    person = {"id": _next_id(store, "next_staff", "S"),
              "name": name, "role": (role or "").strip(),
              "max_hours": cap}
    store.setdefault("staff", []).append(person)
    return person, ""


def remove_staff(store, staff_id):
    """Refuse to remove staff who still have assignments."""
    for a in store.get("assignments", []):
        if a.get("staff_id") == staff_id:
            return False, "Staff member still has shifts assigned."
    before = len(store.get("staff", []))
    store["staff"] = [p for p in store.get("staff", [])
                      if p.get("id") != staff_id]
    return (len(store["staff"]) < before), ""


def add_location(store, name, pro=False):
    """Append a location. Returns (location, error)."""
    name = (name or "").strip()
    if not name:
        return None, "Location name is empty."
    if not pro and free_location_limit_reached(store):
        return None, (f"Free plan allows {FREE_MAX_LOCATIONS} location "
                      "— upgrade to Pro ($9.99 one-time) for multiple "
                      "locations.")
    loc = {"id": _next_id(store, "next_location", "L"), "name": name}
    store.setdefault("locations", []).append(loc)
    return loc, ""


def remove_location(store, location_id):
    """Refuse to remove a location that still has shifts assigned."""
    for a in store.get("assignments", []):
        if a.get("location_id") == location_id:
            return False, "Location still has shifts assigned."
    before = len(store.get("locations", []))
    store["locations"] = [loc for loc in store.get("locations", [])
                          if loc.get("id") != location_id]
    return (len(store["locations"]) < before), ""


def add_template(store, name, start, end, min_staff=0, color=None):
    """Append a shift template. Returns (template, error)."""
    name = (name or "").strip()
    if not name:
        return None, "Shift name is empty."
    if any(t.get("name", "").lower() == name.lower()
           for t in store.get("templates", [])):
        return None, f"A shift called '{name}' already exists."
    dur = shift_duration(start, end)
    if dur is None:
        return None, "Start/end must be HH:MM (24 h)."
    if dur < MIN_SHIFT_MINUTES or dur > MAX_SHIFT_MINUTES:
        return None, ("Shift length must be 30 minutes to 16 hours "
                      f"(got {dur // 60}h {dur % 60}m).")
    try:
        need = int(min_staff)
    except (TypeError, ValueError):
        return None, "Minimum staff must be a whole number."
    if need < 0 or need > 30:
        return None, "Minimum staff must be 0-30."
    tpl = {"id": _next_id(store, "next_template", "T"),
           "name": name, "start": format_minutes(parse_minutes(start)),
           "end": format_minutes(parse_minutes(end)),
           "min_staff": need,
           "color": color or TEMPLATE_COLORS[
               len(store.get("templates", [])) % len(TEMPLATE_COLORS)]}
    store.setdefault("templates", []).append(tpl)
    return tpl, ""


def remove_template(store, template_id):
    """Refuse to remove a template that still has shifts assigned."""
    for a in store.get("assignments", []):
        if a.get("template_id") == template_id:
            return False, "Shift still has assignments."
    before = len(store.get("templates", []))
    store["templates"] = [t for t in store.get("templates", [])
                          if t.get("id") != template_id]
    return (len(store["templates"]) < before), ""


# -------------------------------------------------------------- assign
def assigned_weeks(store):
    """Set of week-Monday ISO dates that already have assignments."""
    weeks = set()
    for a in store.get("assignments", []):
        try:
            d = date.fromisoformat(a.get("date", ""))
        except ValueError:
            continue
        weeks.add(week_monday(d).isoformat())
    return weeks


def free_week_allowed(store, day_iso, pro=False):
    """Free plan schedules in a single week only."""
    if pro:
        return True, ""
    try:
        d = date.fromisoformat(day_iso)
    except ValueError:
        return False, "Not a valid date."
    weeks = assigned_weeks(store)
    monday = week_monday(d).isoformat()
    if weeks and monday not in weeks:
        return False, ("Free plan covers one week only — upgrade to Pro "
                       "($9.99 one-time) to schedule more weeks.")
    return True, ""


def can_assign(store, staff_id, day_iso, template_id, location_id,
               pro=False):
    """All assignment checks. Returns (ok, error)."""
    if get_staff(store, staff_id) is None:
        return False, "Unknown staff member."
    tpl = get_template(store, template_id)
    if tpl is None:
        return False, "Unknown shift."
    if get_location(store, location_id) is None:
        return False, "Unknown location."
    try:
        date.fromisoformat(day_iso)
    except ValueError:
        return False, "Not a valid date."
    ok, err = free_week_allowed(store, day_iso, pro=pro)
    if not ok:
        return False, err
    for a in store.get("assignments", []):
        if (a.get("staff_id") == staff_id and a.get("date") == day_iso
                and a.get("template_id") == template_id
                and a.get("location_id") == location_id):
            return False, "That person is already on this shift."
    return True, ""


def assign(store, staff_id, day_iso, template_id, location_id,
           pro=False):
    """Assign one person to one shift on one day. Returns (ok, error)."""
    ok, err = can_assign(store, staff_id, day_iso, template_id,
                         location_id, pro=pro)
    if not ok:
        return False, err
    store.setdefault("assignments", []).append(
        {"staff_id": staff_id, "date": day_iso,
         "template_id": template_id, "location_id": location_id})
    return True, ""


def unassign(store, staff_id, day_iso, template_id, location_id):
    """Remove one assignment. Returns True if one was removed."""
    before = len(store.get("assignments", []))
    store["assignments"] = [
        a for a in store.get("assignments", [])
        if not (a.get("staff_id") == staff_id
                and a.get("date") == day_iso
                and a.get("template_id") == template_id
                and a.get("location_id") == location_id)]
    return len(store["assignments"]) < before


def assignments_on(store, day_iso, template_id=None, location_id=None):
    out = []
    for a in store.get("assignments", []):
        if a.get("date") != day_iso:
            continue
        if template_id and a.get("template_id") != template_id:
            continue
        if location_id and a.get("location_id") != location_id:
            continue
        out.append(a)
    return out


def week_assignments(store, monday_iso):
    """All assignments dated in the week starting on `monday_iso`."""
    try:
        monday = date.fromisoformat(monday_iso)
    except ValueError:
        return []
    days = {d.isoformat() for d in week_dates(monday)}
    return [a for a in store.get("assignments", [])
            if a.get("date") in days]


# ---------------------------------------------------------------- hours
def staff_week_minutes(store, staff_id, monday_iso):
    """Total scheduled minutes for one person in one week."""
    total = 0
    for a in week_assignments(store, monday_iso):
        if a.get("staff_id") != staff_id:
            continue
        tpl = get_template(store, a.get("template_id"))
        if tpl is None:
            continue
        dur = shift_duration(tpl["start"], tpl["end"])
        if dur is not None:
            total += dur
    return total


def staff_week_hours(store, staff_id, monday_iso):
    minutes = staff_week_minutes(store, staff_id, monday_iso)
    return minutes / 60.0


def week_summary(store, monday_iso):
    """Per-person hours + totals for the week."""
    rows = []
    for person in store.get("staff", []):
        minutes = staff_week_minutes(store, person["id"], monday_iso)
        rows.append({"staff_id": person["id"], "name": person["name"],
                     "role": person.get("role", ""),
                     "hours": minutes / 60.0,
                     "cap": person.get("max_hours",
                                       DEFAULT_MAX_HOURS),
                     "over": minutes > person.get(
                         "max_hours", DEFAULT_MAX_HOURS) * 60})
    total_shifts = len(week_assignments(store, monday_iso))
    return {"staff": rows, "total_shifts": total_shifts,
            "total_hours": sum(r["hours"] for r in rows)}


# ------------------------------------------------------------- conflicts
def overlap_pairs(store, monday_iso):
    """Pairs of assignments whose times intersect in one week.

    Returns a list of (staff_id, assignment1, template1, assignment2,
    template2). Times are absolute minutes, so an overnight shift
    ending after midnight is compared correctly.
    """
    pairs = []
    by_person = {}
    for a in week_assignments(store, monday_iso):
        by_person.setdefault(a.get("staff_id"), []).append(a)
    for staff_id, items in by_person.items():
        intervals = []
        for a in items:
            tpl = get_template(store, a.get("template_id"))
            if tpl is None:
                continue
            try:
                d = date.fromisoformat(a["date"])
            except ValueError:
                continue
            s, e = _abs_interval(d, tpl["start"], tpl["end"])
            intervals.append((s, e, a, tpl))
        for i in range(len(intervals)):
            for j in range(i + 1, len(intervals)):
                s1, e1, a1, t1 = intervals[i]
                s2, e2, a2, t2 = intervals[j]
                if s1 < e2 and s2 < e1:
                    pairs.append((staff_id, a1, t1, a2, t2))
    return pairs


def overlap_keys(store, monday_iso):
    """Set of (staff_id, date, template_id) involved in an overlap —
    used by the GUI to highlight the exact grid cells."""
    keys = set()
    for staff_id, a1, t1, a2, t2 in overlap_pairs(store, monday_iso):
        keys.add((staff_id, a1["date"], t1["id"]))
        keys.add((staff_id, a2["date"], t2["id"]))
    return keys


def detect_conflicts(store, monday_iso):
    """All problems in one week. Each item: {type, message, ...}.

    OVERLAP — one person, two shifts whose times intersect.
    OVERTIME — one person's week total exceeds their cap.
    UNDERSTAFFED — a shift that needs cover has too few people.
    """
    problems = []
    try:
        monday = date.fromisoformat(monday_iso)
    except ValueError:
        return [{"type": "ERROR", "message": "Not a valid week."}]
    days = week_dates(monday)

    # --- overlap: absolute intervals per person, pairwise in the week
    for staff_id, a1, t1, a2, t2 in overlap_pairs(store, monday_iso):
        person = get_staff(store, staff_id)
        name = person["name"] if person else staff_id
        problems.append({
            "type": "OVERLAP",
            "staff_id": staff_id,
            "message": (f"{name}: {t1['name']} "
                        f"({t1['start']}-{t1['end']}) on "
                        f"{a1['date']} overlaps {t2['name']} "
                        f"({t2['start']}-{t2['end']}) on "
                        f"{a2['date']}.")})

    # --- overtime
    for person in store.get("staff", []):
        minutes = staff_week_minutes(store, person["id"], monday_iso)
        cap = person.get("max_hours", DEFAULT_MAX_HOURS) * 60
        if minutes > cap:
            problems.append({
                "type": "OVERTIME",
                "staff_id": person["id"],
                "message": (f"{person['name']}: {minutes / 60:.1f}h "
                            f"scheduled this week, over the "
                            f"{person.get('max_hours', DEFAULT_MAX_HOURS)}h "
                            "cap.")})

    # --- understaffed: every day x template with min_staff > 0 x location
    for d in days:
        day_iso = d.isoformat()
        for tpl in store.get("templates", []):
            need = tpl.get("min_staff", 0)
            if need <= 0:
                continue
            for loc in store.get("locations", []):
                count = len(assignments_on(store, day_iso, tpl["id"],
                                           loc["id"]))
                if count < need:
                    problems.append({
                        "type": "UNDERSTAFFED",
                        "date": day_iso, "template_id": tpl["id"],
                        "location_id": loc["id"],
                        "message": (f"{DAYS[d.weekday()]} {day_iso}: "
                                    f"{tpl['name']} at {loc['name']} "
                                    f"needs {need}, has {count}.")})
    return problems


def conflict_counts(store, monday_iso):
    counts = {"OVERLAP": 0, "OVERTIME": 0, "UNDERSTAFFED": 0}
    for p in detect_conflicts(store, monday_iso):
        if p["type"] in counts:
            counts[p["type"]] += 1
    return counts


# ------------------------------------------------------------------ I/O
def _json_default(obj):
    raise TypeError(f"not serialisable: {type(obj)!r}")


def save_store(store, path):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(store, fh, ensure_ascii=False, indent=2,
                  default=_json_default)


def load_store(path):
    """Load a store file; missing/corrupt file -> a blank store."""
    if not os.path.exists(path):
        return blank_store()
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (json.JSONDecodeError, OSError, ValueError):
        return blank_store()
    store = blank_store()
    store.update({k: v for k, v in data.items() if k in store})
    return store


# ---------------------------------------------------------------- export
CSV_HEADER = ["Date", "Day", "Shift", "Start", "End", "Hours",
              "Staff", "Role", "Location"]


def export_csv(store, monday_iso, path):
    """One row per assignment, sorted by date then start time."""
    try:
        monday = date.fromisoformat(monday_iso)
    except ValueError:
        raise ValueError("Not a valid week.")
    rows = []
    for a in week_assignments(store, monday_iso):
        tpl = get_template(store, a.get("template_id"))
        person = get_staff(store, a.get("staff_id"))
        loc = get_location(store, a.get("location_id"))
        if tpl is None or person is None:
            continue
        d = date.fromisoformat(a["date"])
        dur = shift_duration(tpl["start"], tpl["end"]) or 0
        rows.append([a["date"], DAYS[d.weekday()], tpl["name"],
                     tpl["start"], tpl["end"], f"{dur / 60:.1f}",
                     person["name"], person.get("role", ""),
                     loc["name"] if loc else ""])
    rows.sort(key=lambda r: (r[0], r[3], r[6]))
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(CSV_HEADER)
        writer.writerows(rows)
    return path


def export_pdf(store, monday_iso, path):
    """Printable weekly rota: staff x days grid + hours + conflicts."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (Paragraph, SimpleDocTemplate,
                                    Spacer, Table, TableStyle)

    try:
        monday = date.fromisoformat(monday_iso)
    except ValueError:
        raise ValueError("Not a valid week.")
    days = week_dates(monday)
    sunday = days[-1]
    biz = (store.get("business", {}) or {}).get("name") or "Shift rota"
    accent = colors.HexColor("#1f4e79")
    light = colors.HexColor("#dbe7f3")
    warn = colors.HexColor("#b91c1c")

    title_style = ParagraphStyle("t", fontName="Helvetica-Bold",
                                 fontSize=18, leading=22,
                                 textColor=accent)
    h_style = ParagraphStyle("h", fontName="Helvetica-Bold",
                             fontSize=11, leading=14)
    body = ParagraphStyle("b", fontName="Helvetica", fontSize=9,
                          leading=12)
    cell = ParagraphStyle("c", fontName="Helvetica", fontSize=8.5,
                          leading=11)
    cell_h = ParagraphStyle("ch", fontName="Helvetica-Bold",
                            fontSize=8.5, leading=11,
                            textColor=colors.white)
    small = ParagraphStyle("s", fontName="Helvetica", fontSize=8,
                           leading=11,
                           textColor=colors.HexColor("#555555"))

    def p(text, style=body):
        return Paragraph(text or "", style)

    doc = SimpleDocTemplate(path, pagesize=landscape(A4),
                            leftMargin=12 * mm, rightMargin=12 * mm,
                            topMargin=12 * mm, bottomMargin=12 * mm,
                            title=f"Rota {monday_iso}",
                            author=biz)
    story = [p(f"<b>{biz}</b> — Weekly rota", title_style),
             p(f"Week of {monday.isoformat()} to "
               f"{sunday.isoformat()} (Mon-Sun)", h_style),
             Spacer(1, 4 * mm)]

    header = [Paragraph("Staff", cell_h)]
    for d in days:
        header.append(Paragraph(
            f"{DAYS[d.weekday()]} {d.day}/{d.month}", cell_h))
    header.append(Paragraph("Hours", cell_h))
    rows = [header]
    for person in store.get("staff", []):
        row = [Paragraph(f"<b>{person['name']}</b><br/>"
                         f"{person.get('role', '')}", cell)]
        for d in days:
            names = []
            for a in assignments_on(store, d.isoformat(),
                                    location_id=None):
                if a.get("staff_id") != person["id"]:
                    continue
                tpl = get_template(store, a.get("template_id"))
                if tpl is not None:
                    names.append(tpl["name"])
            row.append(Paragraph("<br/>".join(names) or "-", cell))
        hours = staff_week_hours(store, person["id"], monday_iso)
        cap = person.get("max_hours", DEFAULT_MAX_HOURS)
        htext = f"{hours:.1f} / {cap}h"
        if hours > cap:
            htext = f"<b><font color=\"#b91c1c\">{htext}</font></b>"
        row.append(Paragraph(htext, cell))
        rows.append(row)
    col_w = [38 * mm] + [30 * mm] * 7 + [20 * mm]
    table = Table(rows, colWidths=col_w, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), accent),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#bbbbbb")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, colors.HexColor("#f6f6f6")]),
    ]))
    story.append(table)
    story.append(Spacer(1, 5 * mm))

    problems = detect_conflicts(store, monday_iso)
    if problems:
        story.append(p("<b>Conflicts to fix before printing</b>",
                       h_style))
        for prob in problems:
            story.append(p(f"- [{prob['type']}] {prob['message']}",
                           ParagraphStyle(
                               "w", parent=body,
                               textColor=warn)))
    else:
        story.append(p("No conflicts: no overlaps, nobody over their "
                       "weekly cap, every shift that needs cover has "
                       "it.", body))
    story.append(Spacer(1, 6 * mm))
    story.append(p("Created offline with Offline Shift Scheduler — "
                   "no data leaves this computer.", small))
    doc.build(story)
    return path


def copy_week(store, from_monday_iso, to_monday_iso, pro=False):
    """Copy one week's assignments to another week (Pro).

    Staff/template/location ids are reused as-is; assignments that
    would duplicate an existing one in the target week are skipped.
    Returns the number of assignments copied.
    """
    if not pro:
        raise ValueError("Copying a week is a Pro feature.")
    try:
        from_monday = date.fromisoformat(from_monday_iso)
        to_monday = date.fromisoformat(to_monday_iso)
    except ValueError:
        raise ValueError("Not a valid week.")
    if from_monday == to_monday:
        return 0
    copied = 0
    for a in week_assignments(store, from_monday_iso):
        d = date.fromisoformat(a["date"])
        new_date = (to_monday + timedelta(days=d.weekday())).isoformat()
        exists = any(x.get("staff_id") == a["staff_id"]
                     and x.get("date") == new_date
                     and x.get("template_id") == a["template_id"]
                     and x.get("location_id") == a["location_id"]
                     for x in store.get("assignments", []))
        if exists:
            continue
        store.setdefault("assignments", []).append(
            {"staff_id": a["staff_id"], "date": new_date,
             "template_id": a["template_id"],
             "location_id": a["location_id"]})
        copied += 1
    return copied
