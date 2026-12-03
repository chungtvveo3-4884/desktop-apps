#!/usr/bin/env python3
"""Seller Toolkit — one app, eight seller tools (v1.0.0).

A bundle of the seller tools already shipped as separate apps, in one
window with one licence key:

  * Amazon Listing QA Checker  (30 checks A01-A30)
  * eBay Listing QA Checker    (30 checks E01-E30)
  * Etsy Listing QA Checker    (36 checks, engine + desktop checks)
  * Shopify Product QA Checker (35 checks S01-S35)
  * Marketplace Image Resizer  (5 presets, 10 checks R01-R10)
  * CSV Splitter & Cleaner     (12 checks C01-C12)
  * Offline Invoice Generator  (PDF invoices, 3 templates)
  * Etsy Shop Profit Calculator (US fee table, breakeven, target margin)

NO engine is rewritten here. Each engine file is copied verbatim from
its original app folder (see BUILD_REPORT.md for the source of every
file); only the GUI is new. Every tool keeps exactly the Free/Pro
limits and the honest limits of the app it came from.

Pricing: the app is free on the Store. Free tier = each tool at its
original Free level (10 core QA checks, Amazon image preset, Generic
CSV preset, 3 invoices/month, 1 Etsy calculation at a time). Pro
($24.99 one-time, one key unlocks ALL eight tools) = every check,
every preset, full auto-fix, batch folders, all invoice templates,
scenarios and 3-price compare.

One Pro key costs $24.99 instead of $77.92 for the eight apps bought
separately. The separate apps keep selling on their own; this bundle
is for sellers who want the whole set at once.

Licence: an offline key file (licence.txt next to the app). A key
looks like SELLTOOL-XXXXXXXX (8 hex chars, digit sum a multiple of
16). Test key (screenshots only, never ship): SELLTOOL-00000000.

Run:
    python app.py            (needs Python 3.8+; tkinter is stdlib)
    python app.py --screenshot good|bad|pro   (Store screenshots)

Build a Windows .exe with PyInstaller, then package MSIX — see
README.md. Note for packaging: the finished app is big (~60-70 MB
MSIX) because it bundles Pillow + reportlab + eight engines.
"""

import os
import re
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import amazon_qa  # noqa: E402
import csv_splitter  # noqa: E402
import ebay_qa  # noqa: E402
import etsy_calc  # noqa: E402
import etsy_desktop  # noqa: E402
import image_resizer  # noqa: E402
import invoice_gen  # noqa: E402
import shopify_qa  # noqa: E402

APP_TITLE = "Seller Toolkit"
APP_VERSION = "1.0.0"
PRO_PRICE = "$24.99"
LICENCE_FILE = "licence.txt"

KEY_RE = re.compile(r"^SELLTOOL-([0-9A-F]{8})$")
TEST_KEY = "SELLTOOL-00000000"

FOOTER = ("Seller Toolkit bundles the eight seller tools into one app "
          "with one Pro key ($24.99 one-time, instead of $77.92 bought "
          "separately). Each tool keeps the limits of the app it came "
          "from — see the footer of each tab. Everything runs offline; "
          "your files never leave your computer. No account, no "
          "subscription.")


def validate_key(key):
    """SELLTOOL-XXXXXXXX (8 hex chars), digit sum a multiple of 16."""
    if not key:
        return False
    m = KEY_RE.match(key.strip().upper())
    if not m:
        return False
    return sum(int(c, 16) for c in m.group(1)) % 16 == 0


def licence_dir():
    if getattr(sys, "frozen", False):  # PyInstaller .exe
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def find_licence(base_dir=None):
    path = os.path.join(base_dir or licence_dir(), LICENCE_FILE)
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    return None


def is_pro(base_dir=None):
    return validate_key(find_licence(base_dir))


def resource_path(name):
    """Find a bundled file: next to the script, the exe, or cwd."""
    here = os.path.dirname(os.path.abspath(__file__))
    for base in (here, os.getcwd(), getattr(sys, "_MEIPASS", here)):
        path = os.path.join(base, name)
        if os.path.exists(path):
            return path
    return os.path.join(here, name)


# ------------------------------------------------------------------ shared
# The Details column of the checks table is short on purpose (the same
# defect class caught on Image Resizer / Shopify QA: the column ran off
# the 1280 px window). Full detail goes in the line under the table.

DETAIL_CELL_LIMIT = 62


def shorten_details(text, limit=DETAIL_CELL_LIMIT):
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return (cut or text[:limit]) + " \u2026"


def short_status(text, limit=150):
    """One status line, cut at a word boundary so it stays inside the
    1280 px window."""
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return (cut or text[:limit]) + " \u2026"


def display_details(row):
    msgs = row.get("messages") or ([row["message"]] if row.get("message")
                                   else [])
    text = "; ".join(msgs[:2])
    if len(msgs) > 2:
        text += f" (+{len(msgs) - 2} more)"
    return text


class ResultsTable:
    """Checks table + full-detail line. Shared by every QA-ish tab."""

    COLUMNS = ("code", "severity", "check", "status", "details")
    WIDTHS = {"code": 55, "severity": 80, "check": 330, "status": 65,
              "details": 410}

    def __init__(self, parent, height=11):
        self.tree = ttk.Treeview(parent, columns=self.COLUMNS,
                                 show="headings", height=height)
        for col in self.COLUMNS:
            self.tree.heading(col, text=col.capitalize())
            self.tree.column(col, width=self.WIDTHS[col], stretch=False)
        self.tree.pack(fill="both", expand=True, padx=10, pady=4)
        self.tree.tag_configure("FAIL", foreground="#b00020")
        self.tree.tag_configure("WARN", foreground="#8a6d00")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.detail = ttk.Label(parent, text="", wraplength=1240,
                                padding=(10, 0, 10, 4))
        self.detail.pack(fill="x")
        self._rows = []

    def fill(self, rows):
        for item in self.tree.get_children():
            self.tree.delete(item)
        self._rows = rows
        for row in rows:
            self.tree.insert("", "end", values=(
                row["code"], row.get("severity", "INFO"),
                row.get("title") or row.get("label", ""),
                row["status"], shorten_details(display_details(row))),
                tags=(row["status"],))
        # Default-select first FAIL, else first WARN, else first row.
        children = self.tree.get_children()
        pick = None
        for item in children:
            if self.tree.set(item, "status") == "FAIL":
                pick = item
                break
        if pick is None:
            for item in children:
                if self.tree.set(item, "status") == "WARN":
                    pick = item
                    break
        if pick is None and children:
            pick = children[0]
        if pick:
            self.tree.selection_set(pick)
            self._show(pick)

    def _on_select(self, _event=None):
        sel = self.tree.selection()
        if sel:
            self._show(sel[0])

    def _show(self, item):
        idx = self.tree.index(item)
        row = self._rows[idx]
        detail = display_details(row) or "No problem found."
        self.detail.config(text=f"{row['code']} — {detail}")


def counts(rows):
    fails = sum(1 for r in rows if r["status"] == "FAIL")
    warns = sum(1 for r in rows if r["status"] == "WARN")
    return fails, warns

# ------------------------------------------------------------------ QA tabs

