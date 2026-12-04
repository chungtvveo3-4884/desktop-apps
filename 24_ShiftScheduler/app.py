#!/usr/bin/env python3
"""Offline Shift Scheduler for Small Shops — desktop GUI (v1.0).

tkinter app, Free/Pro gating, offline, local JSON storage.
Free: 1 location, up to 5 staff, scheduling in a single week,
CSV export only.
Pro ($9.99 one-time, offline licence key): up to 30 staff, multiple
locations, PDF export + print, copy-previous-week.
Licence key format: SHIFT- + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): SHIFT-00000000.

Honest limits (also shown in the app footer):
- Manual assignment + conflict warnings only: no automatic
  scheduler, no optimiser in v1.0.
- No cloud sync, no mobile app, no time-clock.
- No payroll or tax computation — hours only, no pay math.
- Data stays on this computer (local JSON file).

Demo mode for Store screenshots:
    python3 app.py --screenshot <output-path> good|bad|pro
"""

import copy
import os
import sys
import tkinter as tk
from datetime import date, timedelta
from tkinter import filedialog, messagebox, simpledialog, ttk

import shift_sched

APP_TITLE = "Offline Shift Scheduler"
APP_VERSION = "1.0.0"
DATA_FILE = "data.json"
DEFAULT_TEMPLATES = [("Morning", "08:00", "12:00", 2),
                     ("Afternoon", "12:00", "16:00", 1),
                     ("Evening", "16:00", "20:00", 1),
                     ("Night", "20:00", "00:00", 0)]
AMBER_BG = "#fde68a"
WHITE_BG = "#ffffff"


def resource_path(name):
    """Find a bundled file: next to the script, the exe, or cwd."""
    here = os.path.dirname(os.path.abspath(__file__))
    for base in (here, os.getcwd(), getattr(sys, "_MEIPASS", here)):
        path = os.path.join(base, name)
        if os.path.exists(path):
            return path
    return os.path.join(here, name)


def seed_defaults(store):
    """A first-run store: one location + the 4 standard shifts."""
    if not store.get("locations"):
        shift_sched.add_location(store, "Main Street", pro=True)
    if not store.get("templates"):
        for name, start, end, need in DEFAULT_TEMPLATES:
            shift_sched.add_template(store, name, start, end,
                                     min_staff=need)


class StaffDialog(simpledialog.Dialog):
    """Add one staff member: name, role, weekly hour cap."""

    def __init__(self, parent):
        self.person = None
        super().__init__(parent, title="Add staff")

    def body(self, master):
        ttk.Label(master, text="Name:").grid(row=0, column=0,
                                             sticky="e")
        self.name_entry = ttk.Entry(master, width=32)
        self.name_entry.grid(row=0, column=1, padx=4, pady=2)
        ttk.Label(master, text="Role:").grid(row=1, column=0,
                                             sticky="e")
        self.role_entry = ttk.Entry(master, width=32)
        self.role_entry.grid(row=1, column=1, padx=4, pady=2)
        self.role_entry.insert(0, "Barista")
        ttk.Label(master, text="Weekly hour cap:").grid(
            row=2, column=0, sticky="e")
        self.cap_entry = ttk.Entry(master, width=8)
        self.cap_entry.grid(row=2, column=1, sticky="w", padx=4,
                            pady=2)
        self.cap_entry.insert(0, "40")
        return self.name_entry

    def apply(self):
        self.person = {"name": self.name_entry.get(),
                       "role": self.role_entry.get(),
                       "cap": self.cap_entry.get()}


