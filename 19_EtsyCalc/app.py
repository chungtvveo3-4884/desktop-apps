#!/usr/bin/env python3
"""Etsy Shop Profit Calculator — desktop GUI (v1.0).

tkinter app, Free/Pro gating, offline, no account.
Free: calculate one item at a time (all Etsy fee lines, net profit,
margin, breakeven price, suggested price) + export.
Pro ($7.99 one-time, offline licence key): save/load named
scenarios, compare 3 prices side by side, batch CSV import/export.
Licence key format: ETSYCALC- + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): ETSYCALC-00000000.

Fee table (US, in force in 2026): listing $0.20, transaction 6.5%
of price + shipping charged, payment processing 3% + $0.25,
Offsite Ads 12% or 15% of price + shipping charged (ad orders
only). See etsy_calc.py. The app states in its footer that fees
vary by country and change over time.

Demo mode for Store screenshots:
    python3 app.py --screenshot good|bad|pro
"""

import os
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

import etsy_calc
from etsy_calc import (batch_calculate, calculate, compare_prices,
                       normalize_inputs, parse_sample, read_batch_csv,
                       render_result, render_sample, validate_key,
                       write_batch_csv, load_scenarios, save_scenarios)

APP_TITLE = "Etsy Shop Profit Calculator"
APP_VERSION = "1.0.0"
KEY_PREFIX = "ETSYCALC-"
SCENARIOS_FILE = "scenarios.json"

FOOTER = ("US fee table only: listing $0.20, transaction 6.5%, "
          "processing 3% + $0.25, Offsite Ads 12%/15%. Etsy fees "
          "vary by country and change over time — check Etsy before "
          "pricing for real. No income tax, no Etsy Ads, no shop "
          "data import (enter numbers by hand).")


def resource_path(name):
    """Find a bundled file: next to the script, the exe, or cwd."""
    here = os.path.dirname(os.path.abspath(__file__))
    for base in (here, os.getcwd(), getattr(sys, "_MEIPASS", here)):
        path = os.path.join(base, name)
        if os.path.exists(path):
            return path
    return os.path.join(here, name)


