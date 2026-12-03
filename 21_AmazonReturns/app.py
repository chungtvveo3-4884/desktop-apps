#!/usr/bin/env python3
"""Amazon Returns Tracker — desktop GUI (v1.0).

tkinter app, Free/Pro gating, offline, no account.
Free: 5 open FBM RMAs + 5 FBA reimbursement candidates.
Pro ($14.99 one-time, offline licence key): unlimited RMAs and
candidates, return-reason report by SKU, due-soon export.
Licence key format: AMAZRET- + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): AMAZRET-00000000.

RULES (Amazon, in force 18/12/2026 for the 7-day rule):
  - FBM: 7 calendar days from the return request to upload a
    prepaid label in Seller Central or issue a full returnless
    refund; otherwise Amazon may refund the buyer and debit the
    account. Labels sent only through buyer messaging do NOT
    count. Heavy/bulky items temporarily excluded.
  - After the return is scanned received: refund due in 4 days.
  - SAFE-T claim window: 30 days from the return request.
  - The app only FINDS money and counts deadlines — it never
    files a claim; claims are filed by hand in Seller Central.

DATA SOURCE: no Seller Central account was available while
building this app, so the Manage Returns CSV export could NOT be
verified. FBM returns are entered BY HAND — manual entry is the
primary input. FBA reports (Customer Returns, Inventory
Adjustments, Reimbursements) are documented exportable and can
be imported; the importer maps common header variants and
reports missing columns instead of guessing.

Demo mode for Store screenshots:
    python3 app.py --screenshot good|bad|pro
"""

import os
import sys
import tkinter as tk
from datetime import date, timedelta
from decimal import Decimal
from tkinter import filedialog, messagebox, ttk

import amazon_returns as ar
from amazon_returns import (breakeven_suggestion, compute_clocks,
                            due_soon_list, load_data,
                            normalize_rma, parse_date, parse_money,
                            read_report_csv, reconcile,
                            render_reason_report,
                            rma_overall_status, save_data,
                            unreimbursed_total, validate_key,
                            write_claim_csv)

APP_TITLE = "Amazon Returns Tracker"
APP_VERSION = "1.0.0"
KEY_PREFIX = "AMAZRET-"
DATA_FILE = "returns_data.json"
FREE_OPEN_RMAS = 5
FREE_CANDIDATES = 5

FOOTER = ("FBM: 7 calendar days from the return request to upload "
          "a prepaid label or issue a returnless refund (rule in "
          "force 18/12/2026); refund due 4 days after the return "
          "is scanned received; SAFE-T window 30 days. Labels sent "
          "only through buyer messaging do not count. FBM returns "
          "are entered by hand — the Manage Returns export could "
          "not be verified. The app only finds money and counts "
          "deadlines; claims must be filed by hand in Seller "
          "Central.")


def resource_path(name):
    """Find a bundled file: next to the script, the exe, or cwd."""
    here = os.path.dirname(os.path.abspath(__file__))
    for base in (here, os.getcwd(), getattr(sys, "_MEIPASS", here)):
        path = os.path.join(base, name)
        if os.path.exists(path):
            return path
    return os.path.join(here, name)


def shorten(text, limit=48):
    """Shorten a table cell at a word boundary; full text lives
    in the detail line under the table."""
    text = str(text or "")
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return (cut or text[:limit]) + " …"


def fmt_money(value):
    return f"${value:.2f}" if value is not None else "—"


def fmt_days(days):
    if days is None:
        return "—"
    if days == 0:
        return "today"
    if days == 1:
        return "1 day left"
    if days > 0:
        return f"{days} days left"
    return f"{-days} day(s) overdue"


def fmt_clock(due, days_left, today):
    """Compact table cell: '12-09 · 6d left', '12-01 · 2d overdue',
    '12-03 · today', 'done', '—'. Full dates live in the detail
    line under the table. Year shown only when it differs from
    this year."""
    if due is None:
        return "—"
    if days_left is None:
        return "done"
    if due.year != today.year:
        stamp = due.strftime("%y-%m-%d")
    else:
        stamp = due.strftime("%m-%d")
    if days_left == 0:
        return f"{stamp} · today"
    if days_left > 0:
        return f"{stamp} · {days_left}d left"
    return f"{stamp} · {-days_left}d overdue"


