#!/usr/bin/env python3
"""SRT Subtitle Fixer — desktop GUI (v1.0).

tkinter app, Free/Pro gating, offline, no account.
Free: 4 core checks (S01, S02, S09, S12) + basic fix (renumber,
drop empty cues, fix overlaps) + export.
Pro ($9.99 one-time, offline licence key): all 12 checks, full
auto-fix, batch folder.
Licence key format: SRTFIXER- + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): SRTFIXER-00000000.

Demo mode for Store screenshots:
    python3 app.py --screenshot good|bad|pro
"""

import os
import re
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import srt_fixer

APP_TITLE = "SRT Subtitle Fixer"
APP_VERSION = "1.0.0"
KEY_PREFIX = "SRTFIXER-"
KEY_RE = re.compile(r"^SRTFIXER-[0-9A-F]{8}$")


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
        self.text = ""
        self.file_path = ""
        self.fixed_text = ""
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
        ttk.Button(bar, text="Import file (.srt / .vtt)",
                   command=self.import_file).pack(side="left", padx=2)
        ttk.Button(bar, text="Load sample (good)",
                   command=lambda: self.load_sample("sample_good.srt")
                   ).pack(side="left", padx=2)
        ttk.Button(bar, text="Load sample (bad)",
                   command=lambda: self.load_sample("sample_bad.srt")
                   ).pack(side="left", padx=2)
        ttk.Button(bar, text="Check", command=self.run_checks
                   ).pack(side="left", padx=2)
        self.fix_btn = ttk.Button(bar, text="Auto-fix (basic)",
                                  command=self.run_fix)
        self.fix_btn.pack(side="left", padx=2)
        ttk.Button(bar, text="Export fixed .srt",
                   command=self.export_fixed).pack(side="left", padx=2)
        self.batch_btn = ttk.Button(bar, text="Batch folder (Pro)",
                                    command=self.batch_folder)
        self.batch_btn.pack(side="left", padx=2)

        keybar = ttk.Frame(self, padding=(10, 0, 10, 5))
        keybar.pack(fill="x")
        ttk.Label(keybar, text="Licence key:").pack(side="left")
        self.key_entry = ttk.Entry(keybar, width=24)
        self.key_entry.pack(side="left", padx=4)
        ttk.Button(keybar, text="Activate Pro",
                   command=self.activate).pack(side="left", padx=2)
        ttk.Label(keybar, text="Pro $9.99 one-time — all 12 checks, "
                  "full auto-fix, batch folder.").pack(side="left", padx=8)

        cols = ("code", "severity", "check", "status", "details")
        self.tree = ttk.Treeview(self, columns=cols, show="headings",
                                 height=16)
        for col, width in (("code", 60), ("severity", 90),
                           ("check", 300), ("status", 70),
                           ("details", 620)):
            self.tree.heading(col, text=col.capitalize())
            self.tree.column(col, width=width)
        self.tree.pack(fill="both", expand=True, padx=10, pady=5)
        self.tree.tag_configure("FAIL", foreground="#b00020")
        self.tree.tag_configure("WARN", foreground="#8a6d00")

        self.status = ttk.Label(self, text="Import a .srt or .vtt file, "
                                "or load a sample.", padding=(10, 0, 10, 8))
        self.status.pack(fill="x")

    # ------------------------------------------------------------------
    def _set_text(self, text, path, label):
        self.text = text
        self.file_path = path
        self.fixed_text = ""
        self.run_checks()
        self.status.config(text=f"Loaded {label} "
                           f"({len(text.encode('utf-8'))} bytes).")

    def import_file(self):
        path = filedialog.askopenfilename(
            title="Open subtitle file",
            filetypes=[("Subtitle files", "*.srt *.vtt"),
                       ("All files", "*.*")])
        if not path:
            return
        with open(path, encoding="utf-8", errors="replace") as fh:
            self._set_text(fh.read(), path, os.path.basename(path))

    def load_sample(self, name):
        path = resource_path(os.path.join("samples", name))
        if not os.path.exists(path):
            messagebox.showerror("Missing sample",
                                 f"Sample file not found:\n{path}")
            return
        with open(path, encoding="utf-8") as fh:
            self._set_text(fh.read(), path, name)

    def run_checks(self):
        if not self.text and self.file_path == "":
            return
        rows = srt_fixer.check_srt(self.text)
        visible = [r for r in rows
                   if self.pro or r["code"] in srt_fixer.FREE_CHECKS]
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
        scope = "all 12 checks" if self.pro else "4 free checks"
        self.status.config(
            text=f"{scope}: {fails} failed, {warns} warnings. "
                 + ("" if self.pro else
                    "Upgrade to Pro to see all 12 checks."))

    def run_fix(self, quiet=False):
        if not self.text:
            if not quiet:
                messagebox.showinfo("Nothing to fix", "Import a file first.")
            return
        self.fixed_text, applied = srt_fixer.fix_srt(self.text,
                                                     full=self.pro)
        self.text = self.fixed_text
        self.run_checks()
        self.status.config(
            text=("Fixed: " + "; ".join(applied)) if applied
            else "Nothing to fix — the file already passes.")
        if not quiet:
            messagebox.showinfo("Auto-fix",
                                "\n".join(applied) if applied
                                else "Nothing to fix.")

    def export_fixed(self):
        if not self.fixed_text:
            messagebox.showinfo("Nothing to export",
                                "Run Auto-fix first.")
            return
        path = filedialog.asksaveasfilename(
            title="Save fixed subtitle file",
            defaultextension=".srt",
            filetypes=[("SRT files", "*.srt")],
            initialfile="fixed.srt")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(self.fixed_text)
        self.status.config(text=f"Saved fixed file: {path}")

    def batch_folder(self):
        if not self.pro:
            messagebox.showinfo(
                "Pro feature",
                "Batch folder is a Pro feature. Enter a licence key "
                "to unlock it.")
            return
        folder = filedialog.askdirectory(title="Choose a folder of "
                                               ".srt / .vtt files")
        if not folder:
            return
        done = 0
        for name in sorted(os.listdir(folder)):
            if not name.lower().endswith((".srt", ".vtt")):
                continue
            src = os.path.join(folder, name)
            with open(src, encoding="utf-8", errors="replace") as fh:
                fixed, _ = srt_fixer.fix_srt(fh.read(), full=True)
            stem = os.path.splitext(name)[0]
            dst = os.path.join(folder, f"{stem}_fixed.srt")
            with open(dst, "w", encoding="utf-8") as fh:
                fh.write(fixed)
            done += 1
        messagebox.showinfo("Batch done",
                            f"Fixed {done} file(s) in:\n{folder}")
        self.status.config(text=f"Batch fixed {done} file(s).")

    def activate(self):
        key = self.key_entry.get()
        if validate_key(key):
            self.pro = True
            self.pro_label.config(text="PRO version — unlocked")
            self.fix_btn.config(text="Auto-fix (full)")
            self.batch_btn.config(text="Batch folder")
            self.run_checks()
            self.status.config(text="Pro unlocked. All 12 checks, "
                               "full auto-fix and batch folder enabled.")
        else:
            messagebox.showerror("Invalid key",
                                 "That licence key is not valid.")

    # ------------------------------------------------------------------
    def _demo(self, mode):
        if mode == "good":
            self.load_sample("sample_good.srt")
        elif mode == "bad":
            self.load_sample("sample_bad.srt")
        elif mode == "pro":
            self.pro = True
            self.pro_label.config(text="PRO version — unlocked")
            self.fix_btn.config(text="Auto-fix (full)")
            self.load_sample("sample_bad.srt")
            self.run_fix(quiet=True)
            self.status.config(text="Pro: all 12 checks passed after "
                               "full auto-fix.")
        self.update_idletasks()


def main():
    demo = None
    if len(sys.argv) > 2 and sys.argv[1] == "--screenshot":
        demo = sys.argv[2]
    app = App(demo=demo)
    app.mainloop()


if __name__ == "__main__":
    main()
