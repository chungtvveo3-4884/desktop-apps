#!/usr/bin/env python3
"""CSV Splitter & Cleaner — desktop GUI (v1.0).

tkinter app, Free/Pro gating, offline, no account.
Free: 1 file at a time, up to 500 rows, Generic preset only
(250-row chunks), core checks C01-C06 + basic clean (encoding
fix, whitespace trim, empty-row/empty-column removal).
Pro ($9.99 one-time, offline licence key): all 12 checks, all
marketplace presets (Shopify / Etsy / Amazon), duplicate removal
by SKU, batch folder, unlimited rows.
Licence key format: CSVSPLIT- + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): CSVSPLIT-00000000.

Honest limits (also in the Store listing): CSV/TSV only — no
Excel (.xlsx) in v1.0. The app never changes cell content and
never invents a missing value, a missing column or a SKU.

Demo mode for Store screenshots:
    python3 app.py --screenshot good|bad|pro
"""

import os
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import csv_splitter

APP_TITLE = "CSV Splitter & Cleaner"
APP_VERSION = "1.0.0"
KEY_PREFIX = "CSVSPLIT-"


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
        self.data = None
        self.filename = ""
        self.report = None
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
        ttk.Button(bar, text="Open CSV file",
                   command=self.open_file).pack(side="left", padx=2)
        ttk.Button(bar, text="Load sample (good)",
                   command=lambda: self.load_sample("sample_good.csv")
                   ).pack(side="left", padx=2)
        ttk.Button(bar, text="Load sample (bad)",
                   command=lambda: self.load_sample("sample_bad.csv")
                   ).pack(side="left", padx=2)
        ttk.Button(bar, text="Analyze",
                   command=self.run_analyze).pack(side="left", padx=2)
        self.clean_btn = ttk.Button(bar, text="Clean & Split",
                                    command=self.run_clean)
        self.clean_btn.pack(side="left", padx=2)
        ttk.Button(bar, text="Save report",
                   command=self.save_report).pack(side="left", padx=2)

        controls = ttk.Frame(self, padding=(10, 0, 10, 5))
        controls.pack(fill="x")
        ttk.Label(controls, text="Preset:").pack(side="left")
        self.preset_var = tk.StringVar(value="Generic")
        self.preset_combo = ttk.Combobox(
            controls, textvariable=self.preset_var, width=10,
            values=["Generic", "Shopify", "Etsy", "Amazon"],
            state="readonly")
        self.preset_combo.pack(side="left", padx=4)
        self.preset_combo.bind("<<ComboboxSelected>>",
                               self._on_preset_change)
        ttk.Label(controls, text="Chunk size (rows):").pack(
            side="left", padx=(10, 0))
        self.chunk_var = tk.StringVar(value="250")
        self.chunk_entry = ttk.Entry(controls, textvariable=self.chunk_var,
                                     width=8, state="disabled")
        self.chunk_entry.pack(side="left", padx=4)
        ttk.Label(controls, text="Key column:").pack(side="left",
                                                     padx=(10, 0))
        self.keycol_var = tk.StringVar(value="auto")
        ttk.Entry(controls, textvariable=self.keycol_var,
                  width=12).pack(side="left", padx=4)
        ttk.Label(controls, text="Output folder:").pack(side="left",
                                                        padx=(10, 0))
        self.outdir_var = tk.StringVar(
            value=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "output"))
        ttk.Entry(controls, textvariable=self.outdir_var,
                  width=42).pack(side="left", padx=4)
        ttk.Button(controls, text="Browse...",
                   command=self.browse_outdir).pack(side="left", padx=2)

        keybar = ttk.Frame(self, padding=(10, 0, 10, 5))
        keybar.pack(fill="x")
        ttk.Label(keybar, text="Licence key:").pack(side="left")
        self.key_entry = ttk.Entry(keybar, width=24)
        self.key_entry.pack(side="left", padx=4)
        ttk.Button(keybar, text="Activate Pro",
                   command=self.activate).pack(side="left", padx=2)
        ttk.Label(keybar, text="Pro $9.99 one-time — all 12 checks, "
                  "all presets, duplicate removal, batch folder."
                  ).pack(side="left", padx=8)

        self.info = ttk.Label(
            self, text="Open a CSV/TSV file, or load a sample.",
            padding=(10, 0, 10, 2), font=("Segoe UI", 10))
        self.info.pack(fill="x")

        cols = ("code", "severity", "check", "status", "details")
        self.tree = ttk.Treeview(self, columns=cols, show="headings",
                                 height=13)
        for col, width in (("code", 60), ("severity", 90),
                           ("check", 330), ("status", 70),
                           ("details", 590)):
            self.tree.heading(col, text=col.capitalize())
            self.tree.column(col, width=width)
        self.tree.pack(fill="both", expand=True, padx=10, pady=5)
        self.tree.tag_configure("FAIL", foreground="#b00020")
        self.tree.tag_configure("WARN", foreground="#8a6d00")

        self.status = ttk.Label(self, text="Ready.",
                                padding=(10, 0, 10, 2))
        self.status.pack(fill="x")
        ttk.Label(self, text="CSV/TSV only — no Excel (.xlsx) in v1.0. "
                  "The app never changes cell content and never "
                  "invents a missing value, column or SKU.",
                  padding=(10, 0, 10, 8),
                  font=("Segoe UI", 9)).pack(fill="x")

    # ------------------------------------------------------------------
    def _on_preset_change(self, event=None):
        if not self.pro and self.preset_var.get() != "Generic":
            messagebox.showinfo(
                "Pro preset",
                "The %s preset is Pro-only. Free uses the Generic "
                "preset." % self.preset_var.get())
            self.preset_var.set("Generic")
            return
        if self.pro:
            self.chunk_var.set(str(csv_splitter.PRESETS[
                self.preset_var.get()]["chunk"]))

    def _preset(self):
        return self.preset_var.get()

    def _chunk_size(self):
        if not self.pro:
            return csv_splitter.FREE_CHUNK
        try:
            size = int(self.chunk_var.get())
        except ValueError:
            return csv_splitter.PRESETS[self._preset()]["chunk"]
        return max(10, size)

    def browse_outdir(self):
        path = filedialog.askdirectory(title="Choose output folder")
        if path:
            self.outdir_var.set(path)

    def open_file(self):
        path = filedialog.askopenfilename(
            title="Open CSV/TSV file",
            filetypes=[("CSV files", "*.csv"),
                       ("TSV files", "*.tsv"),
                       ("Text files", "*.txt"),
                       ("All files", "*.*")])
        if not path:
            return
        with open(path, "rb") as fh:
            self._set_data(fh.read(), os.path.basename(path))

    def load_sample(self, name):
        path = resource_path(os.path.join("samples", name))
        if not os.path.exists(path):
            messagebox.showerror("Missing sample",
                                 f"Sample file not found:\n{path}")
            return
        with open(path, "rb") as fh:
            self._set_data(fh.read(), name)

    def _set_data(self, data, label):
        self.data = data
        self.filename = label
        self.result = None
        self.run_analyze()

    def _show_checks(self, checks):
        visible = [r for r in checks
                   if self.pro or r["code"] in csv_splitter.FREE_CHECKS]
        for item in self.tree.get_children():
            self.tree.delete(item)
        fails = warns = 0
        for row in visible:
            if row["status"] == "FAIL":
                fails += 1
            elif row["status"] == "WARN":
                warns += 1
            details = "; ".join(row["messages"][:2])
            if len(row["messages"]) > 2:
                details += f" (+{len(row['messages']) - 2} more)"
            self.tree.insert("", "end", values=(
                row["code"], row["severity"], row["title"],
                row["status"], details), tags=(row["status"],))
        return fails, warns

    def run_analyze(self):
        if self.data is None:
            messagebox.showinfo("No file",
                                "Open a CSV/TSV file or load a sample "
                                "first.")
            return
        try:
            self.report = csv_splitter.analyze_bytes(
                self.data, self._preset(), self.pro,
                chunk_size=self._chunk_size())
        except ValueError as exc:
            messagebox.showerror("Cannot read file", str(exc))
            return
        delim = {"\t": "tab", ";": "semicolon", ",": "comma",
                 "|": "pipe"}.get(self.report["delimiter"],
                                   repr(self.report["delimiter"]))
        self.info.config(
            text=f"File: {self.filename} | {self.report['rows_in']} "
                 f"rows | {self.report['encoding']} | {delim} | "
                 f"Preset: {self.report['preset']}")
        fails, warns = self._show_checks(self.report["checks"])
        scope = "all 12 checks" if self.pro else "6 free checks"
        self.status.config(
            text=f"{scope}: {fails} failed, {warns} warnings. "
                 + ("" if self.pro else
                    "Upgrade to Pro to see all 12 checks."))

    def run_clean(self, quiet=False):
        if self.data is None:
            if not quiet:
                messagebox.showinfo("No file",
                                    "Open a CSV/TSV file or load a "
                                    "sample first.")
            return
        base = os.path.splitext(self.filename)[0] or "output"
        result, err = csv_splitter.process_bytes(
            self.data, self._preset(), self.pro,
            key_column=self.keycol_var.get(),
            chunk_size=self._chunk_size(),
            out_dir=self.outdir_var.get(), base_name=base)
        if err:
            if not quiet:
                messagebox.showerror("Free version limit", err)
            self.status.config(text=err)
            return
        self.result = result
        fails, warns = self._show_checks(result["checks"])
        s = result["stats"]
        self.status.config(
            text=f"Cleaned: {result['rows_in']} rows in, "
                 f"{result['rows_out']} rows out, "
                 f"{s['duplicates_removed']} duplicates removed, "
                 f"{s['empty_rows_removed']} empty rows removed, "
                 f"{len(result['chunks'])} chunk file(s) written to "
                 f"{self.outdir_var.get()}.")
        if not quiet:
            messagebox.showinfo(
                "Clean & Split",
                f"{result['rows_in']} rows in, {result['rows_out']} "
                f"rows out.\n"
                f"Duplicates removed: {s['duplicates_removed']}\n"
                f"Empty rows removed: {s['empty_rows_removed']}\n"
                f"Empty columns removed: {s['empty_cols_removed']}\n"
                f"Mojibake cells repaired: {s['mojibake_fixed']}\n"
                f"Chunk files: {len(result['chunks'])}")

    def save_report(self):
        if not self.result:
            messagebox.showinfo("Nothing to save",
                                "Run Clean & Split first.")
            return
        path = os.path.join(
            self.outdir_var.get(),
            os.path.splitext(self.filename)[0] + "_report.txt")
        os.makedirs(self.outdir_var.get(), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(csv_splitter.render_report(self.result))
        self.status.config(text=f"Report saved: {path}")

    def activate(self):
        key = self.key_entry.get()
        if csv_splitter.validate_key(key):
            self.pro = True
            self.pro_label.config(text="PRO version — unlocked")
            self.chunk_entry.config(state="normal")
            self.chunk_var.set(str(csv_splitter.PRESETS[
                self._preset()]["chunk"]))
            if self.report:
                self.run_analyze()
            self.status.config(text="Pro unlocked. All 12 checks, all "
                               "presets, duplicate removal and batch "
                               "folder enabled.")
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
            self.chunk_entry.config(state="normal")
            self.preset_var.set("Shopify")
            self.chunk_var.set("250")
            self.load_sample("sample_bad.csv")
            self.run_clean(quiet=True)
            remaining = [r for r in self.result["checks"]
                         if r["status"] in ("FAIL", "WARN")]
            self.status.config(
                text="Pro: file cleaned and split into %d chunks; "
                     "%d issue(s) still need a human decision."
                     % (len(self.result["chunks"]), len(remaining)))
        self.update_idletasks()


def main():
    demo = None
    if len(sys.argv) > 2 and sys.argv[1] == "--screenshot":
        demo = sys.argv[2]
    app = App(demo=demo)
    app.mainloop()


if __name__ == "__main__":
    main()
