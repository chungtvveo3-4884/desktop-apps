#!/usr/bin/env python3
"""HEIC to JPG Converter — desktop GUI (v1.0).

tkinter app, Free/Pro gating, offline, no account.
Free: 3 images per run, HEIC/HEIF only, EXIF always kept.
Pro ($9.99 one-time, offline licence key): batch a whole folder,
keep or strip EXIF, PNG/TIFF -> JPG as well.
Licence key format: HEIC2JPG- + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): HEIC2JPG-00000000.

Honest limits (also shown at the bottom of the window):
- No JPG -> HEIC conversion (one way only).
- 10/16-bit HEIC sources become 8-bit JPG; colour range may narrow.
- Conversion only — the app never edits image content.

Demo mode for Store screenshots:
    python3 app.py --screenshot good|bad|pro
"""

import os
import sys
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import heic_convert as hc

APP_TITLE = hc.APP_NAME
APP_VERSION = hc.APP_VERSION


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
        self.items = []          # source paths, in order added
        self.out_dir = os.path.join(tempfile.gettempdir(),
                                    "heic2jpg_output")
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
        ttk.Button(bar, text="Add files",
                   command=self.add_files).pack(side="left", padx=2)
        ttk.Button(bar, text="Add folder",
                   command=self.add_folder).pack(side="left", padx=2)
        ttk.Button(bar, text="Convert",
                   command=self.run_convert).pack(side="left", padx=2)
        ttk.Button(bar, text="Clear list",
                   command=self.clear_list).pack(side="left", padx=2)
        ttk.Label(bar, text="Output folder:").pack(side="left", padx=(14, 2))
        self.out_entry = ttk.Entry(bar, width=52)
        self.out_entry.pack(side="left", padx=2)
        self.out_entry.insert(0, self.out_dir)
        ttk.Button(bar, text="Browse…",
                   command=self.choose_out).pack(side="left", padx=2)

        opts = ttk.Frame(self, padding=(10, 0, 10, 5))
        opts.pack(fill="x")
        ttk.Label(opts, text="JPEG quality:").pack(side="left")
        self.quality_var = tk.IntVar(value=hc.DEFAULT_QUALITY)
        for q in hc.QUALITY_OPTIONS:
            ttk.Radiobutton(opts, text=f"q{q}", variable=self.quality_var,
                            value=q).pack(side="left", padx=4)
        self.exif_var = tk.BooleanVar(value=True)
        self.exif_check = ttk.Checkbutton(
            opts, text="Keep EXIF (date taken, camera)",
            variable=self.exif_var)
        self.exif_check.pack(side="left", padx=(16, 2))
        self.exif_check.state(["disabled"])  # Free: EXIF always kept
        ttk.Label(opts, text="Free: 3 images per run, HEIC/HEIF only. "
                  "Pro: batch folders, keep/strip EXIF, PNG/TIFF too."
                  ).pack(side="left", padx=10)

        keybar = ttk.Frame(self, padding=(10, 0, 10, 5))
        keybar.pack(fill="x")
        ttk.Label(keybar, text="Licence key:").pack(side="left")
        self.key_entry = ttk.Entry(keybar, width=24)
        self.key_entry.pack(side="left", padx=4)
        ttk.Button(keybar, text="Activate Pro",
                   command=self.activate).pack(side="left", padx=2)
        ttk.Label(keybar, text="Pro $9.99 one-time — batch folders, "
                  "EXIF keep/strip, PNG/TIFF to JPG.").pack(side="left",
                                                             padx=8)

        cols = ("file", "size", "status", "details")
        self.tree = ttk.Treeview(self, columns=cols, show="headings",
                                 height=19)
        for col, width in (("file", 430), ("size", 90),
                           ("status", 110), ("details", 610)):
            self.tree.heading(col, text=col.capitalize())
            self.tree.column(col, width=width)
        self.tree.pack(fill="both", expand=True, padx=10, pady=5)
        self.tree.tag_configure("ok", foreground="#1a7a1a")
        self.tree.tag_configure("error", foreground="#b00020")
        self.tree.tag_configure("skipped", foreground="#8a6d00")

        self.status = ttk.Label(
            self,
            text="Add HEIC/HEIF files or a folder, then press Convert. "
                 "Output files are named after the originals.",
            padding=(10, 0, 10, 2))
        self.status.pack(fill="x")
        self.limits = ttk.Label(
            self,
            text="Honest limits: one way only — no JPG to HEIC. "
                 "10/16-bit HEIC sources become 8-bit JPG, so colour "
                 "range may narrow. The app converts only; it never "
                 "edits your photos.",
            padding=(10, 0, 10, 8), wraplength=1260, justify="left")
        self.limits.pack(fill="x")

    # ------------------------------------------------------------------
    def _refresh_list(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        for path in self.items:
            size = ""
            try:
                size = hc.format_bytes(os.path.getsize(path))
            except OSError:
                pass
            self.tree.insert("", "end", values=(
                os.path.basename(path), size, "Queued",
                os.path.dirname(path)))

    def _add_paths(self, paths):
        files, skipped = hc.collect_inputs(paths, pro=self.pro)
        self.items.extend(files)
        self._refresh_list()
        for path, reason in skipped:
            self.tree.insert("", "end", values=(
                os.path.basename(path), "", "Skipped",
                f"{reason} — not converted."), tags=("skipped",))
        if skipped:
            names = ", ".join(os.path.basename(p) for p, _ in skipped[:3])
            self.status.config(
                text=f"Added {len(files)} file(s). Skipped: {names}"
                     + ("…" if len(skipped) > 3 else "")
                     + ("" if self.pro else
                        " (Free converts HEIC/HEIF only.)"))

    def add_files(self):
        paths = filedialog.askopenfilenames(
            title="Choose photos to convert",
            filetypes=[("HEIC/HEIF photos", "*.heic *.heif"),
                       ("All supported (Pro: + PNG/TIFF)",
                        "*.heic *.heif *.png *.tif *.tiff"),
                       ("All files", "*.*")])
        if paths:
            self._add_paths(list(paths))

    def add_folder(self):
        folder = filedialog.askdirectory(title="Choose a folder")
        if folder:
            self._add_paths([folder])

    def clear_list(self):
        self.items = []
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.status.config(text="List cleared.")

    def choose_out(self):
        folder = filedialog.askdirectory(title="Choose output folder")
        if folder:
            self.out_dir = folder
            self.out_entry.delete(0, "end")
            self.out_entry.insert(0, folder)

    def run_convert(self, quiet=False):
        if not self.items:
            if not quiet:
                messagebox.showinfo("Nothing to convert",
                                    "Add HEIC/HEIF files or a folder "
                                    "first.")
            return
        out_dir = self.out_entry.get().strip() or self.out_dir
        results, summary = hc.convert_batch(
            self.items, out_dir, quality=self.quality_var.get(),
            keep_exif=self.exif_var.get(), pro=self.pro)
        for item in self.tree.get_children():
            self.tree.delete(item)
        for res in results:
            size = (hc.format_bytes(res["src_bytes"])
                    if res["src_bytes"] else "")
            label = {"ok": "Converted", "error": "Failed",
                     "skipped": "Skipped"}[res["status"]]
            detail = res["note"]
            if res["status"] == "ok":
                detail = (f"Saved {os.path.basename(res['dst'])} "
                          f"({hc.format_bytes(res['dst_bytes'])})"
                          + (f" — {res['note']}"
                             if res["note"] not in ("EXIF kept",
                                                    "EXIF removed")
                             else ""))
                if res["note"] in ("EXIF kept", "EXIF removed"):
                    detail += f" — {res['note']}"
            self.tree.insert("", "end", values=(
                os.path.basename(res["src"]), size, label, detail),
                tags=({"ok": "ok", "error": "error",
                       "skipped": "skipped"}[res["status"]]))
        self.status.config(text=hc.summary_text(
            summary, self.quality_var.get(), self.exif_var.get(),
            self.pro))

    def activate(self):
        key = self.key_entry.get()
        if hc.validate_key(key):
            self.pro = True
            self.pro_label.config(text="PRO version — unlocked")
            self.exif_check.state(["!disabled"])
            self.status.config(text="Pro unlocked. Batch folders, "
                               "EXIF keep/strip, PNG/TIFF to JPG enabled.")
        else:
            messagebox.showerror("Invalid key",
                                 "That licence key is not valid.")

    # ------------------------------------------------------------------
    def _demo(self, mode):
        sdir = resource_path("samples")
        out = os.path.join(tempfile.gettempdir(), f"heic_demo_{mode}")
        os.makedirs(out, exist_ok=True)
        self.out_entry.delete(0, "end")
        self.out_entry.insert(0, out)
        if mode == "good":
            self.items = [os.path.join(sdir, n) for n in
                          ("sample_a.heic", "sample_b.heic",
                           "sample_c.heic")]
            self.run_convert(quiet=True)
        elif mode == "bad":
            self.items = [os.path.join(sdir, n) for n in
                          ("sample_a.heic", "sample_b.heic",
                           "corrupt.heic", "sample_c.heic",
                           "sample_d.heic", "sample_e.png")]
            self.run_convert(quiet=True)
        elif mode == "pro":
            self.pro = True
            self.pro_label.config(text="PRO version — unlocked")
            self.exif_check.state(["!disabled"])
            self.exif_var.set(False)  # Pro demo: strip EXIF
            self.items = [os.path.join(sdir, n) for n in
                          ("sample_a.heic", "sample_b.heic",
                           "sample_c.heic", "sample_d.heic",
                           "sample_e.png", "deep16.png")]
            self.run_convert(quiet=True)
        self.update_idletasks()


def main():
    demo = None
    if len(sys.argv) > 2 and sys.argv[1] == "--screenshot":
        demo = sys.argv[2]
    app = App(demo=demo)
    app.mainloop()


if __name__ == "__main__":
    main()
