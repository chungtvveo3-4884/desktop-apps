#!/usr/bin/env python3
"""Multi-Platform Year-End Sales & Tax Summary — desktop GUI (v1.0).

tkinter app, Free/Pro gating, offline, no account.
Free: 1 platform, 1 tax year, view on screen.
Pro ($14.99 one-time, offline licence key): multi-platform,
multi-shop, PDF/XLSX/CSV export, 1099-K reconciliation.
Licence key format: YEAREND- + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): YEAREND-00000000.

Honest limits (also shown in the app footer):
- Not tax advice. This app only aggregates the seller's own CSV
  numbers; it does not compute taxable income.
- COGS is whatever the seller types in — the app never invents it.
- eBay exports cover at most 90 days per file, so a full year
  needs 4-5 files.
- 1099-K thresholds differ by state (see the State Thresholds tab);
  the federal 2026 threshold is over $20,000 AND over 200
  transactions — the old $600 threshold was repealed.
- Platform fees change over time; verify before filing.

Demo mode for Store screenshots:
    python3 app.py --screenshot good|bad|pro
"""

import os
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from decimal import Decimal, InvalidOperation

import yearend_tax as yt

APP_TITLE = "Year-End Sales & Tax Summary"
APP_VERSION = "1.0.0"
TAX_YEAR_DEFAULT = 2026

FREE_PLATFORMS = 1  # Free analyses a single platform


def resource_path(name):
    """Find a bundled file: next to the script, the exe, or cwd."""
    here = os.path.dirname(os.path.abspath(__file__))
    for base in (here, os.getcwd(), getattr(sys, "_MEIPASS", here)):
        path = os.path.join(base, name)
        if os.path.exists(path):
            return path
    return os.path.join(here, name)


def fmt(value):
    """Format a Decimal as $1,234.56 (negative in red handled by caller)."""
    return f"${value:,.2f}"


