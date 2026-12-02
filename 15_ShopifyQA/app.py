#!/usr/bin/env python3
"""Shopify Product QA Checker — desktop GUI (v1.0).

tkinter app, Free/Pro gating, offline, no account, no Shopify API.
Reads a Shopify products_export CSV file, runs 35 QA checks and
auto-fixes what can be fixed mechanically.
Free: 10 core checks (S01-S10) + basic fix (trim whitespace, drop
fully-empty rows, normalise Handle slugs, drop duplicate header
columns).
Pro ($9.99 one-time, offline licence key): all 35 checks, full
auto-fix, batch folder.
Licence key format: SHOPIFYQA- + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): SHOPIFYQA-00000000.

Honest limits (also in the engine docstring and the Store listing):
checks a CSV export file only — no Shopify API, no storefront or
theme check, no image download (only the URLs are checked). The
fixer never invents a title, price, SKU, image or description.

Demo mode for Store screenshots:
    python3 app.py --screenshot good|bad|pro
"""

import os
import re
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import shopify_qa

APP_TITLE = "Shopify Product QA Checker"
APP_VERSION = "1.0.0"
KEY_PREFIX = "SHOPIFYQA-"
KEY_RE = re.compile(r"^SHOPIFYQA-[0-9A-F]{8}$")

# Checks table layout (1280x800 window). Column widths sum to 1030 px
# and stretch is OFF, so the table can never run past the right edge
# of the window. The Details cell shows a shortened text; the FULL
# detail of the selected row is shown in the line under the table
# (lesson from Image Resizer — never let text run off the right edge).
TREE_COLUMNS = (("code", 60), ("severity", 90), ("check", 330),
                ("status", 70), ("details", 480))
DETAIL_CELL_LIMIT = 62  # chars; fits the 480 px Details column


def shorten_details(text, limit=DETAIL_CELL_LIMIT):
    """Shorten text for the Details cell, never mid-word. Text that
    already fits is returned unchanged."""
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return cut + " …"


def display_details(row):
    """(cell_text, full_text) for one check row. The cell text is
    shortened to fit the Details column; the full text is shown in
    the detail line under the table when the row is selected."""
    if not row["messages"]:
        return "", "Passed — no issues found for this check."
    full = "; ".join(row["messages"][:2])
    if len(row["messages"]) > 2:
        full += f" (+{len(row['messages']) - 2} more)"
    return shorten_details(full), full