class App(tk.Tk):
    def __init__(self, demo=None):
        super().__init__()
        self.title(f"{APP_TITLE} v{APP_VERSION}")
        self.geometry("1280x800")
        self.pro = False
        self.inputs = etsy_calc.blank_inputs()
        self.result = None
        self._build_ui()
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

        bar = ttk.Frame(self, padding=(10, 0, 10, 5))
        bar.pack(fill="x")
        ttk.Button(bar, text="Calculate",
                   command=self.run_calc).pack(side="left", padx=2)
        ttk.Button(bar, text="Load sample (good)",
                   command=lambda: self.load_sample("sample_good.txt")
                   ).pack(side="left", padx=2)
        ttk.Button(bar, text="Load sample (bad)",
                   command=lambda: self.load_sample("sample_bad.txt")
                   ).pack(side="left", padx=2)
        self.save_scen_btn = ttk.Button(bar, text="Save scenario (Pro)",
                                        command=self.save_scenario,
                                        state="disabled")
        self.save_scen_btn.pack(side="left", padx=2)
        self.load_scen_btn = ttk.Button(bar, text="Scenarios (Pro)",
                                        command=self.load_scenario,
                                        state="disabled")
        self.load_scen_btn.pack(side="left", padx=2)
        self.batch_btn = ttk.Button(bar, text="Batch CSV (Pro)",
                                    command=self.run_batch,
                                    state="disabled")
        self.batch_btn.pack(side="left", padx=2)
        ttk.Button(bar, text="Export result",
                   command=self.export_result).pack(side="left", padx=2)

        main = ttk.Frame(self, padding=(10, 0, 10, 5))
        main.pack(fill="x")

        form = ttk.LabelFrame(main, text="Item", padding=8)
        form.pack(side="left", fill="y", padx=(0, 8))
        fields = [
            ("item_name", "Item name:", 30),
            ("price", "Sale price ($):", 14),
            ("shipping_charged", "Shipping charged ($):", 14),
            ("materials", "Materials ($):", 14),
            ("labor_hours", "Labor hours:", 14),
            ("labor_rate", "Labor rate ($/hour):", 14),
            ("shipping_cost", "Actual shipping ($):", 14),
            ("target_margin", "Target margin (%):", 14),
        ]
        self.entries = {}
        for row, (key, label, width) in enumerate(fields):
            ttk.Label(form, text=label).grid(row=row, column=0,
                                             sticky="e", pady=2)
            entry = ttk.Entry(form, width=width)
            entry.grid(row=row, column=1, sticky="w", padx=4, pady=2)
            self.entries[key] = entry
        self.entries["target_margin"].insert(0, "40")
        self.ads_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(form, text="Order came from an Offsite Ad",
                        variable=self.ads_var).grid(
            row=len(fields), column=0, columnspan=2, sticky="w", pady=2)
        ttk.Label(form, text="Offsite Ads rate:").grid(
            row=len(fields) + 1, column=0, sticky="e", pady=2)
        self.ads_rate = ttk.Combobox(form, values=["12", "15"],
                                     width=11, state="readonly")
        self.ads_rate.set("12")
        self.ads_rate.grid(row=len(fields) + 1, column=1, sticky="w",
                           padx=4, pady=2)
        ttk.Label(form, text="12% under $10,000/year;\n15% above.",
                  font=("Segoe UI", 9)).grid(
            row=len(fields) + 2, column=0, columnspan=2, sticky="w")

        right = ttk.Frame(main)
        right.pack(side="left", fill="both", expand=True)
        ttk.Label(right, text="Fee breakdown",
                  font=("Segoe UI", 11, "bold")).pack(anchor="w")
        cols = ("line", "amount")
        self.tree = ttk.Treeview(right, columns=cols, show="headings",
                                 height=13)
        self.tree.heading("line", text="Line")
        self.tree.heading("amount", text="Amount")
        self.tree.column("line", width=430)
        self.tree.column("amount", width=130)
        self.tree.pack(fill="x")
        self.tree.tag_configure("LOSS", foreground="#b00020")
        self.tree.tag_configure("GOOD", foreground="#0a6b2e")
        self.summary = ttk.Label(right, text="Enter the numbers, "
                                 "then press Calculate.",
                                 font=("Segoe UI", 11), padding=(0, 6))
        self.summary.pack(anchor="w")

        self.compare_frame = ttk.LabelFrame(
            right, text="Compare 3 prices (Pro)", padding=6)
        self.compare_note = ttk.Label(
            right, text="Pro unlocks comparing 3 prices side by side.",
            font=("Segoe UI", 10))
        self.compare_note.pack(anchor="w")
        ccols = ("price", "net", "margin")
        self.compare_tree = ttk.Treeview(self.compare_frame,
                                         columns=ccols, show="headings",
                                         height=3)
        for col, text in (("price", "Sale price"),
                          ("net", "Net profit"), ("margin", "Margin")):
            self.compare_tree.heading(col, text=text)
            self.compare_tree.column(col, width=180)
        self.compare_tree.pack(fill="x")

        keybar = ttk.Frame(self, padding=(10, 0, 10, 5))
        keybar.pack(fill="x")
        ttk.Label(keybar, text="Licence key:").pack(side="left")
        self.key_entry = ttk.Entry(keybar, width=24)
        self.key_entry.pack(side="left", padx=4)
        ttk.Button(keybar, text="Activate Pro",
                   command=self.activate).pack(side="left", padx=2)
        ttk.Label(keybar, text="Pro $7.99 one-time — scenarios, "
                  "3-price compare, batch CSV.").pack(side="left",
                                                       padx=8)

        self.status = ttk.Label(self, text="Enter the numbers, load "
                                "a sample, or press Calculate.",
                                padding=(10, 0, 10, 4))
        self.status.pack(fill="x")
        footer = ttk.Label(self, text=FOOTER, wraplength=1260,
                           font=("Segoe UI", 9), foreground="#555555",
                           padding=(10, 0, 10, 8))
        footer.pack(fill="x")

    # ------------------------------------------------------------------
    def _read_form(self):
        ads = "none"
        if self.ads_var.get():
            ads = self.ads_rate.get()
        raw = {
            "name": self.entries["item_name"].get(),
            "price": self.entries["price"].get(),
            "shipping_charged": self.entries["shipping_charged"].get(),
            "materials": self.entries["materials"].get(),
            "labor_hours": self.entries["labor_hours"].get(),
            "labor_rate": self.entries["labor_rate"].get(),
            "shipping_cost": self.entries["shipping_cost"].get(),
            "offsite_ads": ads,
            "target_margin": self.entries["target_margin"].get(),
        }
        return normalize_inputs(raw)

    def _fill_form(self, inputs):
        self.inputs = inputs
        values = {
            "item_name": inputs["name"],
            "price": f"{inputs['price']:.2f}",
            "shipping_charged": f"{inputs['shipping_charged']:.2f}",
            "materials": f"{inputs['materials']:.2f}",
            "labor_hours": str(inputs["labor_hours"]).rstrip("0")
                           .rstrip(".") or "0",
            "labor_rate": f"{inputs['labor_rate']:.2f}",
            "shipping_cost": f"{inputs['shipping_cost']:.2f}",
            "target_margin": str(inputs["target_margin"]),
        }
        for key, value in values.items():
            entry = self.entries[key]
            entry.delete(0, "end")
            entry.insert(0, value)
        self.ads_var.set(inputs["offsite_ads"] != "none")
        if inputs["offsite_ads"] in ("12", "15"):
            self.ads_rate.set(inputs["offsite_ads"])

    def _set_inputs(self, inputs, label):
        self._fill_form(inputs)
        self.run_calc()
        self.status.config(text=f"Loaded {label}.")

    def load_sample(self, name):
        path = resource_path(os.path.join("samples", name))
        if not os.path.exists(path):
            messagebox.showerror("Missing sample",
                                 f"Sample file not found:\n{path}")
            return
        with open(path, encoding="utf-8") as fh:
            self._set_inputs(parse_sample(fh.read()), name)

    def run_calc(self, quiet=False):
        try:
            inputs = self._read_form()
        except ValueError as exc:
            if not quiet:
                messagebox.showerror("Invalid input", str(exc))
            return
        self.inputs = inputs
        self.result = calculate(inputs)
        for item in self.tree.get_children():
            self.tree.delete(item)
        result = self.result
        ads_rate = int(result["offsite_ads_rate"] * 100)
        rows = [
            ("Revenue (price + shipping charged)",
             result["revenue"], None),
            ("Listing fee ($0.20)", result["listing_fee"], None),
            ("Transaction fee (6.5%)", result["transaction_fee"], None),
            ("Payment processing (3% + $0.25)",
             result["processing_fee"], None),
        ]
        if ads_rate:
            rows.append((f"Offsite Ads fee ({ads_rate}%)",
                         result["offsite_ads_fee"], None))
        rows += [
            ("Total Etsy fees", result["total_fees"], None),
            ("Materials", etsy_calc.money(inputs["materials"]), None),
            (f"Labor ({inputs['labor_hours']} h x "
             f"${inputs['labor_rate']:.2f}/h)", result["labor_cost"],
             None),
            ("Actual shipping",
             etsy_calc.money(inputs["shipping_cost"]), None),
            ("Total costs", result["total_costs"], None),
            ("Net profit", result["net_profit"],
             "LOSS" if result["net_profit"] < 0 else "GOOD"),
        ]
        for line, amount, tag in rows:
            self.tree.insert("", "end",
                             values=(line, f"${amount:.2f}"),
                             tags=(tag,) if tag else ())
        margin = (f"{result['margin_pct']:.2f}%"
                  if result["margin_pct"] is not None else "—")
        breakeven = (f"${result['breakeven_price']:.2f}"
                     if result["breakeven_price"] is not None else "—")
        suggested = (f"${result['suggested_price']:.2f}"
                     if result["suggested_price"] is not None else "—")
        self.summary.config(
            text=f"Net profit ${result['net_profit']:.2f}  ·  "
                 f"Margin {margin}  ·  Breakeven {breakeven}  ·  "
                 f"Suggested price ({inputs['target_margin']}% margin) "
                 f"{suggested}")
        if self.pro:
            self._show_compare()
        self.status.config(text="Calculated. Fees use the US table "
                           "— verify on Etsy before pricing for real.")

    def _show_compare(self):
        for item in self.compare_tree.get_children():
            self.compare_tree.delete(item)
        base = self.inputs["price"]
        prices = [base, base * etsy_calc.Decimal("1.5"),
                  base * etsy_calc.Decimal("2")]
        for row in compare_prices(self.inputs, prices):
            margin = (f"{row['margin_pct']:.2f}%"
                      if row["margin_pct"] is not None else "—")
            self.compare_tree.insert("", "end", values=(
                f"${row['price']:.2f}", f"${row['net_profit']:.2f}",
                margin))

    def export_result(self):
        if not self.result:
            messagebox.showinfo("Nothing to export",
                                "Press Calculate first.")
            return
        path = filedialog.asksaveasfilename(
            title="Save calculation",
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt")],
            initialfile="etsy_profit.txt")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(render_result(self.inputs["name"], self.inputs,
                                   self.result))
        self.status.config(text=f"Saved calculation: {path}")

    def activate(self):
        key = self.key_entry.get()
        if validate_key(key):
            self.pro = True
            self.pro_label.config(text="PRO version — unlocked")
            self.save_scen_btn.config(state="normal")
            self.load_scen_btn.config(state="normal")
            self.batch_btn.config(state="normal")
            self.compare_note.pack_forget()
            self.compare_frame.pack(fill="x", pady=(4, 0))
            self.run_calc(quiet=True)
            self.status.config(text="Pro unlocked. Scenarios, "
                               "3-price compare and batch CSV enabled.")
        else:
            messagebox.showerror("Invalid key",
                                 "That licence key is not valid.")

    # ------------------------------------------------------------------
    def _scenarios_path(self):
        return resource_path(SCENARIOS_FILE)

    def save_scenario(self):
        if not self.pro:
            return
        try:
            inputs = self._read_form()
        except ValueError as exc:
            messagebox.showerror("Invalid input", str(exc))
            return
        name = simpledialog.askstring(
            "Save scenario", "Scenario name:",
            initialvalue=inputs["name"] or "Untitled item")
        if not name:
            return
        path = self._scenarios_path()
        scenarios = load_scenarios(path)
        scenarios = [s for s in scenarios if s["name"] != name]
        scenarios.append({"name": name, "inputs": inputs})
        save_scenarios(path, scenarios)
        self.status.config(text=f"Saved scenario: {name}")

    def load_scenario(self):
        if not self.pro:
            return
        scenarios = load_scenarios(self._scenarios_path())
        if not scenarios:
            messagebox.showinfo("No scenarios",
                                "No saved scenarios yet.")
            return
        names = "\n".join(f"{i + 1}. {s['name']}"
                          for i, s in enumerate(scenarios))
        choice = simpledialog.askstring(
            "Load scenario",
            f"Saved scenarios:\n{names}\n\nEnter the number:")
        if not choice:
            return
        try:
            index = int(choice) - 1
            picked = scenarios[index]
        except (ValueError, IndexError):
            messagebox.showerror("Invalid choice",
                                 "Enter one of the numbers listed.")
            return
        self._set_inputs(picked["inputs"],
                         f"scenario '{picked['name']}'")

    def run_batch(self):
        if not self.pro:
            return
        in_path = filedialog.askopenfilename(
            title="Open items CSV",
            filetypes=[("CSV files", "*.csv"),
                       ("All files", "*.*")])
        if not in_path:
            return
        try:
            rows = read_batch_csv(in_path)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Cannot read CSV", str(exc))
            return
        out = batch_calculate(rows)
        errors = sum(1 for row in out if row["error"])
        out_path = filedialog.asksaveasfilename(
            title="Save profit table",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile="etsy_profit_batch.csv")
        if not out_path:
            return
        write_batch_csv(out_path, out)
        self.status.config(
            text=f"Batch done: {len(out)} items, {errors} with "
                 f"errors. Saved: {out_path}")

    # ------------------------------------------------------------------
    def _demo(self, mode):
        if mode == "good":
            self.load_sample("sample_good.txt")
        elif mode == "bad":
            self.load_sample("sample_bad.txt")
        elif mode == "pro":
            self.pro = True
            self.pro_label.config(text="PRO version — unlocked")
            self.save_scen_btn.config(state="normal")
            self.load_scen_btn.config(state="normal")
            self.batch_btn.config(state="normal")
            self.compare_note.pack_forget()
            self.compare_frame.pack(fill="x", pady=(4, 0))
            self.load_sample("sample_bad.txt")
            self.status.config(text="Pro: compare 3 prices, scenarios "
                               "and batch CSV unlocked.")
        self.update_idletasks()


def main():
    demo = None
    if len(sys.argv) > 2 and sys.argv[1] == "--screenshot":
        demo = sys.argv[2]
    app = App(demo=demo)
    app.mainloop()


if __name__ == "__main__":
    main()