class ShiftsDialog(tk.Toplevel):
    """Manage shift templates: list, add, remove."""

    def __init__(self, parent, store, pro):
        super().__init__(parent)
        self.title("Shift templates")
        self.store = store
        self.pro = pro
        self.result_changed = False
        self.transient(parent)
        self.grab_set()
        self.listbox = tk.Listbox(self, width=58, height=8)
        self.listbox.pack(padx=10, pady=6, fill="x")
        form = ttk.Frame(self)
        form.pack(padx=10, pady=4, fill="x")
        ttk.Label(form, text="Name:").grid(row=0, column=0, sticky="e")
        self.name_entry = ttk.Entry(form, width=14)
        self.name_entry.grid(row=0, column=1, padx=3)
        ttk.Label(form, text="Start:").grid(row=0, column=2, sticky="e")
        self.start_entry = ttk.Entry(form, width=7)
        self.start_entry.grid(row=0, column=3, padx=3)
        self.start_entry.insert(0, "08:00")
        ttk.Label(form, text="End:").grid(row=0, column=4, sticky="e")
        self.end_entry = ttk.Entry(form, width=7)
        self.end_entry.grid(row=0, column=5, padx=3)
        self.end_entry.insert(0, "12:00")
        ttk.Label(form, text="Min staff:").grid(row=1, column=0,
                                                sticky="e")
        self.min_entry = ttk.Entry(form, width=7)
        self.min_entry.grid(row=1, column=1, sticky="w", padx=3,
                            pady=4)
        self.min_entry.insert(0, "1")
        ttk.Label(form, text="(0 = cover not required)").grid(
            row=1, column=2, columnspan=4, sticky="w")
        btns = ttk.Frame(self)
        btns.pack(padx=10, pady=6, fill="x")
        ttk.Button(btns, text="Add shift",
                   command=self._add).pack(side="left", padx=3)
        ttk.Button(btns, text="Remove selected",
                   command=self._remove).pack(side="left", padx=3)
        ttk.Button(btns, text="Done",
                   command=self.destroy).pack(side="right", padx=3)
        self._refresh_list()

    def _refresh_list(self):
        self.listbox.delete(0, "end")
        for tpl in self.store.get("templates", []):
            need = tpl.get("min_staff", 0)
            need_txt = f"need {need}" if need else "cover optional"
            self.listbox.insert(
                "end",
                f"{tpl['name']}  {tpl['start']}-{tpl['end']}  "
                f"({need_txt})")

    def _add(self):
        tpl, err = shift_sched.add_template(
            self.store, self.name_entry.get(), self.start_entry.get(),
            self.end_entry.get(), min_staff=self.min_entry.get())
        if tpl is None:
            messagebox.showerror("Cannot add shift", err)
            return
        self.result_changed = True
        self._refresh_list()

    def _remove(self):
        sel = self.listbox.curselection()
        if not sel:
            return
        tpl = self.store["templates"][sel[0]]
        ok, err = shift_sched.remove_template(self.store, tpl["id"])
        if not ok:
            messagebox.showerror("Cannot remove shift", err)
            return
        self.result_changed = True
        self._refresh_list()