def validate_key(key):
    key = key.strip().upper()
    if not KEY_RE.match(key):
        return False
    return sum(int(ch, 16) for ch in key.split("-")[1]) % 16 == 0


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
        self.model = None
        self.fixed = None      # (header, rows)
        self.file_label = "No file loaded."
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
        ttk.Button(bar, text="Open CSV file",
                   command=self.open_file).pack(side="left", padx=2)
        ttk.Button(bar, text="Load sample (good)",
                   command=lambda: self.load_sample("sample_good.csv")
                   ).pack(side="left", padx=2)
        ttk.Button(bar, text="Load sample (bad)",
                   command=lambda: self.load_sample("sample_bad.csv")
                   ).pack(side="left", padx=2)
        ttk.Button(bar, text="Check", command=self.run_checks
                   ).pack(side="left", padx=2)
        self.fix_btn = ttk.Button(bar, text="Auto-fix (basic)",
                                  command=self.run_fix)
        self.fix_btn.pack(side="left", padx=2)
        ttk.Button(bar, text="Export fixed CSV",
                   command=self.export_fixed).pack(side="left", padx=2)
        self.batch_btn = ttk.Button(bar, text="Batch folder (Pro)",
                                    command=self.run_batch)
        self.batch_btn.pack(side="left", padx=2)

        info = ttk.Frame(self, padding=(10, 0, 10, 5))
        info.pack(fill="x")
        self.info_label = ttk.Label(
            info, text=self.file_label, font=("Segoe UI", 10))
        self.info_label.pack(side="left")

        keybar = ttk.Frame(self, padding=(10, 0, 10, 5))
        keybar.pack(fill="x")
        ttk.Label(keybar, text="Licence key:").pack(side="left")
        self.key_entry = ttk.Entry(keybar, width=24)
        self.key_entry.pack(side="left", padx=4)
        ttk.Button(keybar, text="Activate Pro",
                   command=self.activate).pack(side="left", padx=2)
        ttk.Label(keybar, text="Pro $9.99 one-time — all 35 checks, "
                  "full auto-fix, batch folder.").pack(side="left",
                                                       padx=8)

        # Results table. Columns have fixed widths (stretch OFF) so
        # the table can never run past the right edge of the window;
        # the Details cell is shortened, the full text of the selected
        # row is shown in the detail line below the table.
        cols = tuple(name for name, _ in TREE_COLUMNS)
        self.tree = ttk.Treeview(self, columns=cols, show="headings",
                                 height=13)
        for col, width in TREE_COLUMNS:
            self.tree.heading(col, text=col.capitalize())
            self.tree.column(col, width=width, stretch=False)
        self.tree.pack(fill="both", expand=True, padx=10, pady=5)
        self.tree.tag_configure("FAIL", foreground="#b00020")
        self.tree.tag_configure("WARN", foreground="#8a6d00")
        self._row_details = {}  # tree item -> (code, status, full text)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        self.detail_label = ttk.Label(
            self, text="Select a check to see the full details here.",
            wraplength=1240, justify="left",
            font=("Segoe UI", 10), padding=(10, 0, 10, 5))
        self.detail_label.pack(fill="x")

        self.status = ttk.Label(self, text="Open a Shopify "
                                "products_export CSV file, or load a "
                                "sample.", padding=(10, 0, 10, 8))
        self.status.pack(fill="x")

    # ------------------------------------------------------------------
    def _set_model(self, model, label):
        self.model = model
        self.fixed = None
        products = len(model["products"])
        rows = len(model["rows"])
        delim = {"\t": "tab", ";": "semicolon", ",": "comma",
                 "|": "pipe"}.get(model["delimiter"],
                                   repr(model["delimiter"]))
        self.file_label = (f"{label} — {products} product(s), "
                           f"{rows} row(s), {model['encoding']}, "
                           f"{delim}-delimited.")
        self.info_label.config(text=self.file_label)
        self.run_checks()
        self.status.config(text=f"Loaded {label}.")

    def open_file(self):
        path = filedialog.askopenfilename(
            title="Open Shopify products export CSV",
            filetypes=[("CSV files", "*.csv"),
                       ("All files", "*.*")])
        if not path:
            return
        try:
            with open(path, "rb") as fh:
                model = shopify_qa.parse_csv_bytes(fh.read())
        except ValueError as exc:
            messagebox.showerror("Cannot read file", str(exc))
            return
        self._set_model(model, os.path.basename(path))

    def load_sample(self, name):
        path = resource_path(os.path.join("samples", name))
        if not os.path.exists(path):
            messagebox.showerror("Missing sample",
                                 f"Sample file not found:\n{path}")
            return
        with open(path, "rb") as fh:
            self._set_model(shopify_qa.parse_csv_bytes(fh.read()),
                            name)

    def run_checks(self):
        if self.model is None:
            messagebox.showinfo("Nothing to check",
                                "Open a CSV file first.")
            return
        rows = shopify_qa.check_file(self.model)
        visible = [r for r in rows
                   if self.pro or r["code"] in shopify_qa.FREE_CHECKS]
        for item in self.tree.get_children():
            self.tree.delete(item)
        self._row_details = {}
        fails = warns = 0
        first_fail = first_warn = first_row = None
        for row in visible:
            if row["status"] == "FAIL":
                fails += 1
            elif row["status"] == "WARN":
                warns += 1
            cell, full = display_details(row)
            item = self.tree.insert("", "end", values=(
                row["code"], row["severity"], row["title"],
                row["status"], cell), tags=(row["status"],))
            self._row_details[item] = (row["code"], row["status"], full)
            if first_row is None:
                first_row = item
            if row["status"] == "FAIL" and first_fail is None:
                first_fail = item
            elif row["status"] == "WARN" and first_warn is None:
                first_warn = item
        # Show the most important row's full detail under the table
        # (first FAIL, else first WARN, else first row) and select it,
        # so the detail line is never empty after a check runs.
        pick = first_fail or first_warn or first_row
        if pick is not None:
            self.tree.selection_set(pick)
            self.tree.focus(pick)
            self._show_detail(pick)
        else:
            self.detail_label.config(
                text="Select a check to see the full details here.")
        scope = "all 35 checks" if self.pro else "10 free checks"
        self.status.config(
            text=f"{scope}: {fails} failed, {warns} warnings. "
                 + ("" if self.pro else
                    "Upgrade to Pro to see all 35 checks."))

    def _on_select(self, _event=None):
        selection = self.tree.selection()
        if selection:
            self._show_detail(selection[0])

    def _show_detail(self, item):
        code, status, full = self._row_details.get(item, ("", "", ""))
        self.detail_label.config(
            text=f"{code} — {status}: {full}" if code else
            "Select a check to see the full details here.")

    def run_fix(self, quiet=False):
        if self.model is None:
            if not quiet:
                messagebox.showinfo("Nothing to fix",
                                    "Open a CSV file first.")
            return
        header, fixed_rows, applied = shopify_qa.fix_file(
            self.model, full=self.pro)
        self.fixed = (header, fixed_rows)
        text = shopify_qa.render_csv(header, fixed_rows)
        self.model = shopify_qa.parse_csv_bytes(text.encode("utf-8"))
        self.run_checks()
        self.status.config(
            text=("Fixed: " + "; ".join(applied)) if applied
            else "Nothing to fix — the file already passes.")
        if not quiet:
            messagebox.showinfo("Auto-fix",
                                "\n".join(applied) if applied
                                else "Nothing to fix.")

    def export_fixed(self):
        if not self.fixed:
            messagebox.showinfo("Nothing to export",
                                "Run Auto-fix first.")
            return
        path = filedialog.asksaveasfilename(
            title="Save fixed CSV",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile="products_fixed.csv")
        if not path:
            return
        header, fixed_rows = self.fixed
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(shopify_qa.render_csv(header, fixed_rows))
        self.status.config(text=f"Saved fixed CSV: {path}")

    def run_batch(self):
        if not self.pro:
            messagebox.showinfo(
                "Pro feature",
                "Batch folder is a Pro feature ($9.99 one-time).\n"
                "Activate Pro with a licence key first.")
            return
        folder = filedialog.askdirectory(title="Choose a folder "
                                         "with CSV files")
        if not folder:
            return
        done, failed = 0, []
        for name in sorted(os.listdir(folder)):
            if not name.lower().endswith(".csv"):
                continue
            path = os.path.join(folder, name)
            try:
                with open(path, "rb") as fh:
                    model = shopify_qa.parse_csv_bytes(fh.read())
                header, fixed_rows, _ = shopify_qa.fix_file(
                    model, full=True)
                out = os.path.join(
                    folder, name[:-4] + "_fixed.csv")
                with open(out, "w", encoding="utf-8",
                          newline="") as fh:
                    fh.write(shopify_qa.render_csv(header, fixed_rows))
                done += 1
            except (ValueError, OSError) as exc:
                failed.append(f"{name}: {exc}")
        msg = f"Batch done: {done} file(s) fixed."
        if failed:
            msg += "\nSkipped:\n" + "\n".join(failed)
        messagebox.showinfo("Batch folder", msg)
        self.status.config(text=msg.split("\n")[0])

    def activate(self):
        key = self.key_entry.get()
        if validate_key(key):
            self.pro = True
            self.pro_label.config(text="PRO version — unlocked")
            self.fix_btn.config(text="Auto-fix (full)")
            self.batch_btn.config(text="Batch folder")
            self.run_checks()
            self.status.config(text="Pro unlocked. All 35 checks, "
                               "full auto-fix and batch folder "
                               "enabled.")
        else:
            messagebox.showerror("Invalid key",
                                 "That licence key is not valid.")

    # ------------------------------------------------------------------
    def _demo(self, mode):
        if mode == "good":
            self.load_sample("sample_good.csv")
        elif mode == "bad":
            self.load_sample("sample_bad.csv")
        elif mode == "pro":
            self.pro = True
            self.pro_label.config(text="PRO version — unlocked")
            self.fix_btn.config(text="Auto-fix (full)")
            self.load_sample("sample_bad.csv")
            self.run_fix(quiet=True)
            rows = shopify_qa.check_file(self.model)
            remaining = sum(1 for r in rows
                            if r["status"] != "PASS")
            self.status.config(text="Pro: mechanical issues fixed; "
                               f"{remaining} issues still need a "
                               f"human decision.")
        self.update_idletasks()


def main():
    demo = None
    if len(sys.argv) > 2 and sys.argv[1] == "--screenshot":
        demo = sys.argv[2]
    app = App(demo=demo)
    app.mainloop()


if __name__ == "__main__":
    main()