class ListingQATab(ttk.Frame):
    """Amazon / eBay listing QA tab. Both engines share the same API:
    blank_listing() / parse_listing(text) / check_listing(listing) /
    fix_listing(listing, full=pro) / render_listing(listing), rows are
    {code, severity, title, status, messages}."""

    def __init__(self, parent, app, engine, name, total, free_note,
                 pro_note):
        super().__init__(parent)
        self.app = app
        self.engine = engine
        self.name = name
        self.total = total
        self.free_note = free_note
        self.pro_note = pro_note
        self.listing = engine.blank_listing()
        self.fixed = None
        self._build()

    # -- form fields differ per engine; filled in by _build_form -------
    def _build_form(self, form):
        raise NotImplementedError

    def _read_form(self):
        raise NotImplementedError

    def _fill_form(self, listing):
        raise NotImplementedError

    # -- shared ---------------------------------------------------------
    def _build(self):
        bar = ttk.Frame(self, padding=(10, 8, 10, 4))
        bar.pack(fill="x")
        ttk.Button(bar, text="Import listing file",
                   command=self.import_file).pack(side="left", padx=2)
        ttk.Button(bar, text="Load sample (good)",
                   command=lambda: self.load_sample("good")
                   ).pack(side="left", padx=2)
        ttk.Button(bar, text="Load sample (bad)",
                   command=lambda: self.load_sample("bad")
                   ).pack(side="left", padx=2)
        ttk.Button(bar, text="Check",
                   command=self.run_checks).pack(side="left", padx=2)
        self.fix_btn = ttk.Button(bar, text="Auto-fix (basic)",
                                  command=self.run_fix)
        self.fix_btn.pack(side="left", padx=2)
        ttk.Button(bar, text="Export fixed listing",
                   command=self.export_fixed).pack(side="left", padx=2)

        form = ttk.Frame(self, padding=(10, 0, 10, 4))
        form.pack(fill="x")
        form.columnconfigure(1, weight=1)
        self._build_form(form)

        self.table = ResultsTable(self, height=9)
        self.scope = ttk.Label(self, text="", padding=(10, 0, 10, 2))
        self.scope.pack(fill="x")
        self.status = ttk.Label(
            self, text="Import a listing file, load a sample, or fill "
                       "in the form above.", padding=(10, 0, 10, 6))
        self.status.pack(fill="x")
        self.refresh_tier()

    def refresh_tier(self):
        pro = self.app.pro
        self.fix_btn.config(text=("Auto-fix (full)" if pro
                                  else "Auto-fix (basic)"))
        self.scope.config(text=(self.pro_note if pro else self.free_note))

    def _set_listing(self, listing, label):
        self.fixed = None
        self._fill_form(listing)
        self.run_checks()
        self.status.config(text=f"Loaded {label}.")

    def import_file(self):
        path = filedialog.askopenfilename(
            title="Open listing file",
            filetypes=[("Listing files", "*.txt"), ("All files", "*.*")])
        if not path:
            return
        with open(path, encoding="utf-8", errors="replace") as fh:
            self._set_listing(self.engine.parse_listing(fh.read()),
                              os.path.basename(path))

    def load_sample(self, kind):
        name = f"{self.name.lower()}_{kind}.txt"
        path = resource_path(os.path.join("samples", name))
        if not os.path.exists(path):
            messagebox.showerror("Missing sample",
                                 f"Sample file not found:\n{path}")
            return
        with open(path, encoding="utf-8") as fh:
            self._set_listing(self.engine.parse_listing(fh.read()), name)

    def run_checks(self):
        listing = self._read_form()
        rows = self.engine.check_listing(listing)
        visible = [r for r in rows if self.app.pro
                   or r["code"] in self.engine.FREE_CHECKS]
        self.table.fill(visible)
        fails, warns = counts(visible)
        scope = (f"all {self.total} checks" if self.app.pro
                 else f"{len(self.engine.FREE_CHECKS)} free checks")
        self.status.config(
            text=f"{scope}: {fails} failed, {warns} warnings. "
                 + ("" if self.app.pro else
                    "Upgrade to Pro to see all "
                    f"{self.total} checks."))

    def run_fix(self, quiet=False):
        listing = self._read_form()
        if not listing["title"]:
            if not quiet:
                messagebox.showinfo("Nothing to fix", "Enter a title first.")
            return
        self.fixed, applied = self.engine.fix_listing(
            listing, full=self.app.pro)
        self._fill_form(self.fixed)
        self.run_checks()
        fixed_text = ("Fixed: " + "; ".join(applied)) if applied \
            else "Nothing to fix — the listing already passes."
        self.status.config(text=short_status(fixed_text))
        if not quiet:
            messagebox.showinfo(
                "Auto-fix", "\n".join(applied) if applied
                else "Nothing to fix.")

    def export_fixed(self):
        if not self.fixed:
            messagebox.showinfo("Nothing to export", "Run Auto-fix first.")
            return
        path = filedialog.asksaveasfilename(
            title="Save fixed listing", defaultextension=".txt",
            filetypes=[("Text files", "*.txt")],
            initialfile="listing_fixed.txt")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(self.engine.render_listing(self.fixed))
        self.status.config(text=f"Saved fixed listing: {path}")


class AmazonTab(ListingQATab):
    def __init__(self, parent, app):
        super().__init__(
            parent, app, amazon_qa, "amazon", 30,
            "Free: 10 core title/highlights checks, basic fix "
            "(removes banned characters).",
            "Pro: all 30 checks + full auto-fix + export.")

    def _build_form(self, form):
        ttk.Label(form, text="Title:").grid(row=0, column=0, sticky="e")
        self.title_entry = ttk.Entry(form, width=100)
        self.title_entry.grid(row=0, column=1, sticky="we", padx=4)
        self.media_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(form, text="Media product (books/music/video)",
                        variable=self.media_var).grid(row=0, column=2)
        ttk.Label(form, text="Brand:").grid(row=1, column=0, sticky="e")
        self.brand_entry = ttk.Entry(form, width=40)
        self.brand_entry.grid(row=1, column=1, sticky="w", padx=4)
        ttk.Label(form, text="Item Highlights:").grid(row=2, column=0,
                                                      sticky="e")
        self.highlights_entry = ttk.Entry(form, width=100)
        self.highlights_entry.grid(row=2, column=1, sticky="we", padx=4)
        ttk.Label(form, text="Bullets (one per line):").grid(
            row=3, column=0, sticky="ne")
        self.bullets_text = tk.Text(form, height=4, width=100)
        self.bullets_text.grid(row=3, column=1, sticky="we", padx=4)
        ttk.Label(form, text="Description:").grid(row=4, column=0,
                                                  sticky="ne")
        self.desc_text = tk.Text(form, height=3, width=100)
        self.desc_text.grid(row=4, column=1, sticky="we", padx=4)
        ttk.Label(form, text="Search Terms:").grid(row=5, column=0,
                                                   sticky="e")
        self.terms_entry = ttk.Entry(form, width=100)
        self.terms_entry.grid(row=5, column=1, sticky="we", padx=4)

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


class EbayTab(ListingQATab):
    def __init__(self, parent, app):
        super().__init__(
            parent, app, ebay_qa, "ebay", 30,
            "Free: 10 core title checks, basic fix (removes '?' and "
            "decorative symbols).",
            "Pro: all 30 checks + full auto-fix + export.")

    @staticmethod
    def _int_entry(entry):
        try:
            return int(entry.get().strip())
        except (ValueError, AttributeError):
            return 0

    def _build_form(self, form):
        ttk.Label(form, text="Title:").grid(row=0, column=0, sticky="e")
        self.title_entry = ttk.Entry(form, width=100)
        self.title_entry.grid(row=0, column=1, sticky="we", padx=4)
        ttk.Label(form, text="Subtitle:").grid(row=1, column=0, sticky="e")
        self.subtitle_entry = ttk.Entry(form, width=100)
        self.subtitle_entry.grid(row=1, column=1, sticky="we", padx=4)
        ttk.Label(form, text="Brand:").grid(row=2, column=0, sticky="e")
        self.brand_entry = ttk.Entry(form, width=40)
        self.brand_entry.grid(row=2, column=1, sticky="w", padx=4)
        ttk.Label(form, text="Category:").grid(row=3, column=0, sticky="e")
        self.category_entry = ttk.Entry(form, width=100)
        self.category_entry.grid(row=3, column=1, sticky="we", padx=4)
        ttk.Label(form, text="Item Specifics (Key: Value per line):").grid(
            row=4, column=0, sticky="ne")
        self.specifics_text = tk.Text(form, height=3, width=100)
        self.specifics_text.grid(row=4, column=1, sticky="we", padx=4)
        ttk.Label(form, text="Description:").grid(row=5, column=0,
                                                  sticky="ne")
        self.desc_text = tk.Text(form, height=3, width=100)
        self.desc_text.grid(row=5, column=1, sticky="we", padx=4)
        row = ttk.Frame(form)
        row.grid(row=6, column=1, sticky="w", pady=2)
        ttk.Label(row, text="Photos:").pack(side="left")
        self.photos_entry = ttk.Entry(row, width=5)
        self.photos_entry.pack(side="left", padx=2)
        ttk.Label(row, text="Photo longest side (px):").pack(side="left")
        self.photo_px_entry = ttk.Entry(row, width=6)
        self.photo_px_entry.pack(side="left", padx=2)
        ttk.Label(row, text="Price ($):").pack(side="left")
        self.price_entry = ttk.Entry(row, width=10)
        self.price_entry.pack(side="left", padx=2)
        check = ttk.Frame(form)
        check.grid(row=7, column=1, sticky="w")
        self.returns_var = tk.BooleanVar(value=False)
        self.handling_var = tk.BooleanVar(value=False)
        self.bg_var = tk.BooleanVar(value=True)
        self.text_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(check, text="Return policy set",
                        variable=self.returns_var).pack(side="left", padx=4)
        ttk.Checkbutton(check, text="Handling time set",
                        variable=self.handling_var).pack(side="left", padx=4)
        ttk.Checkbutton(check, text="Photo background white",
                        variable=self.bg_var).pack(side="left", padx=4)
        ttk.Checkbutton(check, text="Photo has text",
                        variable=self.text_var).pack(side="left", padx=4)

    def _read_form(self):
        specifics = []
        for ln in self.specifics_text.get("1.0", "end").split("\n"):
            ln = ln.strip()
            if not ln:
                continue
            if ":" in ln:
                key, _, value = ln.partition(":")
                specifics.append((key.strip(), value.strip()))
            else:
                specifics.append((ln, ""))
        return {"title": self.title_entry.get(),
                "subtitle": self.subtitle_entry.get(),
                "brand": self.brand_entry.get(),
                "category": self.category_entry.get(),
                "specifics": specifics,
                "description": self.desc_text.get("1.0", "end").strip(),
                "photos": self._int_entry(self.photos_entry),
                "photo_px": self._int_entry(self.photo_px_entry),
                "photo_bg_white": self.bg_var.get(),
                "photo_text": self.text_var.get(),
                "returns_set": self.returns_var.get(),
                "handling_set": self.handling_var.get(),
                "price": self.price_entry.get()}

    def _fill_form(self, listing):
        self.listing = listing
        for entry, value in ((self.title_entry, listing["title"]),
                             (self.subtitle_entry, listing["subtitle"]),
                             (self.brand_entry, listing["brand"]),
                             (self.category_entry, listing["category"]),
                             (self.photos_entry, str(listing["photos"])),
                             (self.photo_px_entry,
                              str(listing["photo_px"])),
                             (self.price_entry, listing["price"])):
            entry.delete(0, "end")
            entry.insert(0, value)
        self.specifics_text.delete("1.0", "end")
        self.specifics_text.insert(
            "1.0", "\n".join(f"{k}: {v}" for k, v in
                             listing["specifics"]))
        self.desc_text.delete("1.0", "end")
        self.desc_text.insert("1.0", listing["description"])
        self.returns_var.set(listing["returns_set"])
        self.handling_var.set(listing["handling_set"])
        self.bg_var.set(listing["photo_bg_white"])
        self.text_var.set(listing["photo_text"])


