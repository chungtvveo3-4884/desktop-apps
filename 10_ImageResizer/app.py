#!/usr/bin/env python3
"""Marketplace Image Resizer — desktop GUI (v1.0).

tkinter app, Free/Pro gating, offline, no account.
Free: Amazon preset only, max 3 images per run, EXIF always stripped.
Pro ($9.99 one-time, offline licence key): all 5 presets (Etsy makes
2 files), batch a whole folder, keep or strip EXIF.
Licence key format: IMGRESIZE- + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): IMGRESIZE-00000000.

Honest limits (shown in the app): the tool resizes, pads white and
flattens transparency — it does NOT cut the product out of the photo
(background removal needs segmentation/ML). The 85% coverage check
is a heuristic from non-white pixels, not a guarantee. Upscaling
never adds detail.

Demo mode for Store screenshots:
    python3 app.py --screenshot good|bad|pro
"""

import os
import re
import sys
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

import image_resizer as ir

APP_TITLE = "Marketplace Image Resizer"
APP_VERSION = "1.0.0"
KEY_PREFIX = "IMGRESIZE-"
KEY_RE = re.compile(r"^IMGRESIZE-[0-9A-F]{8}$")

PRESET_LABELS = {
    "Amazon": "Amazon — 2000x2000, white, JPEG q95",
    "eBay": "eBay — 1600x1600, under 12 MB",
    "Etsy": "Etsy — 2000x2000 + a second file under 1 MB",
    "Shopify": "Shopify — 2048x2048",
    "Walmart": "Walmart — 2200x2200, white, under 5 MB",
}

HONEST_NOTE = ("What this tool does: resize, pad white, flatten "
               "transparency. It does NOT cut the product out of the "
               "photo (background removal needs segmentation/ML). The "
               "85% coverage check is an estimate from non-white "
               "pixels, not a guarantee. Upscaling never adds detail.")

