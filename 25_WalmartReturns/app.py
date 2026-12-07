#!/usr/bin/env python3
"""Returns Watcher for Walmart — desktop GUI (v1.0).

tkinter app, Free/Pro gating, offline, no account.
Free: 1 store, 10 SKUs tracked.
Pro ($19.99 one-time, offline licence key): unlimited SKUs,
multiple stores, action-list CSV + action-report exports.
Licence key format: WALRET- + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): WALRET-00000000.

RULES (Walmart, announced 06/11/2026, enforced from 01/2027):
  - Return Rate is enforced per ITEM: an item with a high rate
    of seller-responsible returns can be warned about or
    temporarily removed even when the account's overall rate
    still meets the standard.
  - Account-level standards (unchanged): at most 6% for new
    items, 9% for resold items, measured over a rolling 60-day
    window.
  - Walmart has NOT published an item-level threshold, an exact
    start date inside January 2027, or a minimum sample size.
    The app NEVER shows a "safe threshold" and NEVER promises
    an item is safe. Flags use the 6%/9% account-level
    standards as a REFERENCE only, and say so on every flag.

DATA SOURCE: no Seller Center account was available while
building this app, so the Returns/Orders report column names
could NOT be verified. Import files by hand from Seller
Center; the importer maps common header variants and reports
missing columns instead of guessing. A rate needs units sold:
import the Orders report or type units sold per SKU by hand.
Without sales data the rate is UNKNOWN, never guessed.

Demo / screenshot mode:
    python3 app.py --screenshot <output-path> <mode>
    mode is good | bad | pro. The app opens the demo, takes
    its own screenshot with mss, saves it, and exits.
"""

import os
import sys
import tkinter as tk
from datetime import date, timedelta
from tkinter import filedialog, messagebox, ttk

import returns_watch as rw
from returns_watch import (classify_reason, compute_sku_stats,
                           flag_text, load_data, read_orders_csv,
                           read_returns_csv, render_action_report,
                           save_data, suggestion_for, validate_key,
                           write_action_csv)

APP_TITLE = "Returns Watcher for Walmart"
APP_VERSION = "1.0.0"
KEY_PREFIX = "WALRET-"
DATA_FILE = "returns_data.json"

FOOTER = ("Walmart has NOT published an item-level return-rate "
          "threshold — flags use the 6% (new) / 9% (resold) "
          "account-level standards as a REFERENCE only, and the "
          "app never promises an item is safe from removal. "
          "Rates need an Orders report or hand-entered units "
          "sold; without sales data the rate is unknown, never "
          "guessed. Import files by hand from Seller Center — "
          "the app never downloads data from Walmart and never "
          "predicts whether Walmart will remove a listing.")


def resource_path(name):
    """Find a bundled file: next to the script, the exe, or cwd."""
    here = os.path.dirname(os.path.abspath(__file__))
    for base in (here, os.getcwd(), getattr(sys, "_MEIPASS", here)):
        path = os.path.join(base, name)
        if os.path.exists(path):
            return path
    return os.path.join(here, name)


def shorten(text, limit=62):
    """Shorten a table cell at a word boundary; full text lives
    in the detail line under the table."""
    text = str(text or "")
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return (cut or text[:limit]) + " …"


def fmt_rate(rate):
    return f"{rate:.2%}" if rate is not None else "unknown"


def fmt_trend(stat):
    if stat["rate_recent"] is None or stat["rate_prior"] is None:
        return "—"
    arrow = "▲" if stat["rising"] else "→"
    return (f"{stat['rate_prior']:.1%} {arrow} "
            f"{stat['rate_recent']:.1%}")