class EtsyTab(ttk.Frame):
    """Etsy Listing QA: engine (31 checks) + 5 desktop checks = 36.
    Rows are {code, label, status, message}; severity is derived."""

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.images = []
        bar = ttk.Frame(self, padding=(10, 8, 10, 4))
        bar.pack(fill="x")
        ttk.Button(bar, text="Import listing file",
                   command=self.import_file).pack(side="left", padx=2)
        ttk.Button(bar, text="Load sample (good)",
                   command=lambda: self.load_sample("good")
                   ).pack(side="left", padx=2)
        ttk.Button(bar, text="Load sample (bad)",
                   command=lambda: self.load_sample("bad")
                   ).pack(side="left", padx=2)
        ttk.Button(bar, text="Check",
                   command=self.run_checks).pack(side="left", padx=2)
        ttk.Button(bar, text="Add listing images",
                   command=self.add_images).pack(side="left", padx=2)
        ttk.Button(bar, text="Clear images",
                   command=self.clear_images).pack(side="left", padx=2)
        ttk.Label(bar, text="Paste a listing (Title:/Tags:/Price:/"
                            "... lines, then Description:)."
                  ).pack(side="left", padx=8)
        self.text = tk.Text(self, height=8, width=120)
        self.text.pack(fill="x", padx=10, pady=4)
        self.table = ResultsTable(self, height=9)
        self.scope = ttk.Label(
            self, text="Free: 10 core hard-rule checks. Pro: all 36 "
                       "checks (incl. image size, risky words, link "
                       "liveness).", padding=(10, 0, 10, 2))
        self.scope.pack(fill="x")
        self.status = ttk.Label(
            self, text="Paste a listing, import a file, or load a "
                       "sample.", padding=(10, 0, 10, 6))
        self.status.pack(fill="x")

    def refresh_tier(self):
        pro = self.app.pro
        self.scope.config(
            text=("Pro: all 36 checks (incl. image size, risky words, "
                  "link liveness)." if pro else
                  "Free: 10 core hard-rule checks. Pro: all 36 checks "
                  "(incl. image size, risky words, link liveness)."))

    def _set_text(self, text, label):
        self.text.delete("1.0", "end")
        self.text.insert("1.0", text)
        self.run_checks()
        self.status.config(text=f"Loaded {label}.")

    def import_file(self):
        path = filedialog.askopenfilename(
            title="Open listing file",
            filetypes=[("Listing files", "*.txt"), ("All files", "*.*")])
        if not path:
            return
        with open(path, encoding="utf-8", errors="replace") as fh:
            self._set_text(fh.read(), os.path.basename(path))

    def load_sample(self, kind):
        path = resource_path(os.path.join("samples", f"etsy_{kind}.txt"))
        if not os.path.exists(path):
            messagebox.showerror("Missing sample",
                                 f"Sample file not found:\n{path}")
            return
        with open(path, encoding="utf-8") as fh:
            self._set_text(fh.read(), f"etsy_{kind}.txt")

    def add_images(self):
        paths = filedialog.askopenfilenames(
            title="Add listing images",
            filetypes=[("Images", "*.jpg *.jpeg *.png *.webp"),
                       ("All files", "*.*")])
        if paths:
            self.images.extend(paths)
            self.status.config(
                text=f"{len(self.images)} image(s) added "
                     "(checked by X01/X05 in Pro).")

    def clear_images(self):
        self.images = []
        self.status.config(text="Images cleared.")

    def run_checks(self):
        text = self.text.get("1.0", "end")
        if not text.strip():
            messagebox.showinfo("Nothing to check",
                                "Paste a listing first.")
            return
        rows = etsy_desktop.run_checks(text, images=self.images,
                                       pro=self.app.pro)
        sev = {"FAIL": "ERROR", "WARN": "WARNING", "PASS": "INFO",
               "INFO": "INFO"}
        table_rows = [{"code": r["code"], "severity": sev[r["status"]],
                       "label": r["label"], "status": r["status"],
                       "message": r["message"]} for r in rows]
        self.table.fill(table_rows)
        passed, total, errors, warnings = etsy_desktop.score(rows)
        scope = ("all 36 checks" if self.app.pro else "10 free checks")
        self.status.config(
            text=f"{scope}: {passed}/{total} passed, {errors} failed, "
                 f"{warnings} warnings. "
                 + ("" if self.app.pro else
                    "Upgrade to Pro to see all 36 checks."))


