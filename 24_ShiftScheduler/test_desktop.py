#!/usr/bin/env python3
"""Test suite for Offline Shift Scheduler (v1.0) — run from
24_ShiftScheduler/ with the app venv (reportlab + pypdf needed):

    venv/bin/python test_desktop.py

Exit 0 = all pass. No network, no GUI. Regenerates samples first.
"""

import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import shift_sched  # noqa: E402

ROOT = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(ROOT, "samples")
WEEK = "2026-12-07"  # a Monday
WEEK2 = "2026-12-14"  # the next Monday

PASSED = 0
FAILED = 0


def check(name, condition, detail=""):
    global PASSED, FAILED
    if condition:
        PASSED += 1
        print(f"  PASS {name}")
    else:
        FAILED += 1
        print(f"  FAIL {name} {detail}")


def fresh():
    """A store with 1 location, 4 standard templates, no staff."""
    store = shift_sched.blank_store()
    loc, err = shift_sched.add_location(store, "Main Street")
    assert loc and not err, err
    templates = {}
    for name, start, end, need in [
            ("Morning", "08:00", "12:00", 2),
            ("Afternoon", "12:00", "16:00", 1),
            ("Evening", "16:00", "20:00", 1),
            ("Night", "20:00", "00:00", 0)]:
        tpl, err = shift_sched.add_template(store, name, start, end,
                                            min_staff=need)
        assert tpl and not err, err
        templates[name] = tpl
    return store, loc, templates


def staffed(n=1, cap=40):
    """Fresh store with `n` staff members (Ana, Ben, ...)."""
    store, loc, templates = fresh()
    people = []
    for name in ("Ana", "Ben", "Carla", "Dan", "Ella", "Finn")[:n]:
        person, err = shift_sched.add_staff(store, name, "Barista",
                                            cap)
        assert person and not err, err
        people.append(person)
    return store, loc, templates, people


def assign_ok(store, person, day, tpl, loc):
    ok, err = shift_sched.assign(store, person["id"], day,
                                 tpl["id"], loc["id"])
    assert ok, err
    return ok