class App(tk.Tk):
    def __init__(self, demo=None):
        super().__init__()
        self.title(f"{APP_TITLE} v{APP_VERSION}")
        self.geometry("1280x800")
        self.pro = False
        self.files = []          # list of (path, shop)
        self.results = []        # parse results
        self.summary = None
        self.sched = None
        self.recon = {}          # platform -> reconcile dict
        self._build_ui()
        if demo:
            self._demo(demo)

    # ------------------------------------------------------------------
    def _build_ui(self):
        top = ttk.Frame(self, padding=(10, 6))
        top.pack(fill="x")
        ttk.Label(top, text=APP_TITLE,
                  font=("Segoe UI", 16, "bold")).pack(side="left")
        self.pro_label = ttk.Label(top, text="FREE version",
                                   font=("Segoe UI", 11))
        self.pro_label.pack(side="right")

        keybar = ttk.Frame(self, padding=(10, 0, 10, 5))
        keybar.pack(fill="x")
        ttk.Label(keybar, text="Licence key:").pack(side="left")
        self.key_entry = ttk.Entry(keybar, width=24)
        self.key_entry.pack(side="left", padx=4)
        ttk.Button(keybar, text="Activate Pro",
                   command=self.activate_pro).pack(side="left", padx=2)
        ttk.Label(keybar,
                  text="Pro $14.99 one-time — multi-platform, exports, "
                       "1099-K reconciliation").pack(side="left", padx=8)

        bar = ttk.Frame(self, padding=(10, 0, 10, 5))
        bar.pack(fill="x")
        ttk.Button(bar, text="Add CSV files…",
                   command=self.add_files).pack(side="left", padx=2)
        ttk.Label(bar, text="Shop name:").pack(side="left", padx=(8, 2))
        self.shop_entry = ttk.Entry(bar, width=18)
        self.shop_entry.insert(0, "MyShop")
        self.shop_entry.pack(side="left")
        ttk.Label(bar, text="Tax year:").pack(side="left", padx=(8, 2))
        self.year_entry = ttk.Entry(bar, width=6)
        self.year_entry.insert(0, str(TAX_YEAR_DEFAULT))
        self.year_entry.pack(side="left")
        ttk.Button(bar, text="Analyse",
                   command=self.analyse).pack(side="left", padx=8)
        ttk.Button(bar, text="Clear",
                   command=self.clear_all).pack(side="left", padx=2)

        # Files table.
        files_frame = ttk.LabelFrame(self, text="CSV files", padding=5)
        files_frame.pack(fill="x", padx=10, pady=(0, 5))
        cols = ("file", "platform", "shop", "rows", "status")
        self.files_tree = ttk.Treeview(files_frame, columns=cols,
                                       show="headings", height=3,
                                       selectmode="browse")
        widths = {"file": 560, "platform": 110, "shop": 180,
                  "rows": 70, "status": 300}
        for c in cols:
            self.files_tree.heading(c, text=c.title())
            self.files_tree.column(c, width=widths[c], stretch=False)
        self.files_tree.pack(fill="x")

        # Summary table.
        sum_frame = ttk.LabelFrame(self, text="Summary — totals by platform",
                                   padding=5)
        sum_frame.pack(fill="x", padx=10, pady=(0, 5))
        scols = ("platform", "gross", "shipping", "tax", "fees",
                 "refunds", "net", "est1099k")
        self.sum_tree = ttk.Treeview(sum_frame, columns=scols,
                                     show="headings", height=5,
                                     selectmode="browse")
        shead = {"platform": "Platform", "gross": "Gross sales",
                 "shipping": "Shipping charged",
                 "tax": "Tax collected", "fees": "Fees",
                 "refunds": "Refunds", "net": "Net received",
                 "est1099k": "Est. 1099-K gross"}
        swidth = {"platform": 130, "gross": 150, "shipping": 150,
                  "tax": 150, "fees": 130, "refunds": 130,
                  "net": 160, "est1099k": 170}
        for c in scols:
            self.sum_tree.heading(c, text=shead[c])
            self.sum_tree.column(c, width=swidth[c], stretch=False)
        self.sum_tree.pack(fill="x")
        self.sum_note = ttk.Label(
            sum_frame,
            text="Add CSV exports (Etsy, Amazon, eBay, Shopify) and press "
                 "Analyse. Sales tax collected by the marketplace is shown "
                 "separately — it is not your income.",
            wraplength=1220, justify="left")
        self.sum_note.pack(fill="x", pady=(4, 0))

        # Tabs.
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=(0, 5))
        self._build_monthly_tab()
        self._build_recon_tab()
        self._build_schedule_tab()
        self._build_states_tab()
        self._build_warnings_tab()

        # Export bar.
        exp = ttk.Frame(self, padding=(10, 0, 10, 5))
        exp.pack(fill="x")
        ttk.Button(exp, text="Export PDF (Pro)",
                   command=self.export_pdf).pack(side="left", padx=2)
        ttk.Button(exp, text="Export XLSX (Pro)",
                   command=self.export_xlsx).pack(side="left", padx=2)
        ttk.Button(exp, text="Export CSV (Pro)",
                   command=self.export_csv).pack(side="left", padx=2)
        self.status = ttk.Label(exp, text="Ready.")
        self.status.pack(side="left", padx=10)

        footer = ttk.Label(
            self,
            text="Not tax advice — this app only totals your own CSV "
                 "numbers. COGS is whatever you type in. eBay exports "
                 "cover max 90 days per file. Federal 1099-K threshold "
                 "2026: over $20,000 AND over 200 transactions; the $600 "
                 "threshold was repealed. Platform fees change over time.",
            wraplength=1240, justify="left", font=("Segoe UI", 9))
        footer.pack(fill="x", padx=10, pady=(0, 8))

    def _build_monthly_tab(self):
        tab = ttk.Frame(self.notebook, padding=5)
        self.notebook.add(tab, text="Monthly")
        cols = ("month", "gross", "shipping", "tax", "fees", "refunds",
                "net")
        self.month_tree = ttk.Treeview(tab, columns=cols, show="headings",
                                       height=4, selectmode="browse")
        heads = {"month": "Month", "gross": "Gross sales",
                 "shipping": "Shipping charged", "tax": "Tax collected",
                 "fees": "Fees", "refunds": "Refunds",
                 "net": "Net received"}
        widths = {"month": 90, "gross": 160, "shipping": 160,
                  "tax": 160, "fees": 150, "refunds": 150, "net": 170}
        for c in cols:
            self.month_tree.heading(c, text=heads[c])
            self.month_tree.column(c, width=widths[c], stretch=False)
        self.month_tree.pack(fill="both", expand=True)

    def _build_recon_tab(self):
        tab = ttk.Frame(self.notebook, padding=4)
        self.notebook.add(tab, text="1099-K Reconciliation")
        ttk.Label(tab, text="Type the gross from each Form 1099-K you "
                  "received and press Reconcile. The app compares it "
                  "with its own computed gross.").pack(anchor="w")
        self.recon_frame = ttk.Frame(tab)
        self.recon_frame.pack(fill="x", pady=2)
        ttk.Button(tab, text="Reconcile",
                   command=self.reconcile).pack(anchor="w")
        self.recon_note = ttk.Label(
            tab, text="", wraplength=1200, justify="left")
        self.recon_note.pack(fill="x", pady=2)
        self.recon_entries = {}

    def _build_schedule_tab(self):
        tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab, text="Schedule C")
        form = ttk.Frame(tab)
        form.pack(fill="x")
        ttk.Label(form, text="Cost of goods sold (COGS) $:").grid(
            row=0, column=0, sticky="w", padx=2, pady=2)
        self.cogs_entry = ttk.Entry(form, width=14)
        self.cogs_entry.insert(0, "0.00")
        self.cogs_entry.grid(row=0, column=1, padx=2, pady=2)
        ttk.Label(form, text="Other income $:").grid(
            row=0, column=2, sticky="w", padx=2, pady=2)
        self.other_inc_entry = ttk.Entry(form, width=14)
        self.other_inc_entry.insert(0, "0.00")
        self.other_inc_entry.grid(row=0, column=3, padx=2, pady=2)
        ttk.Label(form, text="Shipping you paid $:").grid(
            row=1, column=0, sticky="w", padx=2, pady=2)
        self.ship_paid_entry = ttk.Entry(form, width=14)
        self.ship_paid_entry.insert(0, "0.00")
        self.ship_paid_entry.grid(row=1, column=1, padx=2, pady=2)
        ttk.Label(form, text="Other expenses $:").grid(
            row=1, column=2, sticky="w", padx=2, pady=2)
        self.other_exp_entry = ttk.Entry(form, width=14)
        self.other_exp_entry.insert(0, "0.00")
        self.other_exp_entry.grid(row=1, column=3, padx=2, pady=2)
        ttk.Button(form, text="Update Schedule C",
                   command=self.update_schedule).grid(
                       row=0, column=4, rowspan=2, padx=10)
        cols = ("line", "amount")
        self.sched_tree = ttk.Treeview(tab, columns=cols, show="headings",
                                       height=4, selectmode="browse")
        self.sched_tree.heading("line", text="Schedule C line")
        self.sched_tree.heading("amount", text="Amount")
        self.sched_tree.column("line", width=700, stretch=False)
        self.sched_tree.column("amount", width=200, stretch=False)
        self.sched_tree.pack(fill="both", expand=True, pady=6)
        ttk.Label(tab, text="Platform fees are shown on line 10 "
                  "(commissions and fees). Sales tax collected by the "
                  "marketplace is not income and does not appear on "
                  "Schedule C. Confirm every line with your accountant.",
                  wraplength=1200, justify="left").pack(anchor="w")

    def _build_states_tab(self):
        tab = ttk.Frame(self.notebook, padding=5)
        self.notebook.add(tab, text="State Thresholds")
        ttk.Label(tab, text="Federal 2026: more than $20,000 AND more "
                  "than 200 transactions. States below file at lower "
                  "amounts — check your state revenue department; "
                  "state rules change and some sources conflict.",
                  wraplength=1200, justify="left").pack(anchor="w",
                                                       pady=(0, 4))
        cols = ("state", "threshold", "note")
        tree = ttk.Treeview(tab, columns=cols, show="headings", height=5,
                            selectmode="browse")
        tree.heading("state", text="State")
        tree.heading("threshold", text="1099-K threshold")
        tree.heading("note", text="Note")
        tree.column("state", width=220, stretch=False)
        tree.column("threshold", width=150, stretch=False)
        tree.column("note", width=800, stretch=False)
        for state, threshold, note in yt.STATE_1099K:
            tree.insert("", "end", values=(state, threshold, note))
        tree.pack(fill="both", expand=True)

    def _build_warnings_tab(self):
        tab = ttk.Frame(self.notebook, padding=5)
        self.notebook.add(tab, text="Warnings")
        self.warn_text = tk.Text(tab, height=4, wrap="word",
                                 font=("Segoe UI", 10))
        self.warn_text.pack(fill="both", expand=True)
        self.warn_text.insert("end", "No warnings yet.")
        self.warn_text.config(state="disabled")

    # ------------------------------------------------------------------
    def set_status(self, text):
        self.status.config(text=text)
        self.update_idletasks()

    def activate_pro(self):
        key = self.key_entry.get().strip()
        if yt.validate_key(key):
            self.pro = True
            self.pro_label.config(text="PRO version — unlocked")
            self.set_status("Pro unlocked. Multi-platform, exports and "
                            "1099-K reconciliation enabled.")
        else:
            messagebox.showerror("Invalid key",
                                 "That licence key is not valid.\n"
                                 "Format: YEAREND- + 8 hex characters.")
            self.set_status("Invalid licence key.")

    def add_files(self):
        paths = filedialog.askopenfilenames(
            title="Choose seller CSV exports",
            filetypes=[("CSV/TSV exports", "*.csv *.txt *.tsv"),
                       ("All files", "*.*")])
        shop = self.shop_entry.get().strip() or "MyShop"
        for path in paths:
            self.files.append((path, shop))
            self.files_tree.insert("", "end", values=(
                os.path.basename(path), "—", shop, "—", "not analysed"))
        if paths:
            self.set_status(f"{len(paths)} file(s) added. Press Analyse.")

    def clear_all(self):
        self.files = []
        self.results = []
        self.summary = None
        self.sched = None
        self.recon = {}
        for tree in (self.files_tree, self.sum_tree, self.month_tree,
                     self.sched_tree):
            for item in tree.get_children():
                tree.delete(item)
        for child in self.recon_frame.winfo_children():
            child.destroy()
        self.recon_entries = {}
        self._set_warnings(["No warnings yet."])
        self.set_status("Cleared.")

    def _set_warnings(self, lines):
        self.warn_text.config(state="normal")
        self.warn_text.delete("1.0", "end")
        self.warn_text.insert("end", "\n".join(lines) or "No warnings.")
        self.warn_text.config(state="disabled")

    def _year(self):
        try:
            return int(self.year_entry.get().strip())
        except ValueError:
            return TAX_YEAR_DEFAULT

    def analyse(self):
        if not self.files:
            messagebox.showinfo("No files",
                                "Add CSV exports first (Etsy, Amazon, "
                                "eBay, Shopify).")
            return
        year = self._year()
        self.results = []
        warnings = []
        for path, shop in self.files:
            try:
                result = yt.parse_file(path, shop, tax_year=year)
                self.results.append(result)
                warnings.extend(
                    f"{os.path.basename(path)}: {w}"
                    for w in result["warnings"])
            except ValueError as exc:
                warnings.append(f"{os.path.basename(path)}: {exc}")
        if not self.results:
            self._set_warnings(warnings)
            self.set_status("No file could be parsed. See Warnings.")
            return
        self.results = yt.merge_etsy_files(self.results)
        # Platforms in the order their files were added — Free keeps
        # the FIRST platform, not the alphabetically first one.
        platforms = []
        for r in self.results:
            if r["platform"] not in platforms:
                platforms.append(r["platform"])
        if not self.pro and len(platforms) > FREE_PLATFORMS:
            keep = platforms[0]
            self.results = [r for r in self.results
                            if r["platform"] == keep]
            warnings.append(
                f"Free version analyses {FREE_PLATFORMS} platform only — "
                f"analysed {yt.PLATFORM_NAMES[keep]}; "
                f"{len(platforms) - 1} other platform(s) skipped. "
                "Upgrade to Pro for multi-platform.")
            platforms = [keep]
        txns = []
        for r in self.results:
            txns.extend(r["transactions"])
        self.summary = yt.aggregate(txns, year)
        self._refresh_files_tree()
        self._refresh_summary()
        self._refresh_monthly()
        self._refresh_recon_inputs()
        self.update_schedule()
        self._set_warnings(warnings)
        self.set_status(
            f"Analysed {len(txns)} transactions, "
            f"{len(platforms)} platform(s), tax year {year}. "
            f"Net received {fmt(self.summary['total']['net_received'])}.")

    def _refresh_files_tree(self):
        for item in self.files_tree.get_children():
            self.files_tree.delete(item)
        for r in self.results:
            self.files_tree.insert("", "end", values=(
                os.path.basename(r["path"].split(", ")[0]),
                yt.PLATFORM_NAMES[r["platform"]], r["shop"],
                r["rows_used"], f"{r['format']} — {r['rows_read']} rows"))

    def _refresh_summary(self):
        for item in self.sum_tree.get_children():
            self.sum_tree.delete(item)
        for p in yt.PLATFORMS:
            t = self.summary["per_platform"][p]
            if t["transactions"] == 0:
                continue
            self.sum_tree.insert("", "end", values=(
                yt.PLATFORM_NAMES[p], fmt(t["gross_sales"]),
                fmt(t["shipping_charged"]), fmt(t["tax_collected"]),
                fmt(t["fees"]), fmt(t["refunds"]),
                fmt(t["net_received"]), fmt(t["est_1099k_gross"])))
        t = self.summary["total"]
        self.sum_tree.insert("", "end", values=(
            "TOTAL", fmt(t["gross_sales"]), fmt(t["shipping_charged"]),
            fmt(t["tax_collected"]), fmt(t["fees"]), fmt(t["refunds"]),
            fmt(t["net_received"]), fmt(t["est_1099k_gross"])))

    def _refresh_monthly(self):
        for item in self.month_tree.get_children():
            self.month_tree.delete(item)
        for row in self.summary["monthly"]:
            if row["transactions"] == 0:
                continue
            self.month_tree.insert("", "end", values=(
                str(row["month"]), fmt(row["gross_sales"]),
                fmt(row["shipping_charged"]), fmt(row["tax_collected"]),
                fmt(row["fees"]), fmt(row["refunds"]),
                fmt(row["net_received"])))

    def _refresh_recon_inputs(self):
        for child in self.recon_frame.winfo_children():
            child.destroy()
        self.recon_entries = {}
        if self.summary is None:
            return
        for p in yt.PLATFORMS:
            t = self.summary["per_platform"][p]
            if t["transactions"] == 0:
                continue
            row = ttk.Frame(self.recon_frame)
            row.pack(fill="x", pady=1)
            ttk.Label(row, text=f"{yt.PLATFORM_NAMES[p]} — computed "
                      f"{fmt(t['est_1099k_gross'])}",
                      width=42).pack(side="left")
            ttk.Label(row, text="1099-K on form $:").pack(side="left")
            entry = ttk.Entry(row, width=14)
            entry.pack(side="left", padx=4)
            if not self.pro:
                entry.config(state="disabled")
            self.recon_entries[p] = entry
            ttk.Label(row, text="(Pro)" if not self.pro else "").pack(
                side="left")
        if not self.pro:
            self.recon_note.config(
                text="1099-K reconciliation is a Pro feature. The "
                     "computed gross above is free to view; type the "
                     "form figure after upgrading to compare.")

    def _read_decimal(self, entry, field):
        try:
            return yt.parse_money(entry.get(), field)
        except ValueError:
            messagebox.showerror("Invalid amount",
                                 f"{field} is not a number.")
            raise

    def update_schedule(self):
        if self.summary is None:
            return
        try:
            cogs = self._read_decimal(self.cogs_entry, "COGS")
            other_inc = self._read_decimal(self.other_inc_entry,
                                           "Other income")
            ship_paid = self._read_decimal(self.ship_paid_entry,
                                           "Shipping paid")
            other_exp = self._read_decimal(self.other_exp_entry,
                                           "Other expenses")
        except ValueError:
            return
        self.sched = yt.schedule_c(self.summary["total"], cogs,
                                   other_inc, ship_paid, other_exp)
        for item in self.sched_tree.get_children():
            self.sched_tree.delete(item)
        labels = [
            ("line1_gross_receipts", "Line 1 — Gross receipts or sales"),
            ("line2_returns_allowances",
             "Line 2 — Returns and allowances"),
            ("line3_gross_minus_returns",
             "Line 3 — Line 1 minus line 2"),
            ("line4_cogs", "Line 4 — Cost of goods sold"),
            ("line5_gross_profit", "Line 5 — Gross profit"),
            ("line6_other_income", "Line 6 — Other income"),
            ("line7_gross_income", "Line 7 — Gross income"),
            ("line10_commissions_fees",
             "Line 10 — Commissions and fees"),
            ("line48_other_expenses", "Line 48 — Other expenses"),
            ("line31_net_profit", "Line 31 — Net profit (loss)"),
        ]
        for key, label in labels:
            self.sched_tree.insert("", "end",
                                   values=(label, fmt(self.sched[key])))

    def reconcile(self):
        if self.summary is None:
            messagebox.showinfo("Nothing to reconcile",
                                "Analyse files first.")
            return
        if not self.pro:
            messagebox.showinfo(
                "Pro feature",
                "1099-K reconciliation is a Pro feature ($14.99 "
                "one-time). The computed gross is shown for free.")
            return
        self.recon = {}
        notes = []
        for p, entry in self.recon_entries.items():
            text = entry.get().strip()
            entered = None
            if text:
                try:
                    entered = yt.parse_money(text, "1099-K figure")
                except ValueError:
                    messagebox.showerror(
                        "Invalid amount",
                        f"1099-K figure for {yt.PLATFORM_NAMES[p]} "
                        "is not a number.")
                    return
            self.recon[p] = yt.reconcile_1099k(
                self.summary["per_platform"][p], entered)
            # One line per platform (the full explanation is in the
            # engine note and in the exported PDF, not on screen).
            notes.append(f"{yt.PLATFORM_NAMES[p]}: "
                         f"{self.recon[p]['verdict']} "
                         f"(computed {fmt(self.recon[p]['computed'])}"
                         + (f", form {fmt(self.recon[p]['entered'])}, "
                            f"diff {fmt(self.recon[p]['difference'])}"
                            if self.recon[p]['entered'] is not None
                            else ", no form entered")
                         + ")")
        self.recon_note.config(text="\n".join(notes))
        self.set_status("Reconciliation done. See the notes above.")

    def _require_summary(self):
        if self.summary is None:
            messagebox.showinfo("Nothing to export",
                                "Analyse files first.")
            return False
        return True

    def _require_pro(self):
        if not self.pro:
            messagebox.showinfo(
                "Pro feature",
                "Exports are a Pro feature ($14.99 one-time). "
                "Upgrade with a licence key to export.")
            return False
        return True

    def _export_paths(self):
        if self.sched is None:
            self.update_schedule()
        recon = {}
        for p in yt.PLATFORMS:
            t = self.summary["per_platform"][p]
            if t["transactions"] == 0:
                continue
            recon[p] = self.recon.get(
                p, yt.reconcile_1099k(t, None))
        return recon

    def export_pdf(self):
        if not self._require_summary() or not self._require_pro():
            return
        path = filedialog.asksaveasfilename(
            title="Save PDF summary",
            defaultextension=".pdf",
            filetypes=[("PDF", "*.pdf")],
            initialfile=f"year_end_summary_{self.summary['tax_year']}.pdf")
        if not path:
            return
        yt.export_pdf(self.summary, self.sched, self._export_paths(),
                      path)
        self.set_status(f"PDF saved: {os.path.basename(path)}")

    def export_xlsx(self):
        if not self._require_summary() or not self._require_pro():
            return
        path = filedialog.asksaveasfilename(
            title="Save XLSX workbook",
            defaultextension=".xlsx",
            filetypes=[("Excel", "*.xlsx")],
            initialfile=f"year_end_summary_{self.summary['tax_year']}.xlsx")
        if not path:
            return
        yt.export_xlsx(self.summary, self.sched, self._export_paths(),
                       path)
        self.set_status(f"XLSX saved: {os.path.basename(path)}")

    def export_csv(self):
        if not self._require_summary() or not self._require_pro():
            return
        path = filedialog.asksaveasfilename(
            title="Save CSV summary",
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")],
            initialfile=f"year_end_summary_{self.summary['tax_year']}.csv")
        if not path:
            return
        yt.export_summary_csv(self.summary, path)
        self.set_status(f"CSV saved: {os.path.basename(path)}")

    # ------------------------------------------------------------------
    def _demo(self, mode):
        """Load sample files for Store screenshots."""
        samples = resource_path("samples")
        self.shop_entry.delete(0, "end")
        self.shop_entry.insert(0, "CozyCeramics")
        if mode == "good":
            # Free: one platform, clean result.
            self.files = [(os.path.join(samples,
                                        "etsy_statement_2026.csv"),
                           "CozyCeramics")]
        elif mode == "bad":
            # Free: two platforms (limit notice) + an unknown file.
            self.files = [(os.path.join(samples,
                                        "etsy_statement_2026.csv"),
                           "CozyCeramics"),
                          (os.path.join(samples,
                                        "ebay_payments_2026.csv"),
                           "CozyCeramics-eBay"),
                          (os.path.join(samples, "bad_unknown_2026.csv"),
                           "CozyCeramics")]
        else:  # pro
            self.pro = True
            self.pro_label.config(text="PRO version — unlocked")
            self.files = [
                (os.path.join(samples, "etsy_statement_2026.csv"),
                 "CozyCeramics"),
                (os.path.join(samples, "etsy_sold_orders_2026.csv"),
                 "CozyCeramics"),
                (os.path.join(samples, "amazon_payments_2026.txt"),
                 "CozyCeramics-Amazon"),
                (os.path.join(samples, "ebay_payments_2026.csv"),
                 "CozyCeramics-eBay"),
                (os.path.join(samples, "shopify_orders_2026.csv"),
                 "CozyCeramics"),
                (os.path.join(samples, "shopify_payouts_2026.csv"),
                 "CozyCeramics"),
            ]
        self.analyse()
        if mode == "pro":
            # Show the 1099-K reconciliation: Etsy matches its form.
            entry = self.recon_entries.get("etsy")
            if entry is not None:
                entry.insert(0, "212.95")
            self.cogs_entry.delete(0, "end")
            self.cogs_entry.insert(0, "100.00")
            self.ship_paid_entry.delete(0, "end")
            self.ship_paid_entry.insert(0, "25.00")
            self.other_exp_entry.delete(0, "end")
            self.other_exp_entry.insert(0, "10.00")
            self.update_schedule()
            self.reconcile()
            self.notebook.select(1)  # 1099-K tab
            self.set_status(
                "Pro: 4 platforms analysed, 1099-K matched, "
                "Schedule C ready, exports unlocked.")
        elif mode == "bad":
            self.notebook.select(4)  # Warnings tab
            self.set_status(
                "Free: 1 platform limit — eBay skipped. "
                "1 file could not be parsed. See Warnings.")
        else:
            self.set_status(
                "Free: Etsy 2026 analysed — gross $250.34, "
                "net $184.16, est. 1099-K $212.95.")
        self.update_idletasks()


def main():
    demo = None
    if len(sys.argv) > 2 and sys.argv[1] == "--screenshot":
        demo = sys.argv[2]
    app = App(demo=demo)
    app.mainloop()


if __name__ == "__main__":
    main()