class ShopifyTab(ttk.Frame):
    """Shopify Product QA: CSV-file based. Same row shape as Amazon."""

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.model = None
        bar = ttk.Frame(self, padding=(10, 8, 10, 4))
        bar.pack(fill="x")
        ttk.Button(bar, text="Open CSV file",
                   command=self.open_file).pack(side="left", padx=2)
        ttk.Button(bar, text="Load sample (good)",
                   command=lambda: self.load_sample("good")
                   ).pack(side="left", padx=2)
        ttk.Button(bar, text="Load sample (bad)",
                   command=lambda: self.load_sample("bad")
                   ).pack(side="left", padx=2)
        ttk.Button(bar, text="Check",
                   command=self.run_checks).pack(side="left", padx=2)
        self.fix_btn = ttk.Button(bar, text="Auto-fix (basic)",
                                  command=self.run_fix)
        self.fix_btn.pack(side="left", padx=2)
        ttk.Button(bar, text="Export fixed CSV",
                   command=self.export_fixed).pack(side="left", padx=2)
        ttk.Button(bar, text="Batch folder (Pro)",
                   command=self.run_batch).pack(side="left", padx=2)
        self.table = ResultsTable(self, height=10)
        self.scope = ttk.Label(self, text="", padding=(10, 0, 10, 2))
        self.scope.pack(fill="x")
        self.status = ttk.Label(
            self, text="Open a Shopify products export CSV or load a "
                       "sample.", padding=(10, 0, 10, 6))
        self.status.pack(fill="x")
        self.refresh_tier()

    def refresh_tier(self):
        pro = self.app.pro
        self.fix_btn.config(text=("Auto-fix (full)" if pro
                                  else "Auto-fix (basic)"))
        self.scope.config(
            text=("Pro: all 35 checks + full auto-fix + batch folder."
                  if pro else
                  "Free: 10 core file/title/handle checks + basic fix."))

    def _set_model(self, model, label):
        self.model = model
        self.run_checks()
        self.status.config(text=f"Loaded {label}.")

    def open_file(self):
        path = filedialog.askopenfilename(
            title="Open Shopify products export CSV",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")])
        if not path:
            return
        with open(path, "rb") as fh:
            self._set_model(shopify_qa.parse_csv_bytes(fh.read()),
                            os.path.basename(path))

    def load_sample(self, kind):
        path = resource_path(os.path.join("samples", f"shopify_{kind}.csv"))
        if not os.path.exists(path):
            messagebox.showerror("Missing sample",
                                 f"Sample file not found:\n{path}")
            return
        with open(path, "rb") as fh:
            self._set_model(shopify_qa.parse_csv_bytes(fh.read()),
                            f"shopify_{kind}.csv")

    def run_checks(self):
        if self.model is None:
            messagebox.showinfo("Nothing to check", "Open a CSV first.")
            return
        rows = shopify_qa.check_file(self.model)
        visible = [r for r in rows if self.app.pro
                   or r["code"] in shopify_qa.FREE_CHECKS]
        self.table.fill(visible)
        fails, warns = counts(visible)
        scope = ("all 35 checks" if self.app.pro else "10 free checks")
        self.status.config(
            text=f"{scope}: {fails} failed, {warns} warnings. "
                 + ("" if self.app.pro else
                    "Upgrade to Pro to see all 35 checks."))

    def run_fix(self, quiet=False):
        if self.model is None:
            if not quiet:
                messagebox.showinfo("Nothing to fix", "Open a CSV first.")
            return
        header, fixed_rows, applied = shopify_qa.fix_file(
            self.model, full=self.app.pro)
        text = shopify_qa.render_csv(header, fixed_rows)
        self.model = shopify_qa.parse_csv_bytes(text.encode("utf-8"))
        self.run_checks()
        fixed_text = ("Fixed: " + "; ".join(applied)) if applied \
            else "Nothing to fix — the file already passes."
        self.status.config(text=short_status(fixed_text))
        if not quiet:
            messagebox.showinfo(
                "Auto-fix", "\n".join(applied) if applied
                else "Nothing to fix.")

    def export_fixed(self):
        if self.model is None:
            messagebox.showinfo("Nothing to export", "Open a CSV first.")
            return
        path = filedialog.asksaveasfilename(
            title="Save fixed CSV", defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile="products_fixed.csv")
        if not path:
            return
        header, fixed_rows, _ = shopify_qa.fix_file(
            self.model, full=self.app.pro)
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(shopify_qa.render_csv(header, fixed_rows))
        self.status.config(text=f"Saved fixed CSV: {path}")

    def run_batch(self):
        if not self.app.pro:
            messagebox.showinfo(
                "Pro feature",
                "Batch folder is a Pro feature ($24.99 one-time).\n"
                "Activate Pro with a licence key first.")
            return
        folder = filedialog.askdirectory(title="Pick a folder of CSVs")
        if not folder:
            return
        done = 0
        for name in sorted(os.listdir(folder)):
            if not name.lower().endswith(".csv"):
                continue
            path = os.path.join(folder, name)
            with open(path, "rb") as fh:
                model = shopify_qa.parse_csv_bytes(fh.read())
            header, fixed_rows, _ = shopify_qa.fix_file(model, full=True)
            out = os.path.join(folder, name.rsplit(".", 1)[0]
                               + "_fixed.csv")
            with open(out, "w", encoding="utf-8", newline="") as fh:
                fh.write(shopify_qa.render_csv(header, fixed_rows))
            done += 1
        self.status.config(text=f"Batch done: {done} file(s) fixed.")

# ------------------------------------------------------------------ Images

class ImageTab(ttk.Frame):
    """Marketplace Image Resizer: 5 presets, 10 checks R01-R10."""

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.files = []
        self.current = None
        bar = ttk.Frame(self, padding=(10, 8, 10, 4))
        bar.pack(fill="x")
        ttk.Button(bar, text="Open image",
                   command=self.open_image).pack(side="left", padx=2)
        ttk.Button(bar, text="Open folder (batch)",
                   command=self.open_folder).pack(side="left", padx=2)
        ttk.Button(bar, text="Load sample (good)",
                   command=lambda: self.load_sample("image_good.png")
                   ).pack(side="left", padx=2)
        ttk.Button(bar, text="Load sample (bad)",
                   command=lambda: self.load_sample("image_bad.png")
                   ).pack(side="left", padx=2)
        ttk.Label(bar, text="Preset:").pack(side="left", padx=(10, 2))
        self.preset_var = tk.StringVar(value="Amazon")
        self.preset_menu = ttk.OptionMenu(
            bar, self.preset_var, "Amazon", *image_resizer.PRESET_ORDER,
            command=lambda _v: self.run_checks())
        self.preset_menu.pack(side="left", padx=2)
        self.exif_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text="Keep EXIF (Pro)",
                        variable=self.exif_var).pack(side="left", padx=6)
        ttk.Button(bar, text="Check",
                   command=self.run_checks).pack(side="left", padx=2)
        self.export_btn = ttk.Button(
            bar, text="Export selected presets",
            command=self.export_selected)
        self.export_btn.pack(side="left", padx=2)

        mid = ttk.Frame(self, padding=(10, 0, 10, 4))
        mid.pack(fill="x")
        ttk.Label(mid, text="Images:").pack(side="left")
        self.file_label = ttk.Label(mid, text="No image loaded.")
        self.file_label.pack(side="left", padx=6)
        self.listbox = tk.Listbox(mid, height=3, width=100)
        self.listbox.pack(fill="x", padx=10, pady=2)
        self.listbox.bind("<<ListboxSelect>>", self._on_pick)

        self.table = ResultsTable(self, height=9)
        self.scope = ttk.Label(self, text="", padding=(10, 0, 10, 2))
        self.scope.pack(fill="x")
        self.status = ttk.Label(
            self, text="Open an image or a folder, pick a preset, "
                       "press Check.", padding=(10, 0, 10, 6))
        self.status.pack(fill="x")
        self.refresh_tier()

    def refresh_tier(self):
        pro = self.app.pro
        presets = (image_resizer.PRESET_ORDER if pro
                   else image_resizer.FREE_PRESETS)
        menu = self.preset_menu["menu"]
        menu.delete(0, "end")
        for name in presets:
            menu.add_command(label=name, command=tk._setit(
                self.preset_var, name, lambda _v=name: self.run_checks()))
        if self.preset_var.get() not in presets:
            self.preset_var.set(presets[0])
        self.scope.config(
            text=("Pro: all 5 presets + batch folder + EXIF keep/strip."
                  if pro else
                  "Free: Amazon preset only, max 3 images per run, "
                  "EXIF always stripped."))

    def _set_files(self, files, label):
        self.files = files
        self.listbox.delete(0, "end")
        for path in files:
            self.listbox.insert("end", os.path.basename(path))
        if files:
            self.listbox.selection_set(0)
            self.current = files[0]
        self.file_label.config(text=label)
        self.run_checks()

    def open_image(self):
        paths = filedialog.askopenfilenames(
            title="Open image(s)",
            filetypes=[("Images", "*.jpg *.jpeg *.png *.webp *.tif "
                        "*.tiff *.bmp"), ("All files", "*.*")])
        if paths:
            self._set_files(list(paths), f"{len(paths)} image(s) loaded.")

    def open_folder(self):
        folder = filedialog.askdirectory(title="Pick a folder of images")
        if not folder:
            return
        files = image_resizer.list_images(folder)
        if not files:
            messagebox.showinfo("No images",
                                "No image files found in that folder.")
            return
        self._set_files(files, f"{len(files)} image(s) in {folder}.")

    def load_sample(self, name):
        path = resource_path(os.path.join("samples", name))
        if not os.path.exists(path):
            messagebox.showerror("Missing sample",
                                 f"Sample file not found:\n{path}")
            return
        self._set_files([path], name)

    def _on_pick(self, _event=None):
        sel = self.listbox.curselection()
        if sel:
            self.current = self.files[sel[0]]
            self.run_checks()

    def run_checks(self):
        if not self.current:
            return
        try:
            info = image_resizer.analyze_image(self.current)
        except Exception as exc:  # unreadable / corrupt file
            messagebox.showerror("Cannot open image", str(exc))
            return
        rows = image_resizer.check_image(info, self.preset_var.get())
        visible = [r for r in rows if self.app.pro
                   or r["code"] in image_resizer.FREE_CHECKS]
        self.table.fill(visible)
        fails, warns = counts(visible)
        scope = ("all 10 checks" if self.app.pro else "5 free checks")
        self.status.config(
            text=f"{os.path.basename(self.current)} — "
                 f"{info['longest']} px longest side, "
                 f"{info['size_kb']:.0f} KB — {scope}: {fails} failed, "
                 f"{warns} warnings. "
                 + ("" if self.app.pro else
                    "Upgrade to Pro to see all 10 checks."))

    def export_selected(self):
        if not self.current:
            messagebox.showinfo("Nothing to export", "Open an image first.")
            return
        if not self.app.pro and len(self.files) > image_resizer.FREE_MAX_IMAGES:
            messagebox.showinfo(
                "Free limit",
                f"Free version exports at most "
                f"{image_resizer.FREE_MAX_IMAGES} images per run.\n"
                "Upgrade to Pro for batch folders.")
            return
        out_dir = filedialog.askdirectory(title="Pick an output folder")
        if not out_dir:
            return
        presets = (image_resizer.PRESET_ORDER if self.app.pro
                   else image_resizer.FREE_PRESETS)
        keep_exif = self.exif_var.get() and self.app.pro
        targets = self.files if self.app.pro else self.files[:1]
        results = []
        for path in targets:
            results.extend(image_resizer.export_all(
                path, out_dir, presets, keep_exif=keep_exif))
        ok = sum(1 for r in results
                 if os.path.isfile(r.get("path", "")))
        self.status.config(
            text=f"Exported {ok}/{len(results)} file(s) to {out_dir}.")