def main():
    subprocess.run([sys.executable, "tests/make_samples.py"],
                   cwd=ROOT, check=True)

    # ---------------------------------------------------------- keys
    check("test key SHIFT-00000000 is valid",
          shift_sched.validate_key("SHIFT-00000000"))
    check("computed key SHIFT-0000000F is valid (digit sum 15? no)",
          not shift_sched.validate_key("SHIFT-0000000F"))
    # 0+0+0+0+0+0+0+F(15) = 15 -> 15 % 16 != 0, so invalid. A valid
    # one: digits summing to 16, e.g. 8+8.
    check("key SHIFT-00000088 is valid (8+8=16)",
          shift_sched.validate_key("SHIFT-00000088"))
    check("lowercase key is accepted",
          shift_sched.validate_key("shift-00000000"))
    check("wrong prefix rejected",
          not shift_sched.validate_key("INVOICE-00000000"))
    check("short key rejected",
          not shift_sched.validate_key("SHIFT-0000000"))
    check("non-hex rejected",
          not shift_sched.validate_key("SHIFT-0000000G"))
    check("empty key rejected", not shift_sched.validate_key(""))
    check("None key rejected", not shift_sched.validate_key(None))

    # ---------------------------------------------------------- time
    check("parse 08:00 = 480", shift_sched.parse_minutes("08:00") == 480)
    check("parse 00:00 = 0", shift_sched.parse_minutes("00:00") == 0)
    check("parse 23:59 = 1439",
          shift_sched.parse_minutes("23:59") == 1439)
    check("parse 8:00 (no leading zero) = 480",
          shift_sched.parse_minutes("8:00") == 480)
    check("parse 25:00 invalid",
          shift_sched.parse_minutes("25:00") is None)
    check("parse 12:60 invalid",
          shift_sched.parse_minutes("12:60") is None)
    check("parse 'abc' invalid",
          shift_sched.parse_minutes("abc") is None)
    check("parse '' invalid", shift_sched.parse_minutes("") is None)
    check("duration 08:00-12:00 = 240",
          shift_sched.shift_duration("08:00", "12:00") == 240)
    check("overnight 20:00-00:00 = 240",
          shift_sched.shift_duration("20:00", "00:00") == 240)
    check("overnight 22:00-06:00 = 480",
          shift_sched.shift_duration("22:00", "06:00") == 480)
    check("bad duration is None",
          shift_sched.shift_duration("08:00", "xx") is None)
    check("format 480 = 08:00",
          shift_sched.format_minutes(480) == "08:00")
    check("format 1500 wraps to 01:00",
          shift_sched.format_minutes(1500) == "01:00")

    # ---------------------------------------------------------- weeks
    from datetime import date
    check("week_monday of Wed 2026-12-09 is Mon 2026-12-07",
          shift_sched.week_monday(date(2026, 12, 9)) ==
          date(2026, 12, 7))
    check("week_monday of Sun 2026-12-13 is Mon 2026-12-07",
          shift_sched.week_monday(date(2026, 12, 13)) ==
          date(2026, 12, 7))
    check("week_monday of a Monday is itself",
          shift_sched.week_monday(date(2026, 12, 7)) ==
          date(2026, 12, 7))
    check("week_dates gives 7 days Mon-Sun",
          len(shift_sched.week_dates(date(2026, 12, 7))) == 7 and
          shift_sched.week_dates(date(2026, 12, 7))[0] ==
          date(2026, 12, 7) and
          shift_sched.week_dates(date(2026, 12, 7))[-1] ==
          date(2026, 12, 13))

    # ---------------------------------------------------------- staff
    store = shift_sched.blank_store()
    person, err = shift_sched.add_staff(store, "", "Barista")
    check("empty staff name refused", person is None and err)
    person, err = shift_sched.add_staff(store, "Ana", "Barista")
    check("staff added with default 40h cap",
          person is not None and person["max_hours"] == 40 and
          person["id"] == "S01")
    person, err = shift_sched.add_staff(store, "Ben", "Cook", 0)
    check("cap 0 refused", person is None and "1-80" in err)
    person, err = shift_sched.add_staff(store, "Ben", "Cook", 81)
    check("cap 81 refused", person is None and "1-80" in err)
    person, err = shift_sched.add_staff(store, "Ben", "Cook", "abc")
    check("non-numeric cap refused", person is None and err)
    store, loc, templates = fresh()
    for name in ("Ana", "Ben", "Carla", "Dan", "Ella"):
        person, err = shift_sched.add_staff(store, name, "Barista")
        assert person and not err, err
    check("5 staff fit the Free plan",
          shift_sched.staff_count(store) == 5)
    person, err = shift_sched.add_staff(store, "Finn", "Barista")
    check("6th staff blocked on Free",
          person is None and "Free plan" in err)
    person, err = shift_sched.add_staff(store, "Finn", "Barista",
                                        pro=True)
    check("6th staff allowed on Pro",
          person is not None and person["id"] == "S06")
    ok, err = shift_sched.remove_staff(store, "S99")
    check("removing unknown staff returns False",
          ok is False)
    ok, err = shift_sched.remove_staff(store, "S06")
    check("removing unassigned staff works", ok is True)

    # ------------------------------------------------------ locations
    store = shift_sched.blank_store()
    loc, err = shift_sched.add_location(store, "")
    check("empty location name refused", loc is None and err)
    loc, err = shift_sched.add_location(store, "Main Street")
    check("first location added",
          loc is not None and loc["id"] == "L01")
    loc2, err = shift_sched.add_location(store, "Second Street")
    check("2nd location blocked on Free",
          loc2 is None and "Free plan" in err)
    loc2, err = shift_sched.add_location(store, "Second Street",
                                         pro=True)
    check("2nd location allowed on Pro", loc2 is not None)
    ok, err = shift_sched.remove_location(store, "L99")
    check("removing unknown location returns False", ok is False)

    # ------------------------------------------------------ templates
    store, loc, templates = fresh()
    tpl, err = shift_sched.add_template(store, "Morning", "09:00",
                                        "13:00")
    check("duplicate template name refused",
          tpl is None and "already exists" in err)
    tpl, err = shift_sched.add_template(store, "Bad", "xx", "12:00")
    check("bad start time refused", tpl is None and err)
    tpl, err = shift_sched.add_template(store, "Short", "08:00",
                                        "08:20")
    check("20-minute shift refused (min 30)",
          tpl is None and "30 minutes" in err)
    tpl, err = shift_sched.add_template(store, "Long", "00:00",
                                        "17:00")
    check("17-hour shift refused (max 16)",
          tpl is None and "16 hours" in err)
    tpl, err = shift_sched.add_template(store, "Early", "00:00",
                                        "04:00")
    check("overnight-style early shift allowed", tpl is not None)
    tpl, err = shift_sched.add_template(store, "Needy", "08:00",
                                        "12:00", min_staff=-1)
    check("min_staff -1 refused", tpl is None and err)
    tpl, err = shift_sched.add_template(store, "Needy", "08:00",
                                        "12:00", min_staff=31)
    check("min_staff 31 refused", tpl is None and err)
    tpl, err = shift_sched.add_template(store, "Zero", "08:00",
                                        "12:00", min_staff=0)
    check("min_staff 0 allowed", tpl is not None)
    ok, err = shift_sched.remove_template(store, "T99")
    check("removing unknown template returns False", ok is False)

    # --------------------------------------------------------- assign
    store, loc, templates, people = staffed(2)
    ana, ben = people
    ok, err = shift_sched.assign(store, "S99", "2026-12-07",
                                 templates["Morning"]["id"], loc["id"])
    check("assign unknown staff refused",
          ok is False and "Unknown staff" in err)
    ok, err = shift_sched.assign(store, ana["id"], "2026-12-07",
                                 "T99", loc["id"])
    check("assign unknown shift refused",
          ok is False and "Unknown shift" in err)
    ok, err = shift_sched.assign(store, ana["id"], "2026-12-07",
                                 templates["Morning"]["id"], "L99")
    check("assign unknown location refused",
          ok is False and "Unknown location" in err)
    ok, err = shift_sched.assign(store, ana["id"], "2026-13-40",
                                 templates["Morning"]["id"], loc["id"])
    check("assign bad date refused",
          ok is False and "valid date" in err)
    ok, err = shift_sched.assign(store, ana["id"], "2026-12-07",
                                 templates["Morning"]["id"], loc["id"])
    check("first assignment succeeds", ok is True and err == "")
    ok, err = shift_sched.assign(store, ana["id"], "2026-12-07",
                                 templates["Morning"]["id"], loc["id"])
    check("exact duplicate assignment refused",
          ok is False and "already on this shift" in err)
    ok, err = shift_sched.assign(store, ana["id"], "2026-12-14",
                                 templates["Morning"]["id"], loc["id"])
    check("second week blocked on Free",
          ok is False and "one week only" in err)
    ok, err = shift_sched.assign(store, ana["id"], "2026-12-14",
                                 templates["Morning"]["id"], loc["id"],
                                 pro=True)
    check("second week allowed on Pro", ok is True)
    check("unassign removes it",
          shift_sched.unassign(store, ana["id"], "2026-12-14",
                               templates["Morning"]["id"], loc["id"]))
    check("unassign again returns False",
          not shift_sched.unassign(store, ana["id"], "2026-12-14",
                                   templates["Morning"]["id"],
                                   loc["id"]))
    check("assignments_on finds the Monday shift",
          len(shift_sched.assignments_on(
              store, "2026-12-07",
              templates["Morning"]["id"])) == 1)
    check("week_assignments counts 1 in week 1",
          len(shift_sched.week_assignments(store, WEEK)) == 1)
    check("assigned_weeks reports only week 1",
          shift_sched.assigned_weeks(store) == {WEEK})

    # -------------------------------------------------------- overlap
    store, loc, templates, people = staffed(2)
    ana, ben = people
    split, err = shift_sched.add_template(store, "Split", "10:00",
                                          "14:00")
    assert split and not err, err
    assign_ok(store, ana, "2026-12-07", templates["Morning"], loc)
    assign_ok(store, ana, "2026-12-07", split, loc)
    problems = shift_sched.detect_conflicts(store, WEEK)
    check("Morning + Split overlap flagged",
          any(p["type"] == "OVERLAP" and "Ana" in p["message"]
              for p in problems),
          str(problems))
    store, loc, templates, people = staffed(2)
    ana, ben = people
    assign_ok(store, ana, "2026-12-07", templates["Morning"], loc)
    assign_ok(store, ana, "2026-12-07", templates["Afternoon"], loc)
    problems = shift_sched.detect_conflicts(store, WEEK)
    check("adjacent Morning + Afternoon is NOT an overlap",
          not any(p["type"] == "OVERLAP" for p in problems))
    assign_ok(store, ana, "2026-12-08", templates["Morning"], loc)
    problems = shift_sched.detect_conflicts(store, WEEK)
    check("same shift on different days is NOT an overlap",
          not any(p["type"] == "OVERLAP" for p in problems))
    # Overnight: Night Mon 20:00-00:00 vs Early Tue 00:00-04:00 —
    # they only touch at midnight, so no overlap; but Early Tue
    # 00:00-04:00 vs a Late Mon 22:00-02:00 shift DOES overlap.
    store, loc, templates, people = staffed(1)
    ana = people[0]
    early, _ = shift_sched.add_template(store, "Early", "00:00",
                                        "04:00")
    late, _ = shift_sched.add_template(store, "Late", "22:00",
                                       "02:00")
    assign_ok(store, ana, "2026-12-07", templates["Night"], loc)
    assign_ok(store, ana, "2026-12-08", early, loc)
    problems = shift_sched.detect_conflicts(store, WEEK)
    check("Night Mon + Early Tue only touch at midnight: no overlap",
          not any(p["type"] == "OVERLAP" for p in problems))
    assign_ok(store, ana, "2026-12-07", late, loc)
    problems = shift_sched.detect_conflicts(store, WEEK)
    check("Late Mon 22:00-02:00 overlaps Early Tue 00:00-04:00",
          any(p["type"] == "OVERLAP" for p in problems))
    keys = shift_sched.overlap_keys(store, WEEK)
    # Night Mon 20:00-00:00 overlaps Late Mon 22:00-02:00, and Late
    # Mon overlaps Early Tue 00:00-04:00 — three cells flagged.
    check("overlap_keys flags the 3 exact cells",
          keys == {(ana["id"], "2026-12-07",
                    templates["Night"]["id"]),
                   (ana["id"], "2026-12-07", late["id"]),
                   (ana["id"], "2026-12-08", early["id"])},
          str(keys))

    # -------------------------------------------------------- overtime
    store, loc, templates, people = staffed(1, cap=40)
    ana = people[0]
    days = ["2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10",
            "2026-12-11", "2026-12-12", "2026-12-13"]
    # 10 x 4h = 40h exactly: Morning + Afternoon Mon-Fri.
    for day in days[:5]:
        assign_ok(store, ana, day, templates["Morning"], loc)
        assign_ok(store, ana, day, templates["Afternoon"], loc)
    check("40h exactly is NOT overtime",
          shift_sched.staff_week_minutes(store, ana["id"], WEEK)
          == 2400 and
          not any(p["type"] == "OVERTIME"
                  for p in shift_sched.detect_conflicts(store, WEEK)))
    assign_ok(store, ana, days[5], templates["Morning"], loc)
    problems = shift_sched.detect_conflicts(store, WEEK)
    check("44h IS overtime (40h cap)",
          any(p["type"] == "OVERTIME" and "44.0h" in p["message"]
              for p in problems))
    check("staff_week_hours is 44.0",
          shift_sched.staff_week_hours(store, ana["id"], WEEK)
          == 44.0)
    # A 30h-cap person is over at 32h.
    store, loc, templates, people = staffed(1, cap=30)
    ana = people[0]
    for day in days[:4]:
        assign_ok(store, ana, day, templates["Morning"], loc)
        assign_ok(store, ana, day, templates["Afternoon"], loc)
    problems = shift_sched.detect_conflicts(store, WEEK)
    check("32h over a 30h cap is overtime",
          any(p["type"] == "OVERTIME" for p in problems))

    # ---------------------------------------------------- understaffed
    store, loc, templates, people = staffed(2)
    ana, ben = people
    assign_ok(store, ana, "2026-12-07", templates["Morning"], loc)
    problems = shift_sched.detect_conflicts(store, WEEK)
    check("Morning needs 2, has 1: understaffed flagged",
          any(p["type"] == "UNDERSTAFFED" and
              "Morning" in p["message"] for p in problems))
    assign_ok(store, ben, "2026-12-07", templates["Morning"], loc)
    problems = shift_sched.detect_conflicts(store, WEEK)
    check("Monday Morning with 2 is covered (other days still short)",
          not any(p["type"] == "UNDERSTAFFED" and
                  p.get("date") == "2026-12-07" and
                  "Morning" in p["message"] for p in problems))
    check("Night (min_staff 0) is never understaffed",
          not any(p["type"] == "UNDERSTAFFED" and
                  "Night" in p["message"] for p in problems))
    # Second location counts separately.
    store, loc, templates, people = staffed(2)
    ana, ben = people
    loc2, _ = shift_sched.add_location(store, "Second Street",
                                       pro=True)
    assign_ok(store, ana, "2026-12-07", templates["Morning"], loc)
    assign_ok(store, ben, "2026-12-07", templates["Morning"], loc)
    problems = shift_sched.detect_conflicts(store, WEEK)
    check("second location with 0 Morning staff is understaffed",
          any(p["type"] == "UNDERSTAFFED" and
              "Second Street" in p["message"] for p in problems))

    # --------------------------------------------------- week summary
    store, loc, templates, people = staffed(2)
    ana, ben = people
    assign_ok(store, ana, "2026-12-07", templates["Morning"], loc)
    assign_ok(store, ben, "2026-12-07", templates["Afternoon"], loc)
    summary = shift_sched.week_summary(store, WEEK)
    check("week summary: 2 shifts, 8h total",
          summary["total_shifts"] == 2 and
          summary["total_hours"] == 8.0)
    check("week summary rows carry hours + cap",
          summary["staff"][0]["hours"] == 4.0 and
          summary["staff"][0]["cap"] == 40 and
          summary["staff"][0]["over"] is False)
    counts = shift_sched.conflict_counts(store, WEEK)
    # Morning 7 days short + Afternoon 6 days short + Evening 7 days
    # short = 20 understaffed warnings; no overlap, no overtime.
    check("conflict counts: 0 overlap, 0 overtime, 20 understaffed",
          counts == {"OVERLAP": 0, "OVERTIME": 0, "UNDERSTAFFED": 20},
          str(counts))

    # ---------------------------------------------------------- samples
    good = shift_sched.load_store(os.path.join(SAMPLES,
                                               "sample_good.json"))
    check("sample_good loads: 5 staff, 1 location, 28 assignments",
          len(good["staff"]) == 5 and len(good["locations"]) == 1 and
          len(good["assignments"]) == 28)
    check("sample_good has zero conflicts",
          shift_sched.detect_conflicts(good, WEEK) == [])
    bad = shift_sched.load_store(os.path.join(SAMPLES,
                                              "sample_limit.json"))
    bad_kinds = {p["type"] for p in
                 shift_sched.detect_conflicts(bad, WEEK)}
    check("sample_limit has all three conflict types",
          bad_kinds == {"OVERLAP", "OVERTIME", "UNDERSTAFFED"},
          str(bad_kinds))

    # ------------------------------------------------------ CSV export
    with tempfile.TemporaryDirectory() as tmp:
        csv_path = os.path.join(tmp, "rota.csv")
        shift_sched.export_csv(good, WEEK, csv_path)
        with open(csv_path, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
        check("CSV header is the documented 9 columns",
              lines[0] == ",".join(shift_sched.CSV_HEADER), lines[0])
        check("CSV has 28 data rows + header",
              len(lines) == 29, str(len(lines)))
        check("CSV rows are sorted by date then start",
              [l.split(",")[0] for l in lines[1:]] ==
              sorted(l.split(",")[0] for l in lines[1:]))
        check("CSV contains Ana + Morning",
              any("Ana" in l and "Morning" in l for l in lines))
        try:
            shift_sched.export_csv(good, "not-a-week", csv_path)
            check("CSV export with bad week raises", False)
        except ValueError:
            check("CSV export with bad week raises", True)

    # ------------------------------------------------------ PDF export
    with tempfile.TemporaryDirectory() as tmp:
        from pypdf import PdfReader
        pdf_path = os.path.join(tmp, "rota.pdf")
        shift_sched.export_pdf(good, WEEK, pdf_path)
        check("PDF rota file exists and is non-trivial",
              os.path.exists(pdf_path) and
              os.path.getsize(pdf_path) > 2000,
              str(os.path.getsize(pdf_path)) if os.path.exists(pdf_path)
              else "missing")
        text = "\n".join(p.extract_text() or ""
                         for p in PdfReader(pdf_path).pages)
        check("PDF text has business name + week dates",
              "Bean & Leaf Cafe" in text and "2026-12-07" in text)
        check("PDF text has staff names + shift names",
              "Ana" in text and "Morning" in text)
        check("clean PDF says no conflicts",
              "No conflicts" in text)
        bad_pdf = os.path.join(tmp, "bad.pdf")
        shift_sched.export_pdf(bad, WEEK, bad_pdf)
        bad_text = "\n".join(p.extract_text() or ""
                             for p in PdfReader(bad_pdf).pages)
        check("conflict PDF lists OVERLAP + OVERTIME + UNDERSTAFFED",
              "OVERLAP" in bad_text and "OVERTIME" in bad_text and
              "UNDERSTAFFED" in bad_text)
        try:
            shift_sched.export_pdf(good, "not-a-week", bad_pdf)
            check("PDF export with bad week raises", False)
        except ValueError:
            check("PDF export with bad week raises", True)

    # ------------------------------------------------------ JSON round
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "store.json")
        shift_sched.save_store(good, path)
        reloaded = shift_sched.load_store(path)
        check("JSON round-trip keeps staff + assignments",
              len(reloaded["staff"]) == 5 and
              len(reloaded["assignments"]) == 28 and
              reloaded["business"]["name"] == "Bean & Leaf Cafe")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("{not json")
        check("corrupt JSON loads as a blank store",
              shift_sched.load_store(path)["staff"] == [])
        check("missing file loads as a blank store",
              shift_sched.load_store(os.path.join(tmp, "nope.json"))
              ["staff"] == [])

    # -------------------------------------------------------- copy week
    store, loc, templates, people = staffed(2)
    ana, ben = people
    assign_ok(store, ana, "2026-12-07", templates["Morning"], loc)
    try:
        shift_sched.copy_week(store, WEEK, WEEK2, pro=False)
        check("copy_week on Free raises", False)
    except ValueError:
        check("copy_week on Free raises", True)
    copied = shift_sched.copy_week(store, WEEK, WEEK2, pro=True)
    check("copy_week copies 1 assignment",
          copied == 1 and
          len(shift_sched.week_assignments(store, WEEK2)) == 1)
    copied = shift_sched.copy_week(store, WEEK, WEEK2, pro=True)
    check("copy_week twice skips duplicates (0 copied)",
          copied == 0 and
          len(shift_sched.week_assignments(store, WEEK2)) == 1)
    check("copy_week to the same week copies 0",
          shift_sched.copy_week(store, WEEK, WEEK, pro=True) == 0)
    try:
        shift_sched.copy_week(store, "bad", WEEK2, pro=True)
        check("copy_week with bad week raises", False)
    except ValueError:
        check("copy_week with bad week raises", True)

    # ------------------------------------------------------- misc edge
    check("detect_conflicts with bad week reports an error",
          shift_sched.detect_conflicts(good, "bad")[0]["type"]
          == "ERROR")
    check("remove staff with assignments is refused",
          shift_sched.remove_staff(good, "S01")[0] is False)
    check("remove template with assignments is refused",
          shift_sched.remove_template(good, "T01")[0] is False)
    check("remove location with assignments is refused",
          shift_sched.remove_location(good, "L01")[0] is False)
    store = shift_sched.blank_store()
    check("blank store has no staff/templates/locations",
          store["staff"] == [] and store["templates"] == [] and
          store["locations"] == [] and store["assignments"] == [])

    print(f"\n{PASSED} passed, {FAILED} failed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