class AssignDialog(tk.Toplevel):
    """Pick who works one shift cell: checkboxes per staff member."""

    def __init__(self, parent, store, day_iso, tpl, loc, pro):
        super().__init__(parent)
        self.store = store
        self.day_iso = day_iso
        self.tpl = tpl
        self.loc = loc
        self.pro = pro
        self.applied = False
        self.title(f"{tpl['name']} — {day_iso} "
                   f"({tpl['start']}-{tpl['end']})")
        self.transient(parent)
        self.grab_set()
        ttk.Label(self, text=f"{tpl['name']} at {loc['name']} on "
                  f"{day_iso} — tick who works this shift:").pack(
                      padx=12, pady=8, anchor="w")
        current = {a["staff_id"] for a in shift_sched.assignments_on(
            store, day_iso, tpl["id"], loc["id"])}
        self.vars = {}
        box = ttk.Frame(self)
        box.pack(padx=12, pady=4, anchor="w")
        for person in store.get("staff", []):
            var = tk.BooleanVar(value=person["id"] in current)
            self.vars[person["id"]] = var
            ttk.Checkbutton(
                box,
                text=f"{person['name']} ({person.get('role', '')})",
                variable=var).pack(anchor="w")
        if not store.get("staff"):
            ttk.Label(box, text="No staff yet — add staff first."
                      ).pack(anchor="w")
        self.warn_label = ttk.Label(self, text="", foreground="#b91c1c")
        self.warn_label.pack(padx=12, pady=4, anchor="w")
        btns = ttk.Frame(self)
        btns.pack(padx=12, pady=8, fill="x")
        ttk.Button(btns, text="OK", command=self._apply).pack(
            side="left", padx=3)
        ttk.Button(btns, text="Cancel",
                   command=self.destroy).pack(side="left", padx=3)

    def _apply(self):
        wanted = {pid for pid, var in self.vars.items() if var.get()}
        current = {a["staff_id"] for a in shift_sched.assignments_on(
            self.store, self.day_iso, self.tpl["id"],
            self.loc["id"])}
        errors = []
        for pid in sorted(current - wanted):
            shift_sched.unassign(self.store, pid, self.day_iso,
                                 self.tpl["id"], self.loc["id"])
        for pid in sorted(wanted - current):
            ok, err = shift_sched.assign(
                self.store, pid, self.day_iso, self.tpl["id"],
                self.loc["id"], pro=self.pro)
            if not ok:
                errors.append(err)
        self.applied = True
        self.destroy()
        if errors:
            messagebox.showwarning(
                "Some assignments were not saved",
                "\n".join(errors))