class App(tk.Tk):
    def __init__(self, demo=None):
        super().__init__()
        self.title(f"{APP_TITLE} v{APP_VERSION}")
        self.geometry("1280x800")
        self.pro = False
        data = load_data(resource_path(DATA_FILE))
        self.rmas = data["rmas"]
        self.label_cost_default = data["label_cost"]
        self.fba_returns = []
        self.fba_reimbs = None
        self.fba_adjs = []
        self.candidates = []
        self._build_ui()
        self._refresh_fbm()
        self._refresh_fba()
        if demo:
            self._demo(demo)

    # ------------------------------------------------------------------
    def _build_ui(self):
        top = ttk.Frame(self, padding=10)
        top.pack(fill="x")
        ttk.Label(top, text=APP_TITLE,
                  font=("Segoe UI", 16, "bold")).pack(side="left")
        self.pro_label = ttk.Label(top, text="FREE version",
                                   font=("Segoe UI", 11))
        self.pro_label.pack(side="right")

        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=10, pady=(0, 5))
        self.fbm_tab = ttk.Frame(self.tabs, padding=8)
        self.fba_tab = ttk.Frame(self.tabs, padding=8)
        self.tabs.add(self.fbm_tab, text="FBM Returns")
        self.tabs.add(self.fba_tab, text="FBA Reimbursements")
        self._build_fbm_tab()
        self._build_fba_tab()

        keybar = ttk.Frame(self, padding=(10, 0, 10, 5))
        keybar.pack(fill="x")
        ttk.Label(keybar, text="Licence key:").pack(side="left")
        self.key_entry = ttk.Entry(keybar, width=24)
        self.key_entry.pack(side="left", padx=4)
        ttk.Button(keybar, text="Activate Pro",
                   command=self.activate).pack(side="left", padx=2)
        ttk.Label(keybar, text="Pro $14.99 one-time — unlimited "
                  "RMAs and candidates, reason report by SKU, "
                  "due-soon export.").pack(side="left", padx=8)

        self.status = ttk.Label(self, text="Add an RMA by hand, "
                                "or import an FBA report CSV.",
                                padding=(10, 0, 10, 4))
        self.status.pack(fill="x")
        footer = ttk.Label(self, text=FOOTER, wraplength=1260,
                           font=("Segoe UI", 9), foreground="#555555",
                           padding=(10, 0, 10, 8))
        footer.pack(fill="x")

    # ------------------------------------------------------------------
    def _build_fbm_tab(self):
        bar = ttk.Frame(self.fbm_tab)
        bar.pack(fill="x", pady=(0, 3))
        bar2 = ttk.Frame(self.fbm_tab)
        bar2.pack(fill="x", pady=(0, 6))
        ttk.Button(bar, text="Add RMA",
                   command=self.add_rma).pack(side="left", padx=2)
        ttk.Button(bar, text="Update selected",
                   command=self.update_rma).pack(side="left", padx=2)
        ttk.Button(bar, text="Delete selected",
                   command=self.delete_rma).pack(side="left", padx=2)
        ttk.Button(bar, text="Mark label uploaded",
                   command=lambda: self.set_status(
                       "label_uploaded")).pack(side="left", padx=2)
        ttk.Button(bar, text="Mark received",
                   command=self.mark_received).pack(side="left", padx=2)
        ttk.Button(bar, text="Mark refunded",
                   command=lambda: self.set_status(
                       "refunded")).pack(side="left", padx=2)
        ttk.Button(bar, text="Mark returnless",
                   command=lambda: self.set_status(
                       "returnless")).pack(side="left", padx=2)
        ttk.Button(bar2, text="Import RMA CSV",
                   command=self.import_rma_csv).pack(side="left",
                                                     padx=2)
        self.reason_btn = ttk.Button(
            bar2, text="Reason report by SKU (Pro)",
            command=self.show_reason_report, state="disabled")
        self.reason_btn.pack(side="left", padx=2)
        self.due_btn = ttk.Button(
            bar2, text="Export due-soon list (Pro)",
            command=self.export_due_soon, state="disabled")
        self.due_btn.pack(side="left", padx=2)

        main = ttk.Frame(self.fbm_tab)
        main.pack(fill="both", expand=True)
        form = ttk.LabelFrame(main, text="Return (RMA)", padding=8)
        form.pack(side="left", fill="y", padx=(0, 8))
        fields = [
            ("order_id", "Order ID:", 22),
            ("sku", "SKU:", 22),
            ("item_name", "Item:", 22),
            ("order_value", "Order value ($):", 14),
            ("request_date", "Request date:", 14),
            ("received_date", "Received date:", 14),
            ("label_cost", "Label cost ($):", 14),
            ("return_reason", "Return reason:", 22),
        ]
        self.entries = {}
        for row, (key, label, width) in enumerate(fields):
            ttk.Label(form, text=label).grid(row=row, column=0,
                                             sticky="e", pady=2)
            entry = ttk.Entry(form, width=width)
            entry.grid(row=row, column=1, sticky="w", padx=4, pady=2)
            self.entries[key] = entry
        self.entries["request_date"].insert(0, date.today().isoformat())
        self.entries["label_cost"].insert(
            0, f"{self.label_cost_default:.2f}")
        ttk.Label(form, text="Dates: YYYY-MM-DD.\nReceived date: "
                  "only once the item\nis scanned received.",
                  font=("Segoe UI", 9)).grid(
            row=len(fields), column=0, columnspan=2, sticky="w",
            pady=4)
        ttk.Label(form, text="Status:").grid(
            row=len(fields) + 1, column=0, sticky="e", pady=2)
        self.status_var = tk.StringVar(value="awaiting_label")
        self.status_combo = ttk.Combobox(
            form, textvariable=self.status_var,
            values=list(ar.RMA_STATUSES), width=19,
            state="readonly")
        self.status_combo.grid(row=len(fields) + 1, column=1,
                               sticky="w", padx=4, pady=2)
        ttk.Button(form, text="Load FBM sample",
                   command=self.load_fbm_sample).grid(
            row=len(fields) + 2, column=0, columnspan=2, pady=6)

        right = ttk.Frame(main)
        right.pack(side="left", fill="both", expand=True)
        ttk.Label(right, text="Open returns — 3 clocks each",
                  font=("Segoe UI", 11, "bold")).pack(anchor="w")
        cols = ("order", "sku", "value", "label", "refund",
                "safet", "status", "suggestion")
        self.tree = ttk.Treeview(right, columns=cols,
                                 show="headings", height=12)
        headings = (("order", "Order"), ("sku", "SKU"),
                    ("value", "Value"), ("label", "Label due"),
                    ("refund", "Refund due"), ("safet", "SAFE-T due"),
                    ("status", "Status"),
                    ("suggestion", "Cheaper"))
        widths = {"order": 155, "sku": 105, "value": 55,
                  "label": 130, "refund": 130, "safet": 130,
                  "status": 115, "suggestion": 115}
        for col, text in headings:
            self.tree.heading(col, text=text)
            self.tree.column(col, width=widths[col], stretch=False)
        self.tree.pack(fill="x")
        self.tree.tag_configure("OVERDUE", foreground="#b00020")
        self.tree.tag_configure("DUE", foreground="#9a6b00")
        self.tree.bind("<<TreeviewSelect>>",
                       lambda _e: self._show_fbm_detail())
        self.fbm_detail = ttk.Label(
            right, text="Select a return to see its full detail.",
            font=("Segoe UI", 10), wraplength=920,
            padding=(0, 6))
        self.fbm_detail.pack(anchor="w")
        self.fbm_summary = ttk.Label(right, text="", font=(
            "Segoe UI", 10), padding=(0, 2))
        self.fbm_summary.pack(anchor="w")

    def _build_fba_tab(self):
        bar = ttk.Frame(self.fba_tab)
        bar.pack(fill="x", pady=(0, 3))
        bar2 = ttk.Frame(self.fba_tab)
        bar2.pack(fill="x", pady=(0, 6))
        ttk.Button(bar, text="Import Customer Returns CSV",
                   command=lambda: self.import_fba_csv(
                       "returns")).pack(side="left", padx=2)
        ttk.Button(bar, text="Import Reimbursements CSV",
                   command=lambda: self.import_fba_csv(
                       "reimbursements")).pack(side="left", padx=2)
        ttk.Button(bar, text="Import Adjustments CSV",
                   command=lambda: self.import_fba_csv(
                       "adjustments")).pack(side="left", padx=2)
        self.claim_btn = ttk.Button(
            bar2, text="Export claim list CSV",
            command=self.export_claims, state="disabled")
        self.claim_btn.pack(side="left", padx=2)
        ttk.Button(bar2, text="Load FBA samples",
                   command=self.load_fba_samples).pack(side="left",
                                                       padx=2)

        ttk.Label(self.fba_tab, text="Returned orders vs money "
                  "already reimbursed — unmatched orders may still "
                  "be owed to you (check in Seller Central).",
                  font=("Segoe UI", 11, "bold")).pack(anchor="w")
        cols = ("order", "sku", "return", "amount", "reimbursed",
                "safet", "notes")
        self.fba_tree = ttk.Treeview(self.fba_tab, columns=cols,
                                     show="headings", height=14)
        headings = (("order", "Order"), ("sku", "SKU"),
                    ("return", "Returned"), ("amount", "Amount"),
                    ("reimbursed", "Reimbursed?"),
                    ("safet", "SAFE-T left"),
                    ("notes", "Notes"))
        widths = {"order": 155, "sku": 105, "return": 90,
                  "amount": 80, "reimbursed": 110, "safet": 110,
                  "notes": 380}
        for col, text in headings:
            self.fba_tree.heading(col, text=text)
            self.fba_tree.column(col, width=widths[col],
                                 stretch=False)
        self.fba_tree.pack(fill="x", pady=(6, 0))
        self.fba_tree.tag_configure("OWED", foreground="#b00020")
        self.fba_tree.tag_configure("OK", foreground="#0a6b2e")
        self.fba_tree.bind("<<TreeviewSelect>>",
                           lambda _e: self._show_fba_detail())
        self.fba_detail = ttk.Label(
            self.fba_tab,
            text="Import the Customer Returns report to begin.",
            font=("Segoe UI", 10), wraplength=920, padding=(0, 6))
        self.fba_detail.pack(anchor="w")
        self.fba_summary = ttk.Label(self.fba_tab, text="", font=(
            "Segoe UI", 10), padding=(0, 2))
        self.fba_summary.pack(anchor="w")

    # ------------------------------------------------------------------
    def _save(self):
        save_data(resource_path(DATA_FILE), self.rmas,
                  self.label_cost_default)

    def _open_rma_count(self):
        return sum(1 for r in self.rmas
                   if r["status"] in ("awaiting_label",
                                      "label_uploaded",
                                      "item_received"))

    def _read_form(self):
        raw = {
            "order_id": self.entries["order_id"].get(),
            "sku": self.entries["sku"].get(),
            "item_name": self.entries["item_name"].get(),
            "order_value": self.entries["order_value"].get(),
            "request_date": self.entries["request_date"].get(),
            "received_date": self.entries["received_date"].get(),
            "label_cost": self.entries["label_cost"].get(),
            "return_reason": self.entries["return_reason"].get(),
            "status": self.status_var.get(),
        }
        return normalize_rma(raw)

    def _fill_form(self, rma):
        values = {
            "order_id": rma["order_id"],
            "sku": rma["sku"],
            "item_name": rma["item_name"],
            "order_value": f"{rma['order_value']:.2f}",
            "request_date": rma["request_date"].isoformat(),
            "received_date": (rma["received_date"].isoformat()
                              if rma["received_date"] else ""),
            "label_cost": f"{rma['label_cost']:.2f}",
            "return_reason": rma["return_reason"],
        }
        for key, value in values.items():
            entry = self.entries[key]
            entry.delete(0, "end")
            entry.insert(0, value)
        self.status_var.set(rma["status"])

    def _selected_rma(self):
        selected = self.tree.selection()
        if not selected:
            return None
        index = self.tree.index(selected[0])
        return self.rmas[index] if index < len(self.rmas) else None

    def add_rma(self):
        try:
            rma = self._read_form()
        except ValueError as exc:
            messagebox.showerror("Invalid return", str(exc))
            return
        if any(r["order_id"] == rma["order_id"] for r in self.rmas):
            messagebox.showerror(
                "Duplicate order",
                f"Order {rma['order_id']} is already in the list.")
            return
        if not self.pro and rma["status"] in (
                "awaiting_label", "label_uploaded", "item_received") \
                and self._open_rma_count() >= FREE_OPEN_RMAS:
            messagebox.showinfo(
                "Free limit",
                f"Free tracks {FREE_OPEN_RMAS} open returns. "
                "Activate Pro ($14.99 one-time) for unlimited.")
            return
        self.rmas.append(rma)
        self._save()
        self._refresh_fbm()
        self.status.config(
            text=f"Added return {rma['order_id']}.")

    def update_rma(self):
        selected = self._selected_rma()
        if selected is None:
            messagebox.showinfo("Nothing selected",
                                "Select a return in the table first.")
            return
        try:
            updated = self._read_form()
        except ValueError as exc:
            messagebox.showerror("Invalid return", str(exc))
            return
        if updated["order_id"] != selected["order_id"] and any(
                r["order_id"] == updated["order_id"]
                for r in self.rmas):
            messagebox.showerror(
                "Duplicate order",
                f"Order {updated['order_id']} is already in the list.")
            return
        self.rmas[self.rmas.index(selected)] = updated
        self._save()
        self._refresh_fbm()
        self.status.config(
            text=f"Updated return {updated['order_id']}.")

    def delete_rma(self):
        selected = self._selected_rma()
        if selected is None:
            messagebox.showinfo("Nothing selected",
                                "Select a return in the table first.")
            return
        self.rmas.remove(selected)
        self._save()
        self._refresh_fbm()
        self.status.config(
            text=f"Deleted return {selected['order_id']}.")

    def set_status(self, status):
        selected = self._selected_rma()
        if selected is None:
            messagebox.showinfo("Nothing selected",
                                "Select a return in the table first.")
            return
        if status == "refunded" and selected["received_date"] is None:
            messagebox.showerror(
                "Cannot mark refunded",
                "Set the received date first (Mark received).")
            return
        selected["status"] = status
        self._save()
        self._refresh_fbm()
        self.status.config(
            text=f"{selected['order_id']} -> "
                 f"{ar.RMA_STATUS_LABELS[status]}.")

    def mark_received(self):
        selected = self._selected_rma()
        if selected is None:
            messagebox.showinfo("Nothing selected",
                                "Select a return in the table first.")
            return
        selected["received_date"] = date.today()
        selected["status"] = "item_received"
        self._save()
        self._refresh_fbm()
        self.status.config(
            text=f"{selected['order_id']} marked received today; "
                 "refund due in 4 days.")

    def import_rma_csv(self):
        path = filedialog.askopenfilename(
            title="Open RMA CSV",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")])
        if not path:
            return
        import csv
        added = 0
        skipped = 0
        with open(path, newline="", encoding="utf-8-sig") as fh:
            for raw in csv.DictReader(fh):
                try:
                    rma = normalize_rma(raw)
                except ValueError:
                    skipped += 1
                    continue
                if any(r["order_id"] == rma["order_id"]
                       for r in self.rmas):
                    skipped += 1
                    continue
                if not self.pro and rma["status"] in (
                        "awaiting_label", "label_uploaded",
                        "item_received") \
                        and self._open_rma_count() >= FREE_OPEN_RMAS:
                    skipped += 1
                    continue
                self.rmas.append(rma)
                added += 1
        self._save()
        self._refresh_fbm()
        self.status.config(
            text=f"RMA import: {added} added, {skipped} skipped "
                 "(bad row, duplicate, or Free limit).")

    def load_fbm_sample(self):
        path = resource_path(os.path.join("samples",
                                          "sample_fbm_rma.csv"))
        if not os.path.exists(path):
            messagebox.showerror("Missing sample",
                                 f"Sample file not found:\n{path}")
            return
        import csv
        added = 0
        with open(path, newline="", encoding="utf-8-sig") as fh:
            for raw in csv.DictReader(fh):
                try:
                    rma = normalize_rma(raw)
                except ValueError:
                    continue
                if any(r["order_id"] == rma["order_id"]
                       for r in self.rmas):
                    continue
                self.rmas.append(rma)
                added += 1
        self._save()
        self._refresh_fbm()
        self.status.config(text=f"Loaded FBM sample: {added} added.")

    def show_reason_report(self):
        if not self.pro:
            return
        report = render_reason_report(self.rmas)
        path = filedialog.asksaveasfilename(
            title="Save reason report",
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt")],
            initialfile="return_reasons_by_sku.txt")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(report)
        self.status.config(text=f"Saved reason report: {path}")

    def export_due_soon(self):
        if not self.pro:
            return
        today = date.today()
        due = due_soon_list(self.rmas, today)
        path = filedialog.asksaveasfilename(
            title="Save due-soon list",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile="returns_due_soon.csv")
        if not path:
            return
        import csv
        with open(path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=[
                "order_id", "sku", "clock", "days_left", "status"])
            writer.writeheader()
            for row in due:
                writer.writerow({
                    "order_id": row["rma"]["order_id"],
                    "sku": row["rma"]["sku"],
                    "clock": row["clock"],
                    "days_left": row["days_left"],
                    "status": row["status"]})
        self.status.config(
            text=f"Saved due-soon list: {len(due)} return(s).")

    # ------------------------------------------------------------------
    def _refresh_fbm(self):
        today = date.today()
        for item in self.tree.get_children():
            self.tree.delete(item)
        for rma in self.rmas:
            clocks = compute_clocks(rma, today)
            label = fmt_clock(clocks["label_due"],
                              clocks["label_days_left"], today)
            refund = (fmt_clock(clocks["refund_due"],
                                clocks["refund_days_left"], today)
                      if clocks["refund_due"] is not None else "—")
            safet = fmt_clock(clocks["safet_due"],
                              clocks["safet_days_left"], today)
            overall = rma_overall_status(rma, today)
            if rma["status"] == "awaiting_label":
                suggestion, _ = breakeven_suggestion(rma)
                suggestion = ("Upload label" if suggestion
                              == "Upload label"
                              else "Returnless")
            else:
                suggestion = "—"
            tag = ()
            if overall == "OVERDUE":
                tag = ("OVERDUE",)
            elif overall in ("DUE SOON", "DUE TODAY"):
                tag = ("DUE",)
            self.tree.insert("", "end", values=(
                rma["order_id"], rma["sku"] or "—",
                fmt_money(rma["order_value"]), label, refund, safet,
                overall, suggestion), tags=tag)
        open_count = self._open_rma_count()
        overdue = sum(
            1 for r in self.rmas
            if rma_overall_status(r, today) == "OVERDUE")
        due = len(due_soon_list(self.rmas, today))
        self.fbm_summary.config(
            text=f"{len(self.rmas)} return(s), {open_count} open, "
                 f"{overdue} overdue, {due} due within 2 days. "
                 f"Free tracks {FREE_OPEN_RMAS} open returns; "
                 "Pro is unlimited.")
        self._show_fbm_detail()

    def _show_fbm_detail(self):
        selected = self._selected_rma()
        if selected is None:
            if self.rmas:
                worst = None
                for rma in self.rmas:
                    if rma_overall_status(rma, date.today()) \
                            == "OVERDUE":
                        worst = rma
                        break
                if worst is None:
                    for rma in self.rmas:
                        if rma_overall_status(rma, date.today()) \
                                in ("DUE SOON", "DUE TODAY"):
                            worst = rma
                            break
                selected = worst or self.rmas[0]
                self.tree.selection_set(
                    self.tree.get_children()[self.rmas.index(selected)])
            else:
                self.fbm_detail.config(
                    text="No returns yet — add one by hand, import "
                         "an RMA CSV, or load the FBM sample.")
                return
        today = date.today()
        clocks = compute_clocks(selected, today)
        parts = [f"Order {selected['order_id']}"]
        if selected["item_name"]:
            parts.append(selected["item_name"])
        if selected["sku"]:
            parts.append(f"SKU {selected['sku']}")
        parts.append(f"value {fmt_money(selected['order_value'])}")
        if selected["return_reason"]:
            parts.append(f"reason: {selected['return_reason']}")
        parts.append(
            "Label: " + (f"due {clocks['label_due'].isoformat()} "
                         f"({fmt_days(clocks['label_days_left'])})"
                         if clocks["label_days_left"] is not None
                         else "done / not needed"))
        if clocks["refund_due"] is not None:
            parts.append(
                "Refund: " + (
                    f"due {clocks['refund_due'].isoformat()} "
                    f"({fmt_days(clocks['refund_days_left'])})"
                    if clocks["refund_days_left"] is not None
                    else "done"))
        parts.append(
            "SAFE-T: " + (f"due {clocks['safet_due'].isoformat()} "
                          f"({fmt_days(clocks['safet_days_left'])})"
                          if clocks["safet_days_left"] is not None
                          else "done"))
        if selected["status"] == "awaiting_label":
            suggestion, saving = breakeven_suggestion(selected)
            parts.append(f"Cheaper move: {suggestion} "
                         f"(saves {fmt_money(saving)} vs the other "
                         f"move; label {fmt_money(selected['label_cost'])})")
        self.fbm_detail.config(text=" · ".join(parts))

    # ------------------------------------------------------------------
    def import_fba_csv(self, kind):
        path = filedialog.askopenfilename(
            title=f"Open {kind} CSV",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")])
        if not path:
            return
        try:
            rows, errors, missing = read_report_csv(path, kind)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Cannot read CSV", str(exc))
            return
        if kind == "returns":
            self.fba_returns = rows
        elif kind == "reimbursements":
            self.fba_reimbs = rows
        else:
            self.fba_adjs = rows
        note = ""
        if missing:
            note = (f" Missing columns (not guessed): "
                    f"{', '.join(missing)}.")
        if errors:
            note += (f" {len(errors)} row(s) could not be read "
                     f"(first: line {errors[0][0]}).")
        self._refresh_fba()
        self.status.config(
            text=f"Imported {kind}: {len(rows)} row(s).{note}")

    def load_fba_samples(self):
        ok = True
        for kind, name in (
                ("returns", "sample_fba_returns.csv"),
                ("reimbursements", "sample_reimbursements.csv"),
                ("adjustments", "sample_adjustments.csv")):
            path = resource_path(os.path.join("samples", name))
            if not os.path.exists(path):
                ok = False
                continue
            rows, _errors, _missing = read_report_csv(path, kind)
            if kind == "returns":
                self.fba_returns = rows
            elif kind == "reimbursements":
                self.fba_reimbs = rows
            else:
                self.fba_adjs = rows
        self._refresh_fba()
        self.status.config(
            text="Loaded FBA samples." if ok else
            "Some FBA samples are missing.")

    def export_claims(self):
        if not self.candidates:
            messagebox.showinfo("Nothing to export",
                                "Import the Customer Returns report "
                                "first.")
            return
        shown = self._shown_candidates()
        path = filedialog.asksaveasfilename(
            title="Save claim list",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile="fba_claim_list.csv")
        if not path:
            return
        write_claim_csv(path, shown)
        self.status.config(
            text=f"Saved claim list: {len(shown)} unreimbursed "
                 f"order(s). File claims by hand in Seller Central.")

    def _shown_candidates(self):
        """Candidates visible in the table: in Free, the first
        FREE_CANDIDATES unreimbursed ones (plus all reimbursed
        rows are shown too — they cost nothing to display)."""
        unreimb = [c for c in self.candidates if not c["reimbursed"]]
        if self.pro:
            return self.candidates
        shown_unreimb = unreimb[:FREE_CANDIDATES]
        return [c for c in self.candidates
                if c["reimbursed"] or c in shown_unreimb]

    def _refresh_fba(self):
        today = date.today()
        self.candidates = reconcile(
            self.fba_returns, self.fba_reimbs, today, self.fba_adjs)
        for item in self.fba_tree.get_children():
            self.fba_tree.delete(item)
        shown = self._shown_candidates()
        hidden = len(self.candidates) - len(shown)
        for cand in shown:
            reimb = ("YES " + fmt_money(cand["reimbursed_amount"])
                     if cand["reimbursed"]
                     else ("UNKNOWN" if not cand["checked"] else "NO"))
            safet = (fmt_days(cand["safet_days_left"])
                     if cand["safet_days_left"] is not None else "—")
            notes = []
            if cand["disposition"]:
                notes.append(cand["disposition"])
            if cand["adjustment_reasons"]:
                notes.append("Adj: " + ", ".join(
                    cand["adjustment_reasons"]))
            if cand["reason"]:
                notes.append(cand["reason"])
            tag = ()
            if not cand["reimbursed"] and cand["checked"]:
                tag = ("OWED",)
            elif cand["reimbursed"]:
                tag = ("OK",)
            self.fba_tree.insert("", "end", values=(
                cand["order_id"], cand["sku"] or "—",
                cand["return_date"].isoformat()
                if cand["return_date"] else "—",
                fmt_money(cand["amount"]), reimb, safet,
                shorten(" · ".join(notes), 44)), tags=tag)
        total, known, unknown = unreimbursed_total(self.candidates)
        unreimb_count = sum(1 for c in self.candidates
                            if not c["reimbursed"])
        text = (f"{len(self.candidates)} return(s) checked · "
                f"{unreimb_count} unreimbursed · known amount owed "
                f"{fmt_money(total)} ({known} with a known amount, "
                f"{unknown} unknown — check the order value in "
                f"Seller Central).")
        if hidden:
            text += (f" Free shows {FREE_CANDIDATES} candidates; "
                     f"{hidden} more hidden — Pro shows all.")
        if self.fba_reimbs is None:
            text += (" No Reimbursements report imported yet — "
                     "unmatched orders are UNKNOWN, not unpaid.")
        self.fba_summary.config(text=text)
        if self.candidates:
            self.claim_btn.config(state="normal")
        self._show_fba_detail()

    def _show_fba_detail(self):
        selected = self.fba_tree.selection()
        if not selected:
            if self.candidates:
                shown = self._shown_candidates()
                first = next((c for c in shown
                              if not c["reimbursed"]), None) \
                    or shown[0]
                index = self._shown_candidates().index(first)
                self.fba_tree.selection_set(
                    self.fba_tree.get_children()[index])
                selected = self.fba_tree.selection()
            else:
                self.fba_detail.config(
                    text="Import the Customer Returns report to "
                         "begin.")
                return
        index = self.fba_tree.index(selected[0])
        shown = self._shown_candidates()
        if index >= len(shown):
            return
        cand = shown[index]
        parts = [f"Order {cand['order_id']}"]
        if cand["item_name"]:
            parts.append(cand["item_name"])
        if cand["sku"]:
            parts.append(f"SKU {cand['sku']}")
        if cand["return_date"]:
            parts.append("returned "
                         + cand["return_date"].isoformat())
        if cand["amount"] is not None:
            parts.append(f"amount {fmt_money(cand['amount'])}")
        else:
            parts.append("amount unknown — check the order value "
                         "in Seller Central")
        if cand["reimbursed"]:
            parts.append("REIMBURSED "
                         + fmt_money(cand["reimbursed_amount"]))
        elif not cand["checked"]:
            parts.append("NOT CHECKED — import the Reimbursements "
                         "report to compare")
        else:
            parts.append("NOT REIMBURSED — candidate for a SAFE-T "
                         "claim (file by hand in Seller Central)")
        if cand["safet_due"] is not None:
            parts.append(
                f"SAFE-T due {cand['safet_due'].isoformat()} "
                f"({fmt_days(cand['safet_days_left'])})")
        if cand["disposition"]:
            parts.append(f"disposition: {cand['disposition']}")
        if cand["adjustment_reasons"]:
            parts.append("adjustments: " + ", ".join(
                cand["adjustment_reasons"]))
        self.fba_detail.config(text=" · ".join(parts))

    # ------------------------------------------------------------------
    def activate(self):
        key = self.key_entry.get()
        if validate_key(key):
            self.pro = True
            self.pro_label.config(text="PRO version — unlocked")
            self.reason_btn.config(state="normal")
            self.due_btn.config(state="normal")
            self._refresh_fbm()
            self._refresh_fba()
            self.status.config(
                text="Pro unlocked. Unlimited RMAs and candidates, "
                     "reason report and due-soon export enabled.")
        else:
            messagebox.showerror("Invalid key",
                                 "That licence key is not valid.")

    # ------------------------------------------------------------------
    def _demo(self, mode):
        today = date.today()
        if mode == "good":
            self.rmas = [
                ar.normalize_rma({
                    "order_id": "111-2223334-5556667",
                    "sku": "B08STICKER01",
                    "item_name": "Vinyl Sticker Pack",
                    "order_value": "12.99",
                    "request_date":
                        (today - timedelta(days=1)).isoformat(),
                    "label_cost": "7.33",
                    "return_reason": "Changed mind",
                    "status": "awaiting_label"}),
                ar.normalize_rma({
                    "order_id": "112-7654321-0099887",
                    "sku": "B07MUG1234",
                    "item_name": "Handmade Ceramic Mug",
                    "order_value": "29.99",
                    "request_date":
                        (today - timedelta(days=2)).isoformat(),
                    "label_cost": "7.33",
                    "return_reason": "Wrong color",
                    "status": "label_uploaded"}),
                ar.normalize_rma({
                    "order_id": "113-4455667-9988776",
                    "sku": "B09CABLE99",
                    "item_name": "USB-C Cable 2m",
                    "order_value": "12.50",
                    "request_date":
                        (today - timedelta(days=6)).isoformat(),
                    "received_date":
                        (today - timedelta(days=1)).isoformat(),
                    "label_cost": "7.33",
                    "return_reason": "Changed mind",
                    "status": "item_received"}),
            ]
            self._refresh_fbm()
            self.status.config(text="Demo: all returns on time.")
        elif mode == "bad":
            self.rmas = [
                ar.normalize_rma({
                    "order_id": "111-2223334-5556667",
                    "sku": "B08STICKER01",
                    "item_name": "Vinyl Sticker Pack",
                    "order_value": "2.98",
                    "request_date":
                        (today - timedelta(days=9)).isoformat(),
                    "label_cost": "7.33",
                    "return_reason": "Changed mind",
                    "status": "awaiting_label"}),
                ar.normalize_rma({
                    "order_id": "112-7654321-0099887",
                    "sku": "B07MUG1234",
                    "item_name": "Handmade Ceramic Mug",
                    "order_value": "29.99",
                    "request_date":
                        (today - timedelta(days=7)).isoformat(),
                    "label_cost": "7.33",
                    "return_reason": "Item arrived damaged",
                    "status": "awaiting_label"}),
                ar.normalize_rma({
                    "order_id": "113-4455667-9988776",
                    "sku": "B09CABLE99",
                    "item_name": "USB-C Cable 2m",
                    "order_value": "12.50",
                    "request_date":
                        (today - timedelta(days=10)).isoformat(),
                    "received_date":
                        (today - timedelta(days=6)).isoformat(),
                    "label_cost": "7.33",
                    "return_reason": "Wrong item sent",
                    "status": "item_received"}),
            ]
            self._refresh_fbm()
            self.status.config(
                text="Demo: 2 returns overdue — act today or Amazon "
                     "may refund the buyer and debit your account.")
        elif mode == "pro":
            self.pro = True
            self.pro_label.config(text="PRO version — unlocked")
            self.reason_btn.config(state="normal")
            self.due_btn.config(state="normal")
            self.rmas = [
                ar.normalize_rma({
                    "order_id": "111-2223334-5556667",
                    "sku": "B08STICKER01",
                    "item_name": "Vinyl Sticker Pack",
                    "order_value": "2.98",
                    "request_date":
                        (today - timedelta(days=9)).isoformat(),
                    "label_cost": "7.33",
                    "return_reason": "Changed mind",
                    "status": "awaiting_label"}),
                ar.normalize_rma({
                    "order_id": "112-7654321-0099887",
                    "sku": "B07MUG1234",
                    "item_name": "Handmade Ceramic Mug",
                    "order_value": "29.99",
                    "request_date":
                        (today - timedelta(days=7)).isoformat(),
                    "label_cost": "7.33",
                    "return_reason": "Item arrived damaged",
                    "status": "awaiting_label"}),
                ar.normalize_rma({
                    "order_id": "113-4455667-9988776",
                    "sku": "B09CABLE99",
                    "item_name": "USB-C Cable 2m",
                    "order_value": "12.50",
                    "request_date":
                        (today - timedelta(days=10)).isoformat(),
                    "received_date":
                        (today - timedelta(days=6)).isoformat(),
                    "label_cost": "7.33",
                    "return_reason": "Wrong item sent",
                    "status": "item_received"}),
                ar.normalize_rma({
                    "order_id": "114-5566778-1122334",
                    "sku": "B10LAMP777",
                    "item_name": "Desk Lamp",
                    "order_value": "45.00",
                    "request_date":
                        (today - timedelta(days=2)).isoformat(),
                    "label_cost": "7.33",
                    "return_reason": "Defective",
                    "status": "awaiting_label"}),
                ar.normalize_rma({
                    "order_id": "115-6677889-2233445",
                    "sku": "B07MUG1234",
                    "item_name": "Handmade Ceramic Mug",
                    "order_value": "29.99",
                    "request_date":
                        (today - timedelta(days=5)).isoformat(),
                    "label_cost": "7.33",
                    "return_reason": "Item arrived damaged",
                    "status": "awaiting_label"}),
                ar.normalize_rma({
                    "order_id": "116-7788990-3344556",
                    "sku": "B11TOWEL22",
                    "item_name": "Kitchen Towel Set",
                    "order_value": "18.99",
                    "request_date":
                        (today - timedelta(days=3)).isoformat(),
                    "label_cost": "7.33",
                    "return_reason": "Changed mind",
                    "status": "awaiting_label"}),
                ar.normalize_rma({
                    "order_id": "117-8899001-4455667",
                    "sku": "B12PLANT55",
                    "item_name": "Potted Plant",
                    "order_value": "24.00",
                    "request_date":
                        (today - timedelta(days=12)).isoformat(),
                    "received_date":
                        (today - timedelta(days=2)).isoformat(),
                    "label_cost": "7.33",
                    "return_reason": "Arrived damaged",
                    "status": "refunded"}),
            ]
            self._refresh_fbm()
            self.status.config(
                text="Pro: 7 open returns tracked (Free stops at "
                     "5) — reason report and due-soon export "
                     "unlocked.")
        self.update_idletasks()


def main():
    demo = None
    if len(sys.argv) > 2 and sys.argv[1] == "--screenshot":
        demo = sys.argv[2]
    app = App(demo=demo)
    app.mainloop()


if __name__ == "__main__":
    main()