# ------------------------------------------------------------------ CSV

class CsvTab(ttk.Frame):
    """CSV Splitter & Cleaner: 12 checks C01-C12, clean + split."""

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.data = None
        self.path = None
        bar = ttk.Frame(self, padding=(10, 8, 10, 4))
        bar.pack(fill="x")
        ttk.Button(bar, text="Open CSV file",
                   command=self.open_file).pack(side="left", padx=2)
        ttk.Button(bar, text="Load sample (good)",
                   command=lambda: self.load_sample("good")
                   ).pack(side="left", padx=2)
        ttk.Button(bar, text="Load sample (bad)",
                   command=lambda: self.load_sample("bad")
                   ).pack(side="left", padx=2)
        ttk.Label(bar, text="Preset:").pack(side="left", padx=(10, 2))
        self.preset_var = tk.StringVar(value="Generic")
        self.preset_menu = ttk.OptionMenu(
            bar, self.preset_var, "Generic", *csv_splitter.PRESETS,
            command=lambda _v: self.run_checks())
        self.preset_menu.pack(side="left", padx=2)
        ttk.Button(bar, text="Analyze",
                   command=self.run_checks).pack(side="left", padx=2)
        ttk.Button(bar, text="Clean & Split",
                   command=self.clean_split).pack(side="left", padx=2)
        ttk.Button(bar, text="Save report",
                   command=self.save_report).pack(side="left", padx=2)
        self.table = ResultsTable(self, height=9)
        self.report = tk.Text(self, height=8, width=120)
        self.report.pack(fill="both", expand=True, padx=10, pady=4)
        self.scope = ttk.Label(self, text="", padding=(10, 0, 10, 2))
        self.scope.pack(fill="x")
        self.status = ttk.Label(
            self, text="Open a CSV/TSV file or load a sample.",
            padding=(10, 0, 10, 6))
        self.status.pack(fill="x")
        self.refresh_tier()

    def refresh_tier(self):
        pro = self.app.pro
        presets = list(csv_splitter.PRESETS) if pro \
            else csv_splitter.FREE_PRESETS
        menu = self.preset_menu["menu"]
        menu.delete(0, "end")
        for name in presets:
            menu.add_command(label=name, command=tk._setit(
                self.preset_var, name, lambda _v=name: self.run_checks()))
        if self.preset_var.get() not in presets:
            self.preset_var.set(presets[0])
        self.scope.config(
            text=("Pro: all 12 checks + all presets + SKU dedupe + "
                  "batch folders." if pro else
                  "Free: 1 file/run, max 500 rows, Generic preset, "
                  "6 core checks."))

    def _set_data(self, data, label):
        self.data = data
        self.path = label
        self.run_checks()

    def open_file(self):
        path = filedialog.askopenfilename(
            title="Open CSV/TSV file",
            filetypes=[("CSV/TSV files", "*.csv *.tsv"),
                       ("All files", "*.*")])
        if not path:
            return
        with open(path, "rb") as fh:
            self._set_data(fh.read(), os.path.basename(path))

    def load_sample(self, kind):
        path = resource_path(os.path.join("samples", f"csv_{kind}.csv"))
        if not os.path.exists(path):
            messagebox.showerror("Missing sample",
                                 f"Sample file not found:\n{path}")
            return
        with open(path, "rb") as fh:
            self._set_data(fh.read(), f"csv_{kind}.csv")

    def run_checks(self):
        if self.data is None:
            return
        try:
            report = csv_splitter.analyze_bytes(
                self.data, self.preset_var.get(), pro=self.app.pro)
        except ValueError as exc:
            messagebox.showerror("Cannot analyse", str(exc))
            return
        rows = report["checks"]
        visible = [r for r in rows if self.app.pro
                   or r["code"] in csv_splitter.FREE_CHECKS]
        self.table.fill(visible)
        self.report.delete("1.0", "end")
        self.report.insert("1.0", csv_splitter.render_report(report))
        fails, warns = counts(visible)
        scope = ("all 12 checks" if self.app.pro else "6 free checks")
        self.status.config(
            text=f"{self.path} — {report['rows_in']} rows, "
                 f"{report['encoding']}, {scope}: {fails} failed, "
                 f"{warns} warnings. "
                 + ("" if self.app.pro else
                    "Upgrade to Pro for all 12 checks."))

    def clean_split(self):
        if self.data is None:
            messagebox.showinfo("Nothing to clean", "Open a CSV first.")
            return
        out_dir = filedialog.askdirectory(title="Pick an output folder")
        if not out_dir:
            return
        base = (os.path.splitext(self.path)[0] if self.path
                else "output")
        result, error = csv_splitter.process_bytes(
            self.data, self.preset_var.get(), pro=self.app.pro,
            out_dir=out_dir, base_name=base)
        if error:
            messagebox.showinfo("Free limit", error)
            return
        self.report.delete("1.0", "end")
        self.report.insert("1.0", csv_splitter.render_report(result))
        self.table.fill([r for r in result["checks"] if self.app.pro
                         or r["code"] in csv_splitter.FREE_CHECKS])
        self.status.config(
            text=f"Cleaned: {result['rows_in']} rows in, "
                 f"{result['rows_out']} rows out, "
                 f"{len(result['chunks'])} chunk file(s) written to "
                 f"{out_dir}.")

    def save_report(self):
        text = self.report.get("1.0", "end").strip()
        if not text:
            messagebox.showinfo("Nothing to save", "Analyze a file first.")
            return
        path = filedialog.asksaveasfilename(
            title="Save report", defaultextension=".txt",
            filetypes=[("Text files", "*.txt")],
            initialfile="csv_report.txt")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        self.status.config(text=f"Saved report: {path}")

# ------------------------------------------------------------------ Invoice

