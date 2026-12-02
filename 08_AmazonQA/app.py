#!/usr/bin/env python3
"""Amazon Listing QA Checker — desktop GUI (v1.0).

tkinter app, Free/Pro gating, offline, no account.
Free: 10 core checks (A01-A10) + basic fix (remove banned
characters from title and bullets, drop empty bullets) + export.
Pro ($9.99 one-time, offline licence key): all 30 checks, full
auto-fix.
Licence key format: AMAZONQA- + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): AMAZONQA-00000000.

Rules: Amazon's July 27, 2026 title update (75 chars non-media),
January 2025 title policy, August 2024 bullet rules, 250-byte
backend search terms limit. See amazon_qa.py for the full rule list.

Demo mode for Store screenshots:
    python3 app.py --screenshot good|bad|pro
"""

import os
import re
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import amazon_qa

APP_TITLE = "Amazon Listing QA Checker"
APP_VERSION = "1.0.0"
KEY_PREFIX = "AMAZONQA-"
KEY_RE = re.compile(r"^AMAZONQA-[0-9A-F]{8}$")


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
        self.listing = amazon_qa.blank_listing()
        self.fixed = None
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
        ttk.Button(bar, text="Import listing file",
                   command=self.import_file).pack(side="left", padx=2)
        ttk.Button(bar, text="Load sample (good)",
                   command=lambda: self.load_sample("sample_good.txt")
                   ).pack(side="left", padx=2)
        ttk.Button(bar, text="Load sample (bad)",
                   command=lambda: self.load_sample("sample_bad.txt")
                   ).pack(side="left", padx=2)
        ttk.Button(bar, text="Check", command=self.run_checks
                   ).pack(side="left", padx=2)
        self.fix_btn = ttk.Button(bar, text="Auto-fix (basic)",
                                  command=self.run_fix)
        self.fix_btn.pack(side="left", padx=2)
        ttk.Button(bar, text="Export fixed listing",
                   command=self.export_fixed).pack(side="left", padx=2)

        form = ttk.Frame(self, padding=(10, 0, 10, 5))
        form.pack(fill="x")
        ttk.Label(form, text="Title:").grid(row=0, column=0, sticky="e")
        self.title_entry = ttk.Entry(form, width=110)
        self.title_entry.grid(row=0, column=1, sticky="we", padx=4)
        self.media_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(form, text="Media product (books/music/video)",
                        variable=self.media_var).grid(row=0, column=2)
        ttk.Label(form, text="Brand:").grid(row=1, column=0, sticky="e")
        self.brand_entry = ttk.Entry(form, width=40)
        self.brand_entry.grid(row=1, column=1, sticky="w", padx=4)
        ttk.Label(form, text="Item Highlights:").grid(row=2, column=0,
                                                      sticky="e")
        self.highlights_entry = ttk.Entry(form, width=110)
        self.highlights_entry.grid(row=2, column=1, sticky="we", padx=4)
        ttk.Label(form, text="Bullets (one per line):").grid(
            row=3, column=0, sticky="ne")
        self.bullets_text = tk.Text(form, height=5, width=110)
        self.bullets_text.grid(row=3, column=1, sticky="we", padx=4)
        ttk.Label(form, text="Description:").grid(row=4, column=0,
                                                  sticky="ne")
        self.desc_text = tk.Text(form, height=3, width=110)
        self.desc_text.grid(row=4, column=1, sticky="we", padx=4)
        ttk.Label(form, text="Search Terms:").grid(row=5, column=0,
                                                   sticky="e")
        self.terms_entry = ttk.Entry(form, width=110)
        self.terms_entry.grid(row=5, column=1, sticky="we", padx=4)
        form.columnconfigure(1, weight=1)

        keybar = ttk.Frame(self, padding=(10, 0, 10, 5))
        keybar.pack(fill="x")
        ttk.Label(keybar, text="Licence key:").pack(side="left")
        self.key_entry = ttk.Entry(keybar, width=24)
        self.key_entry.pack(side="left", padx=4)
        ttk.Button(keybar, text="Activate Pro",
                   command=self.activate).pack(side="left", padx=2)
        ttk.Label(keybar, text="Pro $9.99 one-time — all 30 checks, "
                  "full auto-fix.").pack(side="left", padx=8)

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

        self.status = ttk.Label(self, text="Import a listing file, load "
                                "a sample, or paste a listing above.",
                                padding=(10, 0, 10, 8))
        self.status.pack(fill="x")

    # ------------------------------------------------------------------
    def _read_form(self):
        bullets = [ln.strip() for ln in
                   self.bullets_text.get("1.0", "end").split("\n")]
        return {"title": self.title_entry.get(),
                "brand": self.brand_entry.get(),
                "highlights": self.highlights_entry.get(),
                "bullets": [b for b in bullets if b],
                "description": self.desc_text.get("1.0", "end").strip(),
                "search_terms": self.terms_entry.get(),
                "media": self.media_var.get()}

    def _fill_form(self, listing):
        self.listing = listing
        for entry, value in ((self.title_entry, listing["title"]),
                             (self.brand_entry, listing["brand"]),
                             (self.highlights_entry, listing["highlights"]),
                             (self.terms_entry, listing["search_terms"])):
            entry.delete(0, "end")
            entry.insert(0, value)
        self.bullets_text.delete("1.0", "end")
        self.bullets_text.insert("1.0", "\n".join(listing["bullets"]))
        self.desc_text.delete("1.0", "end")
        self.desc_text.insert("1.0", listing["description"])
        self.media_var.set(listing["media"])

    def _set_listing(self, listing, label):
        self.fixed = None
        self._fill_form(listing)
        self.run_checks()
        self.status.config(text=f"Loaded {label}.")

    def import_file(self):
        path = filedialog.askopenfilename(
            title="Open listing file",
            filetypes=[("Listing files", "*.txt"),
                       ("All files", "*.*")])
        if not path:
            return
        with open(path, encoding="utf-8", errors="replace") as fh:
            self._set_listing(amazon_qa.parse_listing(fh.read()),
                              os.path.basename(path))

    def load_sample(self, name):
        path = resource_path(os.path.join("samples", name))
        if not os.path.exists(path):
            messagebox.showerror("Missing sample",
                                 f"Sample file not found:\n{path}")
            return
        with open(path, encoding="utf-8") as fh:
            self._set_listing(amazon_qa.parse_listing(fh.read()), name)

    def run_checks(self):
        listing = self._read_form()
        rows = amazon_qa.check_listing(listing)
        visible = [r for r in rows
                   if self.pro or r["code"] in amazon_qa.FREE_CHECKS]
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
        scope = "all 30 checks" if self.pro else "10 free checks"
        self.status.config(
            text=f"{scope}: {fails} failed, {warns} warnings. "
                 + ("" if self.pro else
                    "Upgrade to Pro to see all 30 checks."))

    def run_fix(self, quiet=False):
        listing = self._read_form()
        if not listing["title"] and not listing["bullets"]:
            if not quiet:
                messagebox.showinfo("Nothing to fix",
                                    "Enter a listing first.")
            return
        self.fixed, applied = amazon_qa.fix_listing(listing,
                                                    full=self.pro)
        self._fill_form(self.fixed)
        self.run_checks()
        self.status.config(
            text=("Fixed: " + "; ".join(applied)) if applied
            else "Nothing to fix — the listing already passes.")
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
            title="Save fixed listing",
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt")],
            initialfile="listing_fixed.txt")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(amazon_qa.render_listing(self.fixed))
        self.status.config(text=f"Saved fixed listing: {path}")

    def activate(self):
        key = self.key_entry.get()
        if validate_key(key):
            self.pro = True
            self.pro_label.config(text="PRO version — unlocked")
            self.fix_btn.config(text="Auto-fix (full)")
            self.run_checks()
            self.status.config(text="Pro unlocked. All 30 checks and "
                               "full auto-fix enabled.")
        else:
            messagebox.showerror("Invalid key",
                                 "That licence key is not valid.")

    # ------------------------------------------------------------------
    def _demo(self, mode):
        if mode == "good":
            self.load_sample("sample_good.txt")
        elif mode == "bad":
            self.load_sample("sample_bad.txt")
        elif mode == "pro":
            self.pro = True
            self.pro_label.config(text="PRO version — unlocked")
            self.fix_btn.config(text="Auto-fix (full)")
            self.load_sample("sample_bad.txt")
            self.run_fix(quiet=True)
            self.status.config(text="Pro: mechanical issues fixed; "
                               "3 issues still need a human decision.")
        self.update_idletasks()


def main():
    demo = None
    if len(sys.argv) > 2 and sys.argv[1] == "--screenshot":
        demo = sys.argv[2]
    app = App(demo=demo)
    app.mainloop()


if __name__ == "__main__":
    main()