class App(tk.Tk):
    def __init__(self, demo=None, shot_path=None):
        super().__init__()
        self.title(f"{APP_TITLE} {APP_VERSION}")
        self.geometry("1280x800+0+0")
        self.pro = False
        self.demo = demo is not None
        self.shot_path = shot_path
        self.store = shift_sched.load_store(resource_path(DATA_FILE))
        seed_defaults(self.store)
        self.week_monday = shift_sched.week_monday(date.today())
        self.location_id = (self.store["locations"][0]["id"]
                            if self.store.get("locations") else None)
        self._build_ui()
        if demo:
            self._demo(demo)
        self.refresh()
        if shot_path:
            self.after(900, self._capture_and_quit)

    # ---------------------------------------------------------------- UI
    def _build_ui(self):
        top = ttk.Frame(self)
        top.pack(fill="x", padx=8, pady=6)
        ttk.Label(top, text=APP_TITLE,
                  font=("TkDefaultFont", 14, "bold")).pack(
                      side="left")
        self.biz_label = ttk.Label(top, text="", foreground="#555555")
        self.biz_label.pack(side="left", padx=10)
        ttk.Label(top, text="Location:").pack(side="left", padx=(16, 2))
        self.loc_combo = ttk.Combobox(top, width=16,
                                      state="readonly")
        self.loc_combo.pack(side="left")
        self.loc_combo.bind("<<ComboboxSelected>>",
                            self._on_location)
        ttk.Button(top, text="◀ Prev",
                   command=lambda: self._shift_week(-1)).pack(
                       side="left", padx=(16, 2))
        self.week_label = ttk.Label(top, text="", width=24,
                                    anchor="center")
        self.week_label.pack(side="left")
        ttk.Button(top, text="Next ▶",
                   command=lambda: self._shift_week(1)).pack(
                       side="left", padx=2)
        ttk.Button(top, text="This week",
                   command=self._this_week).pack(side="left", padx=6)
        self.pro_label = ttk.Label(top, text="FREE version",
                                   foreground="#b45309",
                                   font=("TkDefaultFont", 10, "bold"))
        self.pro_label.pack(side="right", padx=6)
        self.activate_btn = ttk.Button(top, text="Activate Pro",
                                       command=self._activate_dialog)
        self.activate_btn.pack(side="right")

        mid = ttk.Frame(self)
        mid.pack(fill="both", expand=True, padx=8, pady=2)

        left = ttk.LabelFrame(mid, text="Staff", width=285)
        left.pack(side="left", fill="y", padx=(0, 8))
        left.pack_propagate(False)
        self.staff_tree = ttk.Treeview(
            left, columns=("role", "hours"), show="tree headings",
            height=18)
        self.staff_tree.heading("#0", text="Name")
        self.staff_tree.column("#0", width=105)
        self.staff_tree.heading("role", text="Role")
        self.staff_tree.column("role", width=65)
        self.staff_tree.heading("hours", text="Hours")
        self.staff_tree.column("hours", width=82)
        self.staff_tree.pack(fill="both", expand=True, padx=4, pady=4)
        lbtns = ttk.Frame(left)
        lbtns.pack(fill="x", padx=4, pady=4)
        ttk.Button(lbtns, text="Add staff",
                   command=self._add_staff).pack(side="left", padx=2)
        ttk.Button(lbtns, text="Remove",
                   command=self._remove_staff).pack(side="left",
                                                    padx=2)
        ttk.Button(left, text="Manage shift templates…",
                   command=self._manage_shifts).pack(fill="x", padx=4,
                                                     pady=4)
        ttk.Label(left, text="Click a grid cell to assign\nstaff to "
                  "that shift.", foreground="#555555",
                  justify="left").pack(padx=6, pady=6, anchor="w")

        self.grid_frame = ttk.LabelFrame(mid, text="Weekly rota")
        self.grid_frame.pack(side="left", fill="both", expand=True)

        bottom = ttk.Frame(self)
        bottom.pack(fill="x", padx=8, pady=4)
        ttk.Label(bottom, text="Conflicts — fix before printing:",
                  font=("TkDefaultFont", 10, "bold")).pack(anchor="w")
        self.conflict_text = tk.Text(bottom, height=6, wrap="word",
                                     state="disabled",
                                     font=("TkDefaultFont", 9))
        self.conflict_text.pack(fill="x")
        self.conflict_text.tag_config("OVERLAP", foreground="#b91c1c",
                                      font=("TkDefaultFont", 9, "bold"))
        self.conflict_text.tag_config("OVERTIME", foreground="#b91c1c",
                                      font=("TkDefaultFont", 9, "bold"))
        self.conflict_text.tag_config("UNDERSTAFFED",
                                      foreground="#92400e")
        self.conflict_text.tag_config("OK", foreground="#166534")

        actions = ttk.Frame(self)
        actions.pack(fill="x", padx=8, pady=4)
        ttk.Button(actions, text="Export CSV",
                   command=self._export_csv).pack(side="left", padx=2)
        self.pdf_btn = ttk.Button(actions, text="Export PDF (Pro)",
                                  command=self._export_pdf)
        self.pdf_btn.pack(side="left", padx=2)
        self.copy_btn = ttk.Button(actions,
                                   text="Copy previous week (Pro)",
                                   command=self._copy_week)
        self.copy_btn.pack(side="left", padx=2)
        self.status = ttk.Label(actions, text="", foreground="#555555")
        self.status.pack(side="left", padx=10)
        ttk.Label(self, text="Honest limits: manual assignment + "
                  "conflict warnings only (no auto-scheduler); no "
                  "cloud sync, no mobile app, no payroll math.",
                  foreground="#888888").pack(fill="x", padx=8, pady=2)

    # ------------------------------------------------------------ refresh
    def _monday_iso(self):
        return self.week_monday.isoformat()

    def _save(self):
        if self.demo:
            return
        shift_sched.save_store(self.store, resource_path(DATA_FILE))

    def refresh(self):
        monday = self._monday_iso()
        days = shift_sched.week_dates(self.week_monday)
        biz = (self.store.get("business", {}) or {}).get("name") or ""
        self.biz_label.config(text=biz)
        locs = self.store.get("locations", [])
        self.loc_combo["values"] = [loc["name"] for loc in locs] + \
            ["+ Add location…"]
        cur = shift_sched.get_location(self.store, self.location_id)
        self.loc_combo.set(cur["name"] if cur else "")
        self.week_label.config(
            text=f"Week of {days[0].strftime('%a %d %b %Y')}")
        # Staff tree.
        for row in self.staff_tree.get_children():
            self.staff_tree.delete(row)
        for person in self.store.get("staff", []):
            hours = shift_sched.staff_week_hours(
                self.store, person["id"], monday)
            cap = person.get("max_hours", shift_sched.DEFAULT_MAX_HOURS)
            tag = "over" if hours > cap else ""
            self.staff_tree.insert("", "end", text=person["name"],
                                   values=(person.get("role", ""),
                                           f"{hours:.1f} / {cap}h"),
                                   tags=(tag,))
        self.staff_tree.tag_configure("over", foreground="#b91c1c")
        # Grid.
        for widget in self.grid_frame.winfo_children():
            widget.destroy()
        templates = self.store.get("templates", [])
        overlaps = shift_sched.overlap_keys(self.store, monday)
        problems = shift_sched.detect_conflicts(self.store, monday)
        understaffed = {(p.get("date"), p.get("template_id"),
                         p.get("location_id"))
                        for p in problems
                        if p["type"] == "UNDERSTAFFED"}
        ttk.Label(self.grid_frame, text="Shift",
                  font=("TkDefaultFont", 10, "bold")).grid(
                      row=0, column=0, padx=3, pady=3, sticky="w")
        for col, d in enumerate(days, start=1):
            ttk.Label(self.grid_frame,
                      text=f"{shift_sched.DAYS[d.weekday()]}\n"
                           f"{d.day}/{d.month}",
                      font=("TkDefaultFont", 10, "bold"),
                      anchor="center").grid(row=0, column=col, padx=2,
                                            pady=3, sticky="nsew")
            self.grid_frame.columnconfigure(col, weight=1)
        for r, tpl in enumerate(templates, start=1):
            need = tpl.get("min_staff", 0)
            hdr = (f"{tpl['name']}\n{tpl['start']}-{tpl['end']}"
                   + (f"\nneed {need}" if need else ""))
            ttk.Label(self.grid_frame, text=hdr, anchor="w",
                      font=("TkDefaultFont", 9)).grid(
                          row=r, column=0, padx=3, pady=2, sticky="w")
            for col, d in enumerate(days, start=1):
                day_iso = d.isoformat()
                assigned = shift_sched.assignments_on(
                    self.store, day_iso, tpl["id"], self.location_id)
                names = []
                for a in assigned:
                    person = shift_sched.get_staff(
                        self.store, a["staff_id"])
                    if person:
                        names.append(person["name"].split(" ")[0])
                shown = names[:2]
                if len(names) > 2:
                    shown.append(f"+{len(names) - 2} more")
                cell_over = any(
                    (a["staff_id"], day_iso, tpl["id"]) in overlaps
                    for a in assigned)
                cell_short = (day_iso, tpl["id"],
                              self.location_id) in understaffed
                bg = AMBER_BG if cell_short else WHITE_BG
                fg = "#b91c1c" if cell_over else "#000000"
                font = ("TkDefaultFont", 9, "bold") if cell_over else \
                    ("TkDefaultFont", 9)
                btn = tk.Button(
                    self.grid_frame, text="\n".join(shown) or "—",
                    bg=bg, fg=fg, font=font, width=13, height=3,
                    relief="groove",
                    command=lambda dd=day_iso, tt=tpl:
                        self._open_assign(dd, tt))
                btn.grid(row=r, column=col, padx=2, pady=2,
                         sticky="nsew")
        # Conflicts.
        self.conflict_text.config(state="normal")
        self.conflict_text.delete("1.0", "end")
        if not problems:
            self.conflict_text.insert("end",
                                      "No conflicts: no overlaps, "
                                      "nobody over their weekly cap, "
                                      "every shift that needs cover "
                                      "has it.", "OK")
        else:
            for prob in problems[:14]:
                self.conflict_text.insert(
                    "end", f"[{prob['type']}] {prob['message']}\n",
                    prob["type"])
            if len(problems) > 14:
                self.conflict_text.insert(
                    "end", f"…and {len(problems) - 14} more.\n")
        self.conflict_text.config(state="disabled")
        counts = shift_sched.conflict_counts(self.store, monday)
        total = sum(counts.values())
        summary = shift_sched.week_summary(self.store, monday)
        limits = ("Free: up to 5 staff • 1 location • 1 week • "
                  "CSV export only" if not self.pro else
                  "Pro: 30 staff • multi-location • PDF • copy week")
        self.status.config(
            text=f"{summary['total_shifts']} shifts • "
                 f"{len(self.store.get('staff', []))} staff • "
                 f"{total} conflicts ({counts['OVERLAP']} overlap, "
                 f"{counts['OVERTIME']} overtime, "
                 f"{counts['UNDERSTAFFED']} understaffed) • {limits}")
        self.pdf_btn.config(state="normal" if self.pro else "disabled")
        self.copy_btn.config(state="normal" if self.pro else
                             "disabled")

    # ------------------------------------------------------------ actions
    def _shift_week(self, delta):
        self.week_monday += timedelta(days=7 * delta)
        self.refresh()

    def _this_week(self):
        self.week_monday = shift_sched.week_monday(date.today())
        self.refresh()

    def _on_location(self, event):
        value = self.loc_combo.get()
        if value == "+ Add location…":
            name = simpledialog.askstring("Add location",
                                          "Location name:")
            if name:
                loc, err = shift_sched.add_location(
                    self.store, name, pro=self.pro)
                if loc is None:
                    messagebox.showerror("Cannot add location", err)
                    self.refresh()
                    return
                self.location_id = loc["id"]
                self._save()
            self.refresh()
            return
        for loc in self.store.get("locations", []):
            if loc["name"] == value:
                self.location_id = loc["id"]
                break
        self.refresh()

    def _open_assign(self, day_iso, tpl):
        loc = shift_sched.get_location(self.store, self.location_id)
        if loc is None:
            messagebox.showinfo("No location",
                                "Add a location first.")
            return
        dialog = AssignDialog(self, self.store, day_iso, tpl, loc,
                              self.pro)
        self.wait_window(dialog)
        if dialog.applied:
            self._save()
            self.refresh()

    def _add_staff(self):
        dialog = StaffDialog(self)
        if dialog.person is None:
            return
        try:
            cap = int(dialog.person["cap"])
        except (TypeError, ValueError):
            messagebox.showerror("Invalid cap",
                                 "Weekly hour cap must be a number.")
            return
        person, err = shift_sched.add_staff(
            self.store, dialog.person["name"], dialog.person["role"],
            cap, pro=self.pro)
        if person is None:
            messagebox.showerror("Cannot add staff", err)
            return
        self._save()
        self.refresh()

    def _remove_staff(self):
        sel = self.staff_tree.selection()
        if not sel:
            messagebox.showinfo("Remove staff",
                                "Select a staff member first.")
            return
        name = self.staff_tree.item(sel[0], "text")
        person = next((p for p in self.store.get("staff", [])
                       if p["name"] == name), None)
        if person is None:
            return
        ok, err = shift_sched.remove_staff(self.store, person["id"])
        if not ok:
            messagebox.showerror("Cannot remove staff", err)
            return
        self._save()
        self.refresh()

    def _manage_shifts(self):
        dialog = ShiftsDialog(self, self.store, self.pro)
        self.wait_window(dialog)
        if dialog.result_changed:
            self._save()
            self.refresh()

    def _activate_dialog(self):
        key = simpledialog.askstring(
            "Activate Pro",
            "Enter your Pro licence key (SHIFT-XXXXXXXX):")
        if not key:
            return
        if shift_sched.validate_key(key):
            self.pro = True
            self.pro_label.config(text="PRO version — unlocked",
                                  foreground="#166534")
            self.activate_btn.pack_forget()
            messagebox.showinfo("Pro unlocked",
                                "Pro unlocked: up to 30 staff, "
                                "multiple locations, PDF export, "
                                "copy previous week.")
            self.refresh()
        else:
            messagebox.showerror("Invalid key",
                                 "That licence key is not valid.")

    def _export_csv(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile=f"rota-{self._monday_iso()}.csv")
        if not path:
            return
        shift_sched.export_csv(self.store, self._monday_iso(), path)
        messagebox.showinfo("CSV exported", f"Saved to:\n{path}")

    def _export_pdf(self):
        if not self.pro:
            messagebox.showinfo("Pro feature",
                                "PDF export is a Pro feature "
                                "($9.99 one-time).")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF files", "*.pdf")],
            initialfile=f"rota-{self._monday_iso()}.pdf")
        if not path:
            return
        shift_sched.export_pdf(self.store, self._monday_iso(), path)
        messagebox.showinfo("PDF exported", f"Saved to:\n{path}")

    def _copy_week(self):
        if not self.pro:
            messagebox.showinfo("Pro feature",
                                "Copying a week is a Pro feature "
                                "($9.99 one-time).")
            return
        prev = (self.week_monday - timedelta(days=7)).isoformat()
        copied = shift_sched.copy_week(self.store, prev,
                                       self._monday_iso(), pro=True)
        self._save()
        self.refresh()
        messagebox.showinfo("Week copied",
                            f"Copied {copied} shift(s) from the "
                            f"week of {prev}.")

    # -------------------------------------------------------------- demo
    def _demo(self, mode):
        if mode == "good":
            self.store = shift_sched.load_store(
                resource_path(os.path.join("samples",
                                           "sample_good.json")))
            self.week_monday = shift_sched.week_monday(
                date(2026, 12, 7))
            self.location_id = self.store["locations"][0]["id"]
            self.refresh()
            self.status.config(text="Free version — Bean & Leaf "
                               "Cafe, week of Mon 07 Dec 2026: 28 "
                               "shifts, 0 conflicts. Export CSV to "
                               "share the rota.")
        elif mode == "bad":
            self.store = shift_sched.load_store(
                resource_path(os.path.join("samples",
                                           "sample_limit.json")))
            self.week_monday = shift_sched.week_monday(
                date(2026, 12, 7))
            self.location_id = self.store["locations"][0]["id"]
            self.refresh()
            self.status.config(text="Free version — 3 conflicts to "
                               "fix: Ana overlaps, Dan is at 80.0h "
                               "(40h cap), Tuesday Evening has no "
                               "one. Fix them before printing.")
        elif mode == "pro":
            self.pro = True
            self.pro_label.config(text="PRO version — unlocked",
                                  foreground="#166534")
            self.activate_btn.pack_forget()
            self.store = shift_sched.load_store(
                resource_path(os.path.join("samples",
                                           "sample_good.json")))
            self.week_monday = shift_sched.week_monday(
                date(2026, 12, 7))
            self.location_id = self.store["locations"][0]["id"]
            self.refresh()
        self.update_idletasks()

    def _capture_and_quit(self):
        self.update_idletasks()
        self.update()
        try:
            import mss
            with mss.mss() as sct:
                shot = sct.grab({"top": 0, "left": 0, "width": 1280,
                                 "height": 800})
                mss.tools.to_png(shot.rgb, shot.size,
                                 output=self.shot_path)
            print(f"screenshot saved: {self.shot_path}")
        except Exception as exc:  # noqa: BLE001 - report, don't hang
            print(f"screenshot failed: {exc}")
        self.destroy()


def main():
    demo = None
    shot_path = None
    if len(sys.argv) > 2 and sys.argv[1] == "--screenshot":
        shot_path = sys.argv[2]
        demo = sys.argv[3] if len(sys.argv) > 3 else "good"
    app = App(demo=demo, shot_path=shot_path)
    app.mainloop()


if __name__ == "__main__":
    main()