class InvoiceTab(ttk.Frame):
    """Offline Invoice Generator (compact form of the original GUI):
    customers, invoices, line items, PDF export, batch export (Pro)."""

    DATA_FILE = "data.json"

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.store = invoice_gen.load_store(
            resource_path(self.DATA_FILE))
        self.current = None  # invoice dict being edited
        self._build()

    def _save_store(self):
        invoice_gen.save_store(self.store, resource_path(self.DATA_FILE))

    def _build(self):
        top = ttk.Frame(self, padding=(10, 8, 10, 4))
        top.pack(fill="x")
        ttk.Button(top, text="New invoice",
                   command=self.new_invoice).pack(side="left", padx=2)
        ttk.Button(top, text="Save invoice",
                   command=self.save_current).pack(side="left", padx=2)
        ttk.Button(top, text="Export PDF",
                   command=self.export_pdf).pack(side="left", padx=2)
        ttk.Button(top, text="Batch export (Pro)",
                   command=self.batch_export).pack(side="left", padx=2)
        ttk.Button(top, text="Mark paid",
                   command=self.mark_paid).pack(side="left", padx=2)
        ttk.Button(top, text="Load sample store",
                   command=self.load_sample_store).pack(side="left", padx=2)

        form = ttk.Frame(self, padding=(10, 0, 10, 4))
        form.pack(fill="x")
        ttk.Label(form, text="Business:").grid(row=0, column=0, sticky="e")
        self.biz_entry = ttk.Entry(form, width=40)
        self.biz_entry.grid(row=0, column=1, sticky="w", padx=4)
        self.biz_entry.insert(0, self.store.get("business", {}).get(
            "name", ""))
        ttk.Label(form, text="Customer:").grid(row=0, column=2, sticky="e")
        self.cust_var = tk.StringVar()
        self.cust_menu = ttk.OptionMenu(form, self.cust_var, "")
        self.cust_menu.grid(row=0, column=3, sticky="w", padx=4)
        ttk.Button(form, text="New customer",
                   command=self.new_customer).grid(row=0, column=4, padx=4)
        ttk.Label(form, text="Currency:").grid(row=1, column=0, sticky="e")
        self.curr_var = tk.StringVar(value="USD")
        ttk.OptionMenu(form, self.curr_var, "USD",
                       *invoice_gen.CURRENCIES).grid(
            row=1, column=1, sticky="w", padx=4)
        ttk.Label(form, text="Tax rate (%):").grid(row=1, column=2,
                                                   sticky="e")
        self.tax_entry = ttk.Entry(form, width=8)
        self.tax_entry.grid(row=1, column=3, sticky="w", padx=4)
        self.tax_entry.insert(0, "0")
        ttk.Label(form, text="Template:").grid(row=1, column=4, sticky="e")
        self.template_var = tk.StringVar(value="classic")
        self.template_menu = ttk.OptionMenu(
            form, self.template_var, "classic", *invoice_gen.TEMPLATES)
        self.template_menu.grid(row=1, column=5, sticky="w", padx=4)

        items_bar = ttk.Frame(self, padding=(10, 0, 10, 2))
        items_bar.pack(fill="x")
        ttk.Label(items_bar, text="Line items:").pack(side="left")
        ttk.Button(items_bar, text="Add item",
                   command=self.add_item).pack(side="left", padx=4)
        ttk.Button(items_bar, text="Remove selected",
                   command=self.remove_item).pack(side="left", padx=2)
        cols = ("desc", "qty", "price", "amount")
        self.items = ttk.Treeview(self, columns=cols, show="headings",
                                  height=5)
        for col, width in (("desc", 500), ("qty", 80), ("price", 120),
                           ("amount", 120)):
            self.items.heading(col, text=col.capitalize())
            self.items.column(col, width=width, stretch=False)
        self.items.pack(fill="x", padx=10, pady=2)
        self.totals = ttk.Label(self, text="No invoice yet.",
                                padding=(10, 0, 10, 2),
                                font=("Segoe UI", 11, "bold"))
        self.totals.pack(fill="x")

        ttk.Label(self, text="Invoices:").pack(anchor="w", padx=10)
        cols2 = ("number", "customer", "date", "total", "status")
        self.inv_list = ttk.Treeview(self, columns=cols2,
                                     show="headings", height=6)
        for col, width in (("number", 110), ("customer", 300),
                           ("date", 120), ("total", 140),
                           ("status", 100)):
            self.inv_list.heading(col, text=col.capitalize())
            self.inv_list.column(col, width=width, stretch=False)
        self.inv_list.pack(fill="both", expand=True, padx=10, pady=2)
        self.inv_list.bind("<<TreeviewSelect>>", self._on_pick_invoice)

        self.scope = ttk.Label(self, text="", padding=(10, 0, 10, 2))
        self.scope.pack(fill="x")
        self.status = ttk.Label(
            self, text="Create an invoice, add line items, export a PDF.",
            padding=(10, 0, 10, 6))
        self.status.pack(fill="x")
        self._refresh_customers()
        self._refresh_list()
        self.refresh_tier()

    def refresh_tier(self):
        pro = self.app.pro
        templates = (invoice_gen.TEMPLATES if pro
                     else invoice_gen.FREE_TEMPLATES)
        menu = self.template_menu["menu"]
        menu.delete(0, "end")
        for name in templates:
            menu.add_command(label=name,
                             command=tk._setit(self.template_var, name))
        if self.template_var.get() not in templates:
            self.template_var.set(templates[0])
        self.scope.config(
            text=("Pro: unlimited invoices + all 3 templates + logo / "
                  "signature + batch export." if pro else
                  "Free: 3 invoices per calendar month, Classic "
                  "template only."))

    # -- customers ------------------------------------------------------
    def _refresh_customers(self):
        menu = self.cust_menu["menu"]
        menu.delete(0, "end")
        self._cust_map = {}
        for cust in self.store.get("customers", []):
            label = f"{cust['id']} — {cust['name']}"
            self._cust_map[label] = cust["id"]
            menu.add_command(label=label, command=tk._setit(
                self.cust_var, label))
        if self._cust_map and not self.cust_var.get():
            self.cust_var.set(next(iter(self._cust_map)))

    def new_customer(self):
        top = tk.Toplevel(self)
        top.title("New customer")
        entries = {}
        for i, field in enumerate(("Name", "Email", "Address")):
            ttk.Label(top, text=field + ":").grid(row=i, column=0,
                                                 sticky="e", padx=4, pady=2)
            ent = ttk.Entry(top, width=40)
            ent.grid(row=i, column=1, padx=4, pady=2)
            entries[field] = ent

        def _ok():
            name = entries["Name"].get().strip()
            if not name:
                messagebox.showinfo("Missing name",
                                    "Enter a customer name.", parent=top)
                return
            cust = invoice_gen.add_customer(
                self.store, name, entries["Email"].get().strip(),
                entries["Address"].get().strip())
            self._save_store()
            self._refresh_customers()
            self.cust_var.set(f"{cust['id']} — {cust['name']}")
            top.destroy()

        ttk.Button(top, text="Add", command=_ok).grid(
            row=3, column=1, sticky="e", padx=4, pady=6)

    # -- invoices -------------------------------------------------------
    def _read_form(self):
        items = []
        for child in self.items.get_children():
            desc, qty, price, _amt = self.items.item(child)["values"]
            items.append({"description": str(desc), "qty": str(qty),
                          "unit_price": str(price).replace("$", ""),
                          "tax_rate": self.tax_entry.get().strip() or "0"})
        return items

    def _refresh_items(self):
        for child in self.items.get_children():
            self.items.delete(child)
        if not self.current:
            self.totals.config(text="No invoice yet.")
            return
        totals = invoice_gen.invoice_totals(self.current)
        for item in self.current.get("items", []):
            amt = invoice_gen.line_amount(
                invoice_gen.normalise_item(
                    item, self.current.get("tax_rate")))
            self.items.insert("", "end", values=(
                item["description"], item["qty"],
                f"${invoice_gen.to_decimal(item['unit_price']):.2f}",
                f"${amt:.2f}"))
        self.totals.config(
            text=f"Subtotal ${totals['subtotal']:.2f}  +  tax "
                 f"${totals['tax']:.2f}  =  Total "
                 f"${totals['total']:.2f} "
                 f"({self.current.get('currency', 'USD')})")

    def _refresh_list(self):
        for child in self.inv_list.get_children():
            self.inv_list.delete(child)
        for inv in self.store.get("invoices", []):
            cust = invoice_gen.get_customer(self.store,
                                            inv["customer_id"])
            totals = invoice_gen.invoice_totals(inv)
            self.inv_list.insert("", "end", values=(
                inv["number"], cust["name"] if cust else "?",
                inv["date"], f"${totals['total']:.2f} "
                            f"{inv['currency']}",
                inv.get("status", "Draft")))

    def _on_pick_invoice(self, _event=None):
        sel = self.inv_list.selection()
        if not sel:
            return
        number = self.inv_list.item(sel[0])["values"][0]
        for inv in self.store.get("invoices", []):
            if inv["number"] == number:
                self.current = inv
                break
        if self.current is None:
            return
        cust = invoice_gen.get_customer(self.store,
                                        self.current["customer_id"])
        if cust:
            self.cust_var.set(f"{cust['id']} — {cust['name']}")
        self.curr_var.set(self.current.get("currency", "USD"))
        self.tax_entry.delete(0, "end")
        self.tax_entry.insert(0, str(self.current.get("tax_rate", "0")))
        self._refresh_items()
        self.status.config(text=f"Loaded {self.current['number']}.")

    def new_invoice(self):
        reached, _used = invoice_gen.free_limit_reached(self.store)
        if not self.app.pro and reached:
            messagebox.showinfo(
                "Free limit",
                f"Free version creates "
                f"{invoice_gen.FREE_INVOICES_PER_MONTH} invoices per "
                "calendar month.\nUpgrade to Pro for unlimited invoices.")
            return
        if not self._cust_map:
            messagebox.showinfo("No customer",
                                "Add a customer first.")
            return
        cust_id = self._cust_map[self.cust_var.get()]
        inv = invoice_gen.create_invoice(
            self.store, cust_id,
            currency=self.curr_var.get(),
            tax_rate=self.tax_entry.get().strip() or "0")
        self.store["invoices"].append(inv)
        self.current = inv
        self._save_store()
        self._refresh_items()
        self._refresh_list()
        self.status.config(text=f"Created {inv['number']} — add line "
                                "items, then Save.")

    def save_current(self):
        if self.current is None:
            messagebox.showinfo("No invoice", "Create an invoice first.")
            return
        self.current["items"] = [
            invoice_gen.normalise_item(
                item, self.current.get("tax_rate"))
            for item in self._read_form()]
        self.current["tax_rate"] = (self.tax_entry.get().strip() or "0")
        self.current["currency"] = self.curr_var.get()
        errors = invoice_gen.validate_invoice(self.current, self.store)
        if errors:
            messagebox.showerror("Cannot save", "\n".join(errors))
            return
        self._save_store()
        self._refresh_items()
        self._refresh_list()
        self.status.config(text=f"Saved {self.current['number']}.")

    def add_item(self):
        if self.current is None:
            messagebox.showinfo("No invoice", "Create an invoice first.")
            return
        top = tk.Toplevel(self)
        top.title("Add line item")
        fields = {}
        for i, (label, default) in enumerate(
                (("Description", ""), ("Quantity", "1"),
                 ("Unit price", "0.00"))):
            ttk.Label(top, text=label + ":").grid(
                row=i, column=0, sticky="e", padx=4, pady=2)
            ent = ttk.Entry(top, width=30)
            ent.insert(0, default)
            ent.grid(row=i, column=1, padx=4, pady=2)
            fields[label] = ent

        def _ok():
            item = invoice_gen.blank_item()
            item["description"] = fields["Description"].get().strip()
            item["qty"] = fields["Quantity"].get().strip()
            item["unit_price"] = fields["Unit price"].get().strip()
            item["tax_rate"] = self.tax_entry.get().strip() or "0"
            norm = invoice_gen.normalise_item(
                item, self.current.get("tax_rate"))
            self.current.setdefault("items", []).append(norm)
            self._refresh_items()
            top.destroy()

        ttk.Button(top, text="Add", command=_ok).grid(
            row=3, column=1, sticky="e", padx=4, pady=6)

    def remove_item(self):
        sel = self.items.selection()
        if not sel or self.current is None:
            return
        idx = self.items.index(sel[0])
        del self.current["items"][idx]
        self._refresh_items()

    def mark_paid(self):
        if self.current is None:
            messagebox.showinfo("No invoice", "Select an invoice first.")
            return
        self.current["status"] = "Paid"
        self._save_store()
        self._refresh_list()
        self.status.config(text=f"{self.current['number']} marked Paid.")

    def _business(self):
        biz = dict(self.store.get("business", {}))
        biz["name"] = self.biz_entry.get().strip() or biz.get("name", "")
        return biz

    def export_pdf(self):
        if self.current is None:
            messagebox.showinfo("No invoice", "Select an invoice first.")
            return
        cust = invoice_gen.get_customer(self.store,
                                        self.current["customer_id"])
        path = filedialog.asksaveasfilename(
            title="Save invoice PDF", defaultextension=".pdf",
            filetypes=[("PDF files", "*.pdf")],
            initialfile=f"{self.current['number']}.pdf")
        if not path:
            return
        invoice_gen.export_pdf(self.current, cust, self._business(),
                               path, template=self.template_var.get())
        self.status.config(text=f"Saved PDF: {path}")

    def batch_export(self):
        if not self.app.pro:
            messagebox.showinfo(
                "Pro feature",
                "Batch export is a Pro feature ($24.99 one-time).\n"
                "Activate Pro with a licence key first.")
            return
        folder = filedialog.askdirectory(title="Pick an output folder")
        if not folder:
            return
        paths = invoice_gen.batch_export(
            self.store, folder, template=self.template_var.get())
        self.status.config(
            text=f"Batch export done: {len(paths)} PDF(s) in {folder}.")

    def load_sample_store(self):
        path = resource_path(os.path.join("samples", "invoice_sample.json"))
        if not os.path.exists(path):
            messagebox.showerror("Missing sample",
                                 f"Sample file not found:\n{path}")
            return
        self.store = invoice_gen.load_store(path)
        self.current = None
        self._refresh_customers()
        self._refresh_list()
        self._refresh_items()
        if self.store.get("business", {}).get("name"):
            self.biz_entry.delete(0, "end")
            self.biz_entry.insert(0, self.store["business"]["name"])
        self.status.config(text="Loaded sample store (Northvale Studio).")


