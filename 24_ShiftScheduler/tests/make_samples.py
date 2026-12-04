#!/usr/bin/env python3
"""Generate sample stores for Offline Shift Scheduler.

sample_good.json — "Bean & Leaf Cafe", 1 location, 5 staff, one full
    week (Mon 2026-12-07) with zero conflicts: every shift that needs
    cover has it, nobody is over their weekly cap.
sample_limit.json — same cafe, same week, but with all three conflict
    types on show: an overlap, an overtime, and an understaffed shift.
Run from 24_ShiftScheduler/:  python3 tests/make_samples.py
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

import shift_sched  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "samples")
WEEK = "2026-12-07"  # a Monday


def base_store():
    store = shift_sched.blank_store()
    store["business"] = {"name": "Bean & Leaf Cafe"}
    loc, err = shift_sched.add_location(store, "Main Street")
    assert loc and not err, err
    staff = []
    for name, role, cap in [
            ("Ana", "Barista", 40), ("Ben", "Barista", 40),
            ("Carla", "Cashier", 30), ("Dan", "Cook", 40),
            ("Ella", "Manager", 40)]:
        person, err = shift_sched.add_staff(store, name, role, cap)
        assert person and not err, err
        staff.append(person)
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
    return store, loc, staff, templates


def put(store, staff_id, day, tpl, loc):
    ok, err = shift_sched.assign(store, staff_id, day, tpl["id"],
                                 loc["id"])
    assert ok, err


def good_store():
    store, loc, staff, t = base_store()
    ana, ben, carla, dan, ella = [p["id"] for p in staff]
    days = [f"2026-12-0{d}" for d in range(7, 10)] + [
        f"2026-12-{d}" for d in (10, 11, 12, 13)]
    # Morning needs 2 every day; Afternoon/Evening need 1.
    morning_pairs = [(ana, ben), (ben, carla), (ana, dan), (ben, ella),
                     (ana, carla), (dan, ella), (ben, dan)]
    afternoon = [carla, dan, ella, ana, ben, carla, dan]
    evening = [dan, ella, ben, carla, ana, ella, ana]
    for i, day in enumerate(days):
        for pid in morning_pairs[i]:
            put(store, pid, day, t["Morning"], loc)
        put(store, afternoon[i], day, t["Afternoon"], loc)
        put(store, evening[i], day, t["Evening"], loc)
    assert not shift_sched.detect_conflicts(store, WEEK), \
        shift_sched.detect_conflicts(store, WEEK)
    return store


def limit_store():
    store, loc, staff, t = base_store()
    ana, ben, carla, dan, ella = [p["id"] for p in staff]
    split, err = shift_sched.add_template(store, "Split", "10:00",
                                          "14:00", min_staff=0)
    assert split and not err, err
    days = [f"2026-12-0{d}" for d in range(7, 10)] + [
        f"2026-12-{d}" for d in (10, 11, 12, 13)]
    # OVERLAP: Ana works Morning + Split on Monday (10:00-12:00 clash).
    put(store, ana, days[0], t["Morning"], loc)
    put(store, ana, days[0], split, loc)
    # OVERTIME: Dan works all three day shifts almost every day
    # (80h > 40h) — except Tuesday Evening, left empty on purpose.
    for i, day in enumerate(days):
        put(store, dan, day, t["Morning"], loc)
        put(store, dan, day, t["Afternoon"], loc)
        if i != 1:
            put(store, dan, day, t["Evening"], loc)
    # UNDERSTAFFED: Tuesday Evening has nobody (needs 1); cover the
    # rest so only one understaffed warning shows for the screenshot.
    for i, day in enumerate(days):
        if i != 1:
            put(store, ella, day, t["Evening"], loc)
        put(store, ben if i % 2 == 0 else carla, day, t["Morning"],
            loc)
        put(store, carla if i % 2 == 0 else ben, day, t["Afternoon"],
            loc)
    problems = shift_sched.detect_conflicts(store, WEEK)
    kinds = {p["type"] for p in problems}
    assert kinds == {"OVERLAP", "OVERTIME", "UNDERSTAFFED"}, kinds
    return store


def main():
    os.makedirs(SAMPLES, exist_ok=True)
    for name, builder in (("sample_good.json", good_store),
                          ("sample_limit.json", limit_store)):
        store = builder()
        path = os.path.join(SAMPLES, name)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(store, fh, ensure_ascii=False, indent=2)
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