class App(tk.Tk):
    def __init__(self, demo=None):
        super().__init__()
        self.title(f"{APP_TITLE} v{APP_VERSION}")
        self.geometry("1280x800")
        self.pro = False
        data = load_data(resource_path(DATA_FILE))
        self.returns = data["returns"]
        self.sales = data["sales"]
        self.manual_sold = data["manual_sold"]
        self.conditions = data["conditions"]
        self.stores = data["stores"]
        self.store = data["store"]
        self.stats = []
        self._build_ui()
        self._refresh()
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
        self.main_tab = ttk.Frame(self.tabs, padding=8)
        self.action_tab = ttk.Frame(self.tabs, padding=8)
        self.tabs.add(self.main_tab, text="SKU Return Rates")
        self.tabs.add(self.action_tab, text="Action List")
        self._build_main_tab()
        self._build_action_tab()

        keybar = ttk.Frame(self, padding=(10, 0, 10, 5))
        keybar.pack(fill="x")
        ttk.Label(keybar, text="Licence key:").pack(side="left")
        self.key_entry = ttk.Entry(keybar, width=24)
        self.key_entry.pack(side="left", padx=4)
        ttk.Button(keybar, text="Activate Pro",
                   command=self.activate).pack(side="left", padx=2)
        ttk.Label(keybar, text="Pro $19.99 one-time — unlimited "
                  "SKUs, multiple stores, action-list + report "
                  "exports.").pack(side="left", padx=8)

        self.status = ttk.Label(self, text="Import a Returns "
                                "report CSV to begin.",
                                padding=(10, 0, 10, 4))
        self.status.pack(fill="x")
        footer = ttk.Label(self, text=FOOTER, wraplength=1260,
                           font=("Segoe UI", 9), foreground="#555555",
                           padding=(10, 0, 10, 8))
        footer.pack(fill="x")

    # ------------------------------------------------------------------
    def _build_main_tab(self):
        bar = ttk.Frame(self.main_tab)
        bar.pack(fill="x", pady=(0, 3))
        bar2 = ttk.Frame(self.main_tab)
        bar2.pack(fill="x", pady=(0, 6))
        ttk.Label(bar, text="Store:").pack(side="left")
        self.store_var = tk.StringVar(value=self.store)
        self.store_combo = ttk.Combobox(
            bar, textvariable=self.store_var, values=self.stores,
            width=18, state="readonly")
        self.store_combo.pack(side="left", padx=4)
        self.store_combo.bind("<<ComboboxSelected>>",
                              lambda _e: self.switch_store())
        ttk.Button(bar, text="Import Returns CSV",
                   command=lambda: self.import_csv(
                       "returns")).pack(side="left", padx=2)
        ttk.Button(bar, text="Import Orders CSV",
                   command=lambda: self.import_csv(
                       "orders")).pack(side="left", padx=2)
        ttk.Button(bar, text="Load samples",
                   command=self.load_samples).pack(side="left",
                                                  padx=2)
        self.csv_btn = ttk.Button(
            bar2, text="Export action list CSV (Pro)",
            command=self.export_action_csv, state="disabled")
        self.csv_btn.pack(side="left", padx=2)
        self.txt_btn = ttk.Button(
            bar2, text="Export action report TXT (Pro)",
            command=self.export_action_txt, state="disabled")
        self.txt_btn.pack(side="left", padx=2)

        form = ttk.LabelFrame(self.main_tab,
                              text="Units sold by hand (when no "
                              "Orders report covers a SKU)",
                              padding=8)
        form.pack(fill="x", pady=(0, 6))
        ttk.Label(form, text="SKU:").grid(row=0, column=0,
                                          sticky="e")
        self.sku_entry = ttk.Entry(form, width=20)
        self.sku_entry.grid(row=0, column=1, padx=4)
        ttk.Label(form, text="Units sold (60 days):").grid(
            row=0, column=2, sticky="e")
        self.units_entry = ttk.Entry(form, width=10)
        self.units_entry.grid(row=0, column=3, padx=4)
        ttk.Label(form, text="Condition:").grid(row=0, column=4,
                                                sticky="e")
        self.cond_var = tk.StringVar(value="new")
        ttk.Combobox(form, textvariable=self.cond_var,
                     values=["new", "resold"], width=8,
                     state="readonly").grid(row=0, column=5,
                                            padx=4)
        ttk.Button(form, text="Set units sold",
                   command=self.set_manual_sold).grid(
            row=0, column=6, padx=6)

        ttk.Label(self.main_tab,
                  text="Seller-fault return rate per SKU — last 60 "
                  "days. Flags use the 6% / 9% account-level "
                  "standards as a reference only.",
                  font=("Segoe UI", 11, "bold")).pack(anchor="w")
        cols = ("sku", "item", "cond", "sold", "ret", "seller",
                "rate", "trend", "flag", "topreason")
        self.tree = ttk.Treeview(self.main_tab, columns=cols,
                                 show="headings", height=13)
        headings = (("sku", "SKU"), ("item", "Item"),
                    ("cond", "Cond."), ("sold", "Sold"),
                    ("ret", "Ret."), ("seller", "Seller-fault"),
                    ("rate", "Rate"), ("trend", "Trend 30d"),
                    ("flag", "Flag"), ("topreason", "Top reason"))
        widths = {"sku": 105, "item": 165, "cond": 55, "sold": 55,
                  "ret": 50, "seller": 75, "rate": 70,
                  "trend": 105, "flag": 92, "topreason": 243}
        for col, text in headings:
            self.tree.heading(col, text=text)
            self.tree.column(col, width=widths[col], stretch=False)
        self.tree.pack(fill="x")
        self.tree.tag_configure("RED", foreground="#b00020")
        self.tree.tag_configure("YELLOW", foreground="#9a6b00")
        self.tree.tag_configure("UNKNOWN", foreground="#555555")
        self.tree.bind("<<TreeviewSelect>>",
                       lambda _e: self._show_detail())
        self.detail = ttk.Label(
            self.main_tab,
            text="Select a SKU to see its full detail.",
            font=("Segoe UI", 10), wraplength=1020,
            padding=(0, 6))
        self.detail.pack(anchor="w")
        self.summary = ttk.Label(self.main_tab, text="", font=(
            "Segoe UI", 10), padding=(0, 2))
        self.summary.pack(anchor="w")

    def _build_action_tab(self):
        ttk.Label(self.action_tab,
                  text="Flagged SKUs — what to fix first. "
                  "Suggestions are generic operational guidance, "
                  "not Walmart's decisions.",
                  font=("Segoe UI", 11, "bold")).pack(anchor="w")
        cols = ("sku", "flag", "rate", "topreason", "fix")
        self.action_tree = ttk.Treeview(self.action_tab,
                                        columns=cols, show="headings",
                                        height=16)
        headings = (("sku", "SKU"), ("flag", "Flag"),
                    ("rate", "Rate"),
                    ("topreason", "Top reason"),
                    ("fix", "Suggested fix"))
        widths = {"sku": 105, "flag": 92, "rate": 70,
                  "topreason": 280, "fix": 468}
        for col, text in headings:
            self.action_tree.heading(col, text=text)
            self.action_tree.column(col, width=widths[col],
                                    stretch=False)
        self.action_tree.pack(fill="x", pady=(6, 0))
        self.action_tree.tag_configure("RED", foreground="#b00020")
        self.action_tree.tag_configure("YELLOW",
                                       foreground="#9a6b00")
        self.action_summary = ttk.Label(self.action_tab, text="",
                                        font=("Segoe UI", 10),
                                        padding=(0, 6))
        self.action_summary.pack(anchor="w")

    # ------------------------------------------------------------------
    def _save(self):
        save_data(resource_path(DATA_FILE), {
            "returns": self.returns, "sales": self.sales,
            "manual_sold": self.manual_sold,
            "conditions": self.conditions,
            "stores": self.stores, "store": self.store})

    def _store_rows(self, rows):
        return [r for r in rows
                if r.get("store", "Default store") == self.store]

    def _shown_stats(self):
        if self.pro:
            return self.stats
        return self.stats[:rw.FREE_SKU_LIMIT]

    def switch_store(self):
        self.store = self.store_var.get()
        self._save()
        self._refresh()
        self.status.config(text=f"Store: {self.store}.")

    def set_manual_sold(self):
        sku = self.sku_entry.get().strip()
        if not sku:
            messagebox.showinfo("Nothing entered",
                                "Type a SKU first.")
            return
        try:
            units = rw.parse_int(self.units_entry.get(), "units")
        except ValueError as exc:
            messagebox.showerror("Invalid units", str(exc))
            return
        self.manual_sold[sku] = units
        self.conditions[sku] = self.cond_var.get()
        self._save()
        self._refresh()
        self.status.config(
            text=f"Units sold set: {sku} = {units} "
                 f"({self.cond_var.get()}).")

    def import_csv(self, kind):
        path = filedialog.askopenfilename(
            title=f"Open {kind} CSV",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")])
        if not path:
            return
        try:
            if kind == "returns":
                rows, errors, missing = read_returns_csv(path)
            else:
                rows, errors, missing = read_orders_csv(path)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Cannot read CSV", str(exc))
            return
        if missing:
            messagebox.showerror(
                "Missing columns",
                "This file has no column for: "
                + ", ".join(missing) + ".\nThe file was not "
                "imported — check it is the right Walmart "
                "report export.")
            return
        store = self.store
        if kind == "returns":
            for row in rows:
                row["store"] = store
            self.returns = [r for r in self.returns
                            if r.get("store", "Default store")
                            != store] + rows
            for row in rows:
                if row.get("condition") in rw.CONDITIONS:
                    self.conditions[row["sku"]] = row["condition"]
        else:
            for row in rows:
                row["store"] = store
            self.sales = [r for r in self.sales
                          if r.get("store", "Default store")
                          != store] + rows
        self._save()
        self._refresh()
        note = ""
        if errors:
            note = (f" {len(errors)} row(s) could not be read "
                    f"(first: line {errors[0][0]}).")
        self.status.config(
            text=f"Imported {kind}: {len(rows)} row(s).{note}")

    def load_samples(self):
        ok = True
        for kind, name, reader in (
                ("returns", "sample_returns.csv",
                 read_returns_csv),
                ("orders", "sample_orders.csv",
                 read_orders_csv)):
            path = resource_path(os.path.join("samples", name))
            if not os.path.exists(path):
                ok = False
                continue
            rows, _errors, _missing = reader(path)
            store = self.store
            for row in rows:
                row["store"] = store
            if kind == "returns":
                self.returns = [r for r in self.returns
                                if r.get("store", "Default store")
                                != store] + rows
                for row in rows:
                    if row.get("condition") in rw.CONDITIONS:
                        self.conditions[row["sku"]] = \
                            row["condition"]
            else:
                self.sales = [r for r in self.sales
                              if r.get("store", "Default store")
                              != store] + rows
        self._save()
        self._refresh()
        self.status.config(
            text="Loaded samples." if ok else
            "Some samples are missing.")

    def export_action_csv(self):
        if not self.pro:
            return
        path = filedialog.asksaveasfilename(
            title="Save action list",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile="walmart_action_list.csv")
        if not path:
            return
        write_action_csv(path, self.stats)
        self.status.config(
            text=f"Saved action list: {len(self.stats)} SKU(s).")

    def export_action_txt(self):
        if not self.pro:
            return
        report = render_action_report(self.stats, date.today())
        path = filedialog.asksaveasfilename(
            title="Save action report",
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt")],
            initialfile="walmart_action_report.txt")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(report)
        self.status.config(text=f"Saved action report: {path}")

    # ------------------------------------------------------------------
    def _refresh(self):
        today = date.today()
        self.stats = compute_sku_stats(
            self._store_rows(self.returns),
            self._store_rows(self.sales), today,
            manual_sold=self.manual_sold,
            condition_overrides=self.conditions)
        for item in self.tree.get_children():
            self.tree.delete(item)
        shown = self._shown_stats()
        hidden = len(self.stats) - len(shown)
        for stat in shown:
            tag = ()
            if stat["flag"] in ("RED", "YELLOW", "UNKNOWN"):
                tag = (stat["flag"],)
            self.tree.insert("", "end", values=(
                stat["sku"], shorten(stat["item_name"] or "—", 22),
                rw.CONDITION_LABELS[stat["condition"]],
                stat["sold"] if stat["sold"] is not None else "—",
                stat["returns_total"], stat["returns_seller"],
                fmt_rate(stat["rate_seller"]),
                fmt_trend(stat), stat["flag"],
                shorten(stat["top_reason"] or "—", 40)), tags=tag)
        reds = sum(1 for s in self.stats if s["flag"] == "RED")
        yellows = sum(1 for s in self.stats
                      if s["flag"] == "YELLOW")
        unknowns = sum(1 for s in self.stats
                       if s["flag"] == "UNKNOWN")
        text = (f"{len(self.stats)} SKU(s) tracked · {reds} red · "
                f"{yellows} yellow · {unknowns} rate unknown.")
        if hidden:
            text += (f" Free shows {rw.FREE_SKU_LIMIT} SKUs; "
                     f"{hidden} more hidden — Pro shows all.")
        if not self.pro:
            text += (f" Free: 1 store, {rw.FREE_SKU_LIMIT} SKUs; "
                     "Pro is unlimited.")
        self.summary.config(text=text)
        self._show_detail()
        self._refresh_actions()

    def _refresh_actions(self):
        for item in self.action_tree.get_children():
            self.action_tree.delete(item)
        flagged = [s for s in self.stats
                   if s["flag"] in ("RED", "YELLOW")]
        for stat in flagged:
            self.action_tree.insert("", "end", values=(
                stat["sku"], stat["flag"],
                fmt_rate(stat["rate_seller"]),
                shorten(stat["top_reason"] or "—", 40),
                shorten(suggestion_for(stat["top_reason"]), 62)),
                tags=(stat["flag"],))
        if flagged:
            self.action_summary.config(
                text=f"{len(flagged)} SKU(s) need attention — "
                     "fix the top reason first. Suggestions are "
                     "generic guidance, not Walmart's decisions.")
        else:
            self.action_summary.config(
                text="No SKU is flagged right now.")

    def _show_detail(self):
        selected = self.tree.selection()
        shown = self._shown_stats()
        if not selected:
            if shown:
                worst = next((s for s in shown
                              if s["flag"] == "RED"), None) \
                    or next((s for s in shown
                             if s["flag"] == "YELLOW"), None) \
                    or shown[0]
                index = shown.index(worst)
                self.tree.selection_set(
                    self.tree.get_children()[index])
                selected = self.tree.selection()
            else:
                self.detail.config(
                    text="No SKUs yet — import a Returns report "
                         "CSV, or load the samples.")
                return
        index = self.tree.index(selected[0])
        if index >= len(shown):
            return
        stat = shown[index]
        parts = [f"SKU {stat['sku']}"]
        if stat["item_name"]:
            parts.append(stat["item_name"])
        parts.append(
            f"condition: {rw.CONDITION_LABELS[stat['condition']]}")
        sold_text = (str(stat["sold"])
                     if stat["sold"] is not None
                     else "unknown — import the Orders report or "
                     "enter units sold")
        parts.append(f"sold: {sold_text}")
        parts.append(f"returns: {stat['returns_total']} total, "
                     f"{stat['returns_seller']} seller-fault, "
                     f"{stat['returns_buyer']} buyer, "
                     f"{stat['returns_other']} other, "
                     f"{stat['returns_unclassified']} unclassified")
        parts.append(f"seller-fault rate: "
                     f"{fmt_rate(stat['rate_seller'])}")
        if stat["rate_recent"] is not None:
            parts.append(f"trend: {stat['rate_prior']:.2%} → "
                         f"{stat['rate_recent']:.2%} (last 30 days "
                         f"vs prior 30 days)")
        parts.append(flag_text(stat))
        if stat["top_reason"]:
            parts.append(f"top reason: {stat['top_reason']} "
                         f"(x{stat['top_reason_count']}) — "
                         f"{suggestion_for(stat['top_reason'])}")
        self.detail.config(text=" · ".join(parts))

    # ------------------------------------------------------------------
    def activate(self):
        key = self.key_entry.get()
        if validate_key(key):
            self.pro = True
            self.pro_label.config(text="PRO version — unlocked")
            self.csv_btn.config(state="normal")
            self.txt_btn.config(state="normal")
            self._refresh()
            self.status.config(
                text="Pro unlocked. Unlimited SKUs, multiple "
                     "stores, action-list + report exports.")
        else:
            messagebox.showerror("Invalid key",
                                 "That licence key is not valid.")

    # ------------------------------------------------------------------
    def _demo_rows(self, specs):
        """Build synthetic returns + sales rows from specs.
        Each spec: sku, item, condition, sold_recent, sold_prior,
        seller_recent, seller_prior, buyer_recent, buyer_prior,
        reason. Dates are relative to today."""
        today = date.today()
        returns = []
        sales = []
        order_no = 7000000
        for spec in specs:
            sku = spec["sku"]
            for half, day, sold_qty, seller_qty, buyer_qty in (
                    ("recent", today - timedelta(days=5),
                     spec.get("sold_recent", 0),
                     spec.get("seller_recent", 0),
                     spec.get("buyer_recent", 0)),
                    ("prior", today - timedelta(days=40),
                     spec.get("sold_prior", 0),
                     spec.get("seller_prior", 0),
                     spec.get("buyer_prior", 0))):
                if sold_qty:
                    sales.append({
                        "order_id": f"W{order_no}",
                        "order_date": day, "sku": sku,
                        "item_name": spec["item"],
                        "quantity": sold_qty,
                        "store": "Default store"})
                    order_no += 1
                for i in range(seller_qty):
                    returns.append({
                        "order_id": f"W{order_no}",
                        "return_date": day, "sku": sku,
                        "item_name": spec["item"],
                        "quantity": 1, "amount": None,
                        "reason": spec.get("reason", "Defective"),
                        "condition": spec.get("condition", "new"),
                        "fault": "seller",
                        "store": "Default store"})
                    order_no += 1
                for i in range(buyer_qty):
                    returns.append({
                        "order_id": f"W{order_no}",
                        "return_date": day, "sku": sku,
                        "item_name": spec["item"],
                        "quantity": 1, "amount": None,
                        "reason": "Changed mind",
                        "condition": spec.get("condition", "new"),
                        "fault": "buyer",
                        "store": "Default store"})
                    order_no += 1
        return returns, sales

    def _demo(self, mode):
        if mode == "good":
            returns, sales = self._demo_rows([
                {"sku": "WM1001", "item": "Ceramic Plant Pot",
                 "sold_recent": 110, "sold_prior": 90,
                 "seller_recent": 2, "seller_prior": 2,
                 "buyer_recent": 1, "buyer_prior": 1,
                 "reason": "Item arrived damaged"},
                {"sku": "WM1002", "item": "Cotton Throw Blanket",
                 "sold_recent": 65, "sold_prior": 55,
                 "seller_recent": 1, "seller_prior": 1,
                 "reason": "Wrong item sent"},
                {"sku": "WM1003", "item": "LED Desk Lamp",
                 "sold_recent": 45, "sold_prior": 35,
                 "seller_recent": 0, "seller_prior": 0,
                 "buyer_recent": 2, "buyer_prior": 1,
                 "reason": "Changed mind"},
            ])
            self.returns, self.sales = returns, sales
            self._refresh()
            self.status.config(
                text="Demo: all SKUs within the reference — "
                     "no flags.")
        elif mode == "bad":
            returns, sales = self._demo_rows([
                {"sku": "WM2001", "item": "Glass Vase Set",
                 "sold_recent": 50, "sold_prior": 50,
                 "seller_recent": 5, "seller_prior": 4,
                 "reason": "Item arrived damaged"},
                {"sku": "WM2002", "item": "Bluetooth Speaker",
                 "sold_recent": 30, "sold_prior": 30,
                 "seller_recent": 2, "seller_prior": 0,
                 "reason": "Defective"},
                {"sku": "WM2003", "item": "Yoga Mat Pro",
                 "sold_recent": 0, "sold_prior": 0,
                 "seller_recent": 2, "seller_prior": 1,
                 "reason": "Wrong item sent"},
            ])
            self.returns, self.sales = returns, sales
            self._refresh()
            self.status.config(
                text="Demo: 1 red, 1 yellow, 1 rate unknown — "
                     "act on the red SKU first.")
        elif mode == "pro":
            self.pro = True
            self.pro_label.config(text="PRO version — unlocked")
            self.csv_btn.config(state="normal")
            self.txt_btn.config(state="normal")
            specs = [
                {"sku": "WM2001", "item": "Glass Vase Set",
                 "sold_recent": 50, "sold_prior": 50,
                 "seller_recent": 5, "seller_prior": 4,
                 "reason": "Item arrived damaged"},
                {"sku": "WM2002", "item": "Bluetooth Speaker",
                 "sold_recent": 30, "sold_prior": 30,
                 "seller_recent": 2, "seller_prior": 0,
                 "reason": "Defective"},
                {"sku": "WM2003", "item": "Yoga Mat Pro",
                 "sold_recent": 0, "sold_prior": 0,
                 "seller_recent": 2, "seller_prior": 1,
                 "reason": "Wrong item sent"},
                {"sku": "WM2004", "item": "Stainless Bottle",
                 "sold_recent": 80, "sold_prior": 70,
                 "seller_recent": 1, "seller_prior": 1,
                 "reason": "Not as described"},
                {"sku": "WM2005", "item": "Wool Scarf",
                 "sold_recent": 40, "sold_prior": 40,
                 "seller_recent": 0, "seller_prior": 0,
                 "buyer_recent": 1, "buyer_prior": 1,
                 "reason": "Changed mind"},
                {"sku": "WM2006", "item": "Phone Stand",
                 "sold_recent": 25, "sold_prior": 25,
                 "seller_recent": 3, "seller_prior": 1,
                 "reason": "Missing parts"},
                {"sku": "WM2007", "item": "Cutting Board",
                 "sold_recent": 60, "sold_prior": 60,
                 "seller_recent": 1, "seller_prior": 0,
                 "reason": "Wrong item sent"},
                {"sku": "WM2008", "item": "Garden Hose 15m",
                 "sold_recent": 35, "sold_prior": 35,
                 "seller_recent": 0, "seller_prior": 0,
                 "reason": "Changed mind"},
                {"sku": "WM2009", "item": "Bath Towel Set",
                 "sold_recent": 90, "sold_prior": 80,
                 "seller_recent": 2, "seller_prior": 2,
                 "reason": "Item arrived damaged"},
                {"sku": "WM2010", "item": "Storage Box L",
                 "sold_recent": 55, "sold_prior": 45,
                 "seller_recent": 1, "seller_prior": 1,
                 "reason": "Defective"},
                {"sku": "WM2011", "item": "Wall Clock",
                 "sold_recent": 20, "sold_prior": 20,
                 "seller_recent": 0, "seller_prior": 0,
                 "reason": "Changed mind"},
                {"sku": "WM2012", "item": "Pet Food Bowl",
                 "sold_recent": 70, "sold_prior": 60,
                 "seller_recent": 4, "seller_prior": 3,
                 "reason": "Item arrived damaged"},
            ]
            returns, sales = self._demo_rows(specs)
            self.returns, self.sales = returns, sales
            self._refresh()
            self.status.config(
                text="Pro: 12 SKUs tracked (Free stops at 10) — "
                     "action-list and report exports unlocked.")
        self.update_idletasks()


def main():
    out_path = None
    demo = None
    if len(sys.argv) > 3 and sys.argv[1] == "--screenshot":
        out_path = sys.argv[2]
        demo = sys.argv[3]
    elif len(sys.argv) > 2 and sys.argv[1] == "--screenshot":
        demo = sys.argv[2]
    app = App(demo=demo)
    if out_path:
        def snap():
            try:
                import mss
                with mss.mss() as s:
                    s.shot(mon=1, output=out_path)
                print("wrote", out_path)
            except Exception as exc:  # noqa: BLE001
                print(f"screenshot failed: {exc}",
                      file=sys.stderr)
                app.destroy()
                sys.exit(2)
            app.destroy()
        app.after(1500, snap)
    app.mainloop()


if __name__ == "__main__":
    main()