# Checks table layout (1280x800 window, left panel ~350 px, so the
# right frame is ~915 px wide). Column widths sum to 860 px and
# stretch is OFF, so the table can never run past the right edge of
# the window. The Details cell shows a shortened text; the FULL
# detail of the selected row is shown in the line under the table.
TREE_COLUMNS = (("code", 45), ("severity", 65), ("check", 245),
                ("status", 55), ("details", 480))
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
        self.images = []          # loaded source paths
        self.current_info = None
        self.preview_img = None   # keep a reference (tkinter GC)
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
        ttk.Button(bar, text="Open image",
                   command=self.open_image).pack(side="left", padx=2)
        ttk.Button(bar, text="Open folder (batch)",
                   command=self.open_folder).pack(side="left", padx=2)
        ttk.Button(bar, text="Export selected presets",
                   command=self.export).pack(side="left", padx=2)

        keybar = ttk.Frame(self, padding=(10, 0, 10, 5))
        keybar.pack(fill="x")
        ttk.Label(keybar, text="Licence key:").pack(side="left")
        self.key_entry = ttk.Entry(keybar, width=24)
        self.key_entry.pack(side="left", padx=4)
        ttk.Button(keybar, text="Activate Pro",
                   command=self.activate).pack(side="left", padx=2)
        ttk.Label(keybar, text="Pro $9.99 one-time — all 5 presets, "
                  "batch folder, keep or strip EXIF.").pack(side="left",
                                                            padx=8)

        main = ttk.Frame(self)
        main.pack(fill="both", expand=True)

        left = ttk.Frame(main, padding=(10, 0, 5, 5))
        left.pack(side="left", fill="y")
        ttk.Label(left, text="Presets to export:",
                  font=("Segoe UI", 11, "bold")).pack(anchor="w")
        self.preset_vars = {}
        self.preset_boxes = {}
        for name in ir.PRESET_ORDER:
            var = tk.BooleanVar(value=(name == "Amazon"))
            box = ttk.Checkbutton(left, text=PRESET_LABELS[name],
                                  variable=var,
                                  command=self.run_checks)
            box.pack(anchor="w", pady=1)
            self.preset_vars[name] = var
            self.preset_boxes[name] = box
            if name != "Amazon":
                box.state(["disabled"])
        ttk.Label(left, text="EXIF on export:",
                  font=("Segoe UI", 11, "bold")).pack(anchor="w",
                                                      pady=(8, 0))
        self.exif_var = tk.StringVar(value="strip")
        self.exif_strip = ttk.Radiobutton(
            left, text="Strip EXIF (default)", variable=self.exif_var,
            value="strip")
        self.exif_strip.pack(anchor="w")
        self.exif_keep = ttk.Radiobutton(
            left, text="Keep EXIF (Pro)", variable=self.exif_var,
            value="keep", state="disabled")
        self.exif_keep.pack(anchor="w")
        ttk.Label(left, text="Preview:",
                  font=("Segoe UI", 11, "bold")).pack(anchor="w",
                                                      pady=(8, 0))
        self.preview_label = ttk.Label(left, text="No image loaded.",
                                       background="#e8e8e8")
        self.preview_label.pack(pady=2)
        self.info_label = ttk.Label(left, text="", wraplength=300,
                                    justify="left")
        self.info_label.pack(anchor="w", pady=4)

        right = ttk.Frame(main, padding=(5, 0, 10, 5))
        right.pack(side="right", fill="both", expand=True)
        ttk.Label(right, text="Checks (first selected preset):",
                  font=("Segoe UI", 11, "bold")).pack(anchor="w")
        cols = tuple(name for name, _ in TREE_COLUMNS)
        self.tree = ttk.Treeview(right, columns=cols, show="headings",
                                 height=10)
        for col, width in TREE_COLUMNS:
            self.tree.heading(col, text=col.capitalize())
            self.tree.column(col, width=width, stretch=False)
        self.tree.pack(fill="both", expand=True, pady=2)
        self.tree.tag_configure("FAIL", foreground="#b00020")
        self.tree.tag_configure("WARN", foreground="#8a6d00")
        self._row_details = {}  # tree item -> (code, status, full text)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        # Full detail of the selected row (the table cell is shortened).
        self.detail_label = ttk.Label(right, text="", wraplength=880,
                                      justify="left",
                                      foreground="#333333")
        self.detail_label.pack(fill="x", pady=(0, 2))
        ttk.Label(right, text="Export results:",
                  font=("Segoe UI", 11, "bold")).pack(anchor="w")
        self.export_text = tk.Text(right, height=4, width=100)
        self.export_text.pack(fill="x", pady=2)

        self.status = ttk.Label(self, text="Open an image or a folder "
                                "to check it against the marketplace "
                                "presets.", padding=(10, 0, 10, 4))
        self.status.pack(fill="x")
        ttk.Label(self, text=HONEST_NOTE, wraplength=1260,
                  justify="left", padding=(10, 0, 10, 8),
                  foreground="#555555").pack(fill="x")

    # ------------------------------------------------------------------
    def _first_preset(self):
        for name in ir.PRESET_ORDER:
            if self.preset_vars[name].get():
                return name
        return "Amazon"

    def _show_preview(self, path):
        try:
            img = Image.open(path)
            img.thumbnail((280, 280), Image.LANCZOS)
            self.preview_img = ImageTk.PhotoImage(img)
            self.preview_label.config(image=self.preview_img, text="")
        except Exception as exc:  # unreadable file
            self.preview_label.config(text=f"Cannot preview:\n{exc}")

    def _set_images(self, paths, label):
        if not self.pro and len(paths) > ir.FREE_MAX_IMAGES:
            paths = paths[:ir.FREE_MAX_IMAGES]
            messagebox.showinfo(
                "Free version",
                f"Free version: max {ir.FREE_MAX_IMAGES} images per run. "
                "Only the first 3 were loaded — Pro loads the whole "
                "folder.")
        self.images = paths
        if paths:
            self.current_info = ir.analyze_image(paths[0])
            self._show_preview(paths[0])
            info = self.current_info
            self.info_label.config(
                text=f"File: {os.path.basename(paths[0])}\n"
                     f"Size: {info['width']}x{info['height']} "
                     f"{info['mode']}\n"
                     f"File: {info['file_bytes'] / 1024:.0f} KB | "
                     f"Coverage: {info['coverage']:.0%} | "
                     f"EXIF: {info['exif_tags']} tag(s)")
            self.run_checks()
            self.status.config(text=f"Loaded {label} "
                               f"({len(paths)} image(s)).")
        else:
            self.status.config(text="No images found.")

    def open_image(self):
        path = filedialog.askopenfilename(
            title="Open image",
            filetypes=[("Images", "*.jpg *.jpeg *.png *.webp *.bmp"),
                       ("All files", "*.*")])
        if path:
            self._set_images([path], os.path.basename(path))

    def open_folder(self):
        folder = filedialog.askdirectory(title="Open folder of images")
        if not folder:
            return
        self._set_images(ir.list_images(folder),
                         os.path.basename(folder) + "/")

    def run_checks(self):
        if not self.current_info:
            return
        preset = self._first_preset()
        rows = ir.check_image(self.current_info, preset)
        visible = [r for r in rows
                   if self.pro or r["code"] in ir.FREE_CHECKS]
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
        # (first FAIL, else first WARN, else first row) and select it.
        pick = first_fail or first_warn or first_row
        if pick is not None:
            self.tree.selection_set(pick)
            self.tree.focus(pick)
            self._show_detail(pick)
        else:
            self.detail_label.config(text="")
        scope = ("all 10 checks" if self.pro else "5 free checks")
        self.status.config(
            text=f"{preset} preset, {scope}: {fails} failed, "
                 f"{warns} warnings. "
                 + ("" if self.pro else
                    "Upgrade to Pro to see all 10 checks."))

    def _on_select(self, event=None):
        sel = self.tree.selection()
        if sel:
            self._show_detail(sel[0])

    def _show_detail(self, item):
        code, status, full = self._row_details.get(item, ("", "", ""))
        self.detail_label.config(
            text=f"{code} — {status}: {full}" if code else "")

    def export(self, quiet=False, out_dir=None):
        if not self.images:
            if not quiet:
                messagebox.showinfo("Nothing to export",
                                    "Open an image first.")
            return []
        selected = [n for n in ir.PRESET_ORDER
                    if self.preset_vars[n].get()]
        if not selected:
            if not quiet:
                messagebox.showinfo("No preset",
                                    "Tick at least one preset.")
            return []
        if out_dir is None:
            out_dir = filedialog.askdirectory(
                title="Choose output folder")
            if not out_dir:
                return []
        keep_exif = self.pro and self.exif_var.get() == "keep"
        all_results = []
        for src in self.images:
            all_results.extend(ir.export_all(src, out_dir, selected,
                                             keep_exif))
        lines = []
        for res in all_results:
            kb = res["bytes"] / 1024
            cap = (f" / cap {res['cap_bytes'] / 1_000_000:g} MB"
                   if res["cap_bytes"] else "")
            lines.append(f"{os.path.basename(res['path'])} — "
                         f"{res['width']}x{res['height']}, "
                         f"{kb:.0f} KB, q{res['quality']}{cap}"
                         + ("" if res["under_cap"]
                            else "  (OVER CAP — see R10)"))
        self.export_text.delete("1.0", "end")
        self.export_text.insert("1.0", "\n".join(lines))
        self.status.config(
            text=f"Exported {len(all_results)} file(s) to {out_dir}.")
        return all_results

    def activate(self):
        key = self.key_entry.get()
        if validate_key(key):
            self.pro = True
            self.pro_label.config(text="PRO version — unlocked")
            for name, box in self.preset_boxes.items():
                box.state(["!disabled"])
            self.exif_keep.config(state="normal")
            self.run_checks()
            self.status.config(text="Pro unlocked. All 5 presets, "
                               "batch folder, EXIF keep/strip enabled.")
        else:
            messagebox.showerror("Invalid key",
                                 "That licence key is not valid.")

    # ------------------------------------------------------------------
    def _demo(self, mode):
        if mode == "good":
            self._set_images(
                [resource_path(os.path.join("samples",
                                            "sample_good.png"))],
                "sample_good.png")
        elif mode == "bad":
            self._set_images(
                [resource_path(os.path.join("samples",
                                            "sample_bad.png"))],
                "sample_bad.png")
        elif mode == "pro":
            self.pro = True
            self.pro_label.config(text="PRO version — unlocked")
            for name, box in self.preset_boxes.items():
                box.state(["!disabled"])
                self.preset_vars[name].set(True)
            self.exif_keep.config(state="normal")
            self._set_images(
                [resource_path(os.path.join("samples",
                                            "sample_bad.png"))],
                "sample_bad.png")
            out_dir = tempfile.mkdtemp(prefix="imgresizer_pro_")
            results = self.export(quiet=True, out_dir=out_dir)
            warns = sum(1 for item in self.tree.get_children()
                        if self.tree.item(item)["values"][3] == "WARN")
            fails = sum(1 for item in self.tree.get_children()
                        if self.tree.item(item)["values"][3] == "FAIL")
            self.status.config(
                text=f"Pro: exported {len(results)} files (Etsy makes "
                     f"2). {fails} failed, {warns} warnings still need "
                     "a human decision.")
        self.update_idletasks()


def main():
    demo = None
    if len(sys.argv) > 2 and sys.argv[1] == "--screenshot":
        demo = sys.argv[2]
    app = App(demo=demo)
    app.mainloop()


if __name__ == "__main__":
    main()