# ------------------------------------------------------------------ Calc

class CalcTab(ttk.Frame):
    """Etsy Shop Profit Calculator (US fee table)."""

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.entries = {}
        left = ttk.Frame(self, padding=(10, 8, 10, 4))
        left.pack(side="left", fill="y")
        fields = [("Item name", "Handmade Ceramic Mug"),
                  ("Sale price ($)", "29.99"),
                  ("Shipping charged ($)", "0"),
                  ("Materials ($)", "4.50"),
                  ("Labor hours", "0.5"),
                  ("Labor rate ($/h)", "12"),
                  ("Actual shipping cost ($)", "3.80"),
                  ("Target margin (%)", "40")]
        for i, (label, default) in enumerate(fields):
            ttk.Label(left, text=label + ":").grid(
                row=i, column=0, sticky="e", padx=4, pady=2)
            ent = ttk.Entry(left, width=18)
            ent.insert(0, default)
            ent.grid(row=i, column=1, padx=4, pady=2)
            self.entries[label] = ent
        ttk.Label(left, text="Offsite Ads rate:").grid(
            row=len(fields), column=0, sticky="e", padx=4, pady=2)
        self.ads_var = tk.StringVar(value="none")
        ttk.OptionMenu(left, self.ads_var, "none",
                       "none", "12", "15").grid(
            row=len(fields), column=1, padx=4, pady=2, sticky="w")
        ttk.Label(left, text="12% under $10,000/year;\n15% above.",
                  wraplength=160).grid(row=len(fields) + 1, column=0,
                                       columnspan=2, padx=4, pady=2)
        bar = ttk.Frame(left)
        bar.grid(row=len(fields) + 2, column=0, columnspan=2, pady=6)
        ttk.Button(bar, text="Calculate",
                   command=self.calculate).pack(side="left", padx=2)
        ttk.Button(bar, text="Load sample (good)",
                   command=lambda: self.load_sample("good")
                   ).pack(side="left", padx=2)
        ttk.Button(bar, text="Load sample (bad)",
                   command=lambda: self.load_sample("bad")
                   ).pack(side="left", padx=2)
        ttk.Button(bar, text="Compare 3 prices (Pro)",
                   command=self.compare_prices).pack(side="left", padx=2)
        ttk.Button(bar, text="Batch CSV (Pro)",
                   command=self.batch_csv).pack(side="left", padx=2)
        ttk.Button(bar, text="Save scenario (Pro)",
                   command=self.save_scenario).pack(side="left", padx=2)

        right = ttk.Frame(self, padding=(10, 8, 10, 4))
        right.pack(side="left", fill="both", expand=True)
        ttk.Label(right, text="Fee breakdown",
                  font=("Segoe UI", 12, "bold")).pack(anchor="w")
        self.result = tk.Text(right, height=16, width=72)
        self.result.pack(fill="both", expand=True, padx=4, pady=4)
        self.summary = ttk.Label(right, text="Enter the numbers, press "
                                 "Calculate.", padding=(4, 0, 4, 2))
        self.summary.pack(fill="x")
        self.scope = ttk.Label(
            right, text="Free: one item at a time, full breakdown. Pro: "
                        "scenarios + 3-price compare + batch CSV.",
            padding=(4, 0, 4, 2), wraplength=600)
        self.scope.pack(fill="x")
        self.status = ttk.Label(self, text="", padding=(10, 0, 10, 6))
        self.status.pack(side="bottom", fill="x")

    def refresh_tier(self):
        self.scope.config(
            text=("Pro: scenarios + 3-price compare + batch CSV."
                  if self.app.pro else
                  "Free: one item at a time, full breakdown. Pro: "
                  "scenarios + 3-price compare + batch CSV."))

    def _read_inputs(self):
        raw = {
            "name": self.entries["Item name"].get().strip(),
            "price": self.entries["Sale price ($)"].get(),
            "shipping_charged": self.entries["Shipping charged ($)"].get(),
            "materials": self.entries["Materials ($)"].get(),
            "labor_hours": self.entries["Labor hours"].get(),
            "labor_rate": self.entries["Labor rate ($/h)"].get(),
            "shipping_cost": self.entries["Actual shipping cost ($)"].get(),
            "offsite_ads": self.ads_var.get(),
            "target_margin": self.entries["Target margin (%)"].get(),
        }
        return etsy_calc.normalize_inputs(raw)

    def load_sample(self, kind):
        path = resource_path(os.path.join("samples", f"calc_{kind}.txt"))
        if not os.path.exists(path):
            messagebox.showerror("Missing sample",
                                 f"Sample file not found:\n{path}")
            return
        with open(path, encoding="utf-8") as fh:
            raw = etsy_calc.parse_sample(fh.read())
        norm = etsy_calc.normalize_inputs(raw)
        mapping = [("Item name", "name"), ("Sale price ($)", "price"),
                   ("Shipping charged ($)", "shipping_charged"),
                   ("Materials ($)", "materials"),
                   ("Labor hours", "labor_hours"),
                   ("Labor rate ($/h)", "labor_rate"),
                   ("Actual shipping cost ($)", "shipping_cost"),
                   ("Target margin (%)", "target_margin")]
        for label, key in mapping:
            self.entries[label].delete(0, "end")
            self.entries[label].insert(0, str(norm[key]))
        self.ads_var.set(norm["offsite_ads"])
        self.calculate()
        self.status.config(text=f"Loaded calc_{kind}.txt.")

    def calculate(self):
        try:
            inputs = self._read_inputs()
        except ValueError as exc:
            messagebox.showerror("Bad number", str(exc))
            return
        result = etsy_calc.calculate(inputs)
        text = etsy_calc.render_result(
            inputs.get("name") or "Untitled item", inputs, result)
        self.result.delete("1.0", "end")
        self.result.insert("1.0", text)
        margin = (f"{result['margin_pct']:.2f}%"
                  if result["margin_pct"] is not None else "—")
        self.summary.config(
            text=f"Net profit: ${result['net_profit']:.2f}   "
                 f"Margin: {margin}   "
                 f"Breakeven: ${result['breakeven_price']:.2f}   "
                 f"Suggested price: ${result['suggested_price']:.2f}")

    def compare_prices(self):
        if not self.app.pro:
            messagebox.showinfo(
                "Pro feature",
                "3-price compare is a Pro feature ($24.99 one-time).\n"
                "Activate Pro with a licence key first.")
            return
        try:
            inputs = self._read_inputs()
        except ValueError as exc:
            messagebox.showerror("Bad number", str(exc))
            return
        top = tk.Toplevel(self)
        top.title("Compare 3 prices")
        entries = []
        for i in range(3):
            ttk.Label(top, text=f"Price {i + 1} ($):").grid(
                row=i, column=0, sticky="e", padx=4, pady=2)
            ent = ttk.Entry(top, width=12)
            ent.insert(0, str(inputs["price"]))
            ent.grid(row=i, column=1, padx=4, pady=2)
            entries.append(ent)
        out = tk.Text(top, height=10, width=60)
        out.grid(row=3, column=0, columnspan=2, padx=6, pady=6)

        def _run():
            try:
                prices = [etsy_calc.parse_money(e.get(), "price")
                          for e in entries]
            except ValueError as exc:
                messagebox.showerror("Bad number", str(exc), parent=top)
                return
            rows = etsy_calc.compare_prices(inputs, prices)
            lines = ["Price      Net profit    Margin"]
            for row in rows:
                lines.append(
                    f"${row['price']:<9.2f} ${row['net_profit']:<12.2f} "
                    f"{row['margin_pct'] if row['margin_pct'] is not None else '—'}%")
            out.delete("1.0", "end")
            out.insert("1.0", "\n".join(lines))

        ttk.Button(top, text="Compare", command=_run).grid(
            row=4, column=1, sticky="e", padx=4, pady=4)

    def batch_csv(self):
        if not self.app.pro:
            messagebox.showinfo(
                "Pro feature",
                "Batch CSV is a Pro feature ($24.99 one-time).\n"
                "Activate Pro with a licence key first.")
            return
        src = filedialog.askopenfilename(
            title="Open batch CSV",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")])
        if not src:
            return
        dst = filedialog.asksaveasfilename(
            title="Save batch results", defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile="batch_results.csv")
        if not dst:
            return
        rows = etsy_calc.read_batch_csv(src)
        out_rows = etsy_calc.batch_calculate(rows)
        etsy_calc.write_batch_csv(dst, out_rows)
        self.status.config(
            text=f"Batch done: {len(out_rows)} item(s) -> {dst}.")

    def save_scenario(self):
        if not self.app.pro:
            messagebox.showinfo(
                "Pro feature",
                "Saved scenarios are a Pro feature ($24.99 one-time).\n"
                "Activate Pro with a licence key first.")
            return
        try:
            inputs = self._read_inputs()
        except ValueError as exc:
            messagebox.showerror("Bad number", str(exc))
            return
        path = resource_path("scenarios.json")
        scenarios = etsy_calc.load_scenarios(path)
        name = inputs.get("name") or "Untitled item"
        scenarios[name] = {k: str(v) for k, v in inputs.items()}
        etsy_calc.save_scenarios(path, scenarios)
        self.status.config(text=f"Saved scenario '{name}' "
                                f"({len(scenarios)} total).")

# ------------------------------------------------------------------ App

TABS = [
    ("Amazon QA", AmazonTab),
    ("eBay QA", EbayTab),
    ("Etsy QA", EtsyTab),
    ("Shopify QA", ShopifyTab),
    ("Images", ImageTab),
    ("CSV", CsvTab),
    ("Invoices", InvoiceTab),
    ("Etsy Calc", CalcTab),
]


class App(tk.Tk):
    def __init__(self, demo=None):
        super().__init__()
        self.title(f"{APP_TITLE} v{APP_VERSION}")
        self.geometry("1280x800")
        self.pro = is_pro()
        self.tabs = {}

        top = ttk.Frame(self, padding=10)
        top.pack(fill="x")
        ttk.Label(top, text=APP_TITLE,
                  font=("Segoe UI", 16, "bold")).pack(side="left")
        ttk.Label(top, text="8 seller tools, 1 Pro key",
                  font=("Segoe UI", 11)).pack(side="left", padx=10)
        self.pro_label = ttk.Label(top, text="", font=("Segoe UI", 11))
        self.pro_label.pack(side="right")

        keybar = ttk.Frame(self, padding=(10, 0, 10, 5))
        keybar.pack(fill="x")
        ttk.Label(keybar, text="Licence key:").pack(side="left")
        self.key_entry = ttk.Entry(keybar, width=24)
        self.key_entry.pack(side="left", padx=4)
        ttk.Button(keybar, text="Activate Pro",
                   command=self.activate).pack(side="left", padx=2)
        ttk.Label(keybar,
                  text=f"Pro {PRO_PRICE} one-time — unlocks ALL 8 tools "
                       "(every check, preset, template, batch). "
                       "Free: each tool at its original Free level."
                  ).pack(side="left", padx=8)

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=6, pady=2)
        for label, cls in TABS:
            tab = cls(self.notebook, self)
            self.notebook.add(tab, text=label)
            self.tabs[label] = tab

        self.footer = ttk.Label(self, text=FOOTER, wraplength=1260,
                                padding=(10, 4, 10, 8))
        self.footer.pack(fill="x")
        self.refresh_tier()
        if demo:
            self._demo(demo)

    def refresh_tier(self):
        self.pro_label.config(
            text="PRO version — all 8 tools unlocked" if self.pro
            else "FREE version — each tool at its Free level")
        for tab in self.tabs.values():
            if hasattr(tab, "refresh_tier"):
                tab.refresh_tier()

    def activate(self):
        key = self.key_entry.get()
        if validate_key(key):
            with open(os.path.join(licence_dir(), LICENCE_FILE),
                      "w", encoding="utf-8") as fh:
                fh.write(key.strip().upper())
            self.pro = True
            self.refresh_tier()
            messagebox.showinfo(
                "Pro activated",
                "Thank you! All 8 tools are now unlocked.\n"
                "Your key is saved next to the app (licence.txt).")
        else:
            messagebox.showerror(
                "Invalid key",
                "That key does not look right.\n"
                "Keys look like SELLTOOL-XXXXXXXX (8 hex characters).")

    # -- screenshot demo mode (for Store screenshots; not part of
    #    normal use). Needs mss + an X server (e.g. Xvfb on Linux).
    def _demo(self, mode):
        out = sys.argv[sys.argv.index("--screenshot") + 1]

        def _grab():
            self.update_idletasks()
            self.update()
            import mss
            import mss.tools
            with mss.mss() as _s:
                _img = _s.grab({"top": self.winfo_rooty(),
                                "left": self.winfo_rootx(),
                                "width": self.winfo_width(),
                                "height": self.winfo_height()})
                mss.tools.to_png(_img.rgb, _img.size, output=out)
            print(f"Screenshot saved: {out}")
            self.destroy()

        def _run():
            if mode == "good":
                tab = self.tabs["Amazon QA"]
                self.notebook.select(tab)
                tab.load_sample("good")
            elif mode == "bad":
                tab = self.tabs["Etsy QA"]
                self.notebook.select(tab)
                tab.load_sample("bad")
            elif mode == "pro":
                self.pro = True
                self.refresh_tier()
                tab = self.tabs["Shopify QA"]
                self.notebook.select(tab)
                tab.load_sample("bad")
                tab.run_fix(quiet=True)
            self.after(600, _grab)

        self.after(400, _run)


def main():
    demo = None
    if "--screenshot" in sys.argv:
        idx = sys.argv.index("--screenshot")
        demo = sys.argv[idx + 2] if len(sys.argv) > idx + 2 else "good"
    app = App(demo=demo)
    app.mainloop()


if __name__ == "__main__":
    main()
