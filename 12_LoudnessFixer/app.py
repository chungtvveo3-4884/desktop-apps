#!/usr/bin/env python3
"""Podcast Loudness Fixer — desktop GUI (v1.0).

tkinter app, Free/Pro gating, offline, no account.
Drag audio in, measure it, normalize it to the podcast standard:
stereo -16 LUFS / mono -19 LUFS, true peak -1 dBTP.

Free: 3 files per run, stereo -16 LUFS only, metadata dropped.
Pro ($14.99 one-time, offline licence key): batch a whole folder,
mono -19 LUFS + custom target, keep metadata, choose output folder.
Licence key format: LOUDNESS- + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): LOUDNESS-00000000.

Honest limits (shown in the app):
- loudnorm gain can raise the background noise floor.
- lossy in -> lossy out: normalizing an MP3 cannot restore the
  quality lost when it was encoded.
- no voice isolation, no noise removal, no de-essing.

Demo mode for Store screenshots:
    python3 app.py --screenshot good|bad|pro
"""

import os
import sys
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import loudness

APP_TITLE = "Podcast Loudness Fixer"
APP_VERSION = "1.0.0"
KEY_PREFIX = "LOUDNESS-"

LIMITS_TEXT = (
    "Honest limits: loudnorm gain can raise background noise. "
    "Lossy in \u2192 lossy out \u2014 normalizing an MP3 cannot restore "
    "the quality lost when it was encoded. No voice isolation, no "
    "noise removal, no de-essing."
)

PRESETS = {
    "Podcast stereo \u221216 LUFS": "stereo",
    "Podcast mono \u221219 LUFS": "mono",
    "Auto (stereo \u221216 / mono \u221219)": "auto",
    "Custom target\u2026": "custom",
}
FREE_PRESETS = ["Podcast stereo \u221216 LUFS"]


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
        self.files = []  # dicts: path, info, measured, result
        self.outdir = ""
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
        self.folder_btn = ttk.Button(bar, text="Add folder (Pro)",
                                     command=self.add_folder)
        self.folder_btn.pack(side="left", padx=2)
        ttk.Button(bar, text="Measure",
                   command=self.measure_all).pack(side="left", padx=2)
        self.norm_btn = ttk.Button(bar, text="Normalize",
                                   command=self.normalize_all)
        self.norm_btn.pack(side="left", padx=2)
        ttk.Button(bar, text="Export report",
                   command=self.export_report).pack(side="left", padx=2)
        ttk.Button(bar, text="Clear",
                   command=self.clear_all).pack(side="left", padx=2)

        opts = ttk.Frame(self, padding=(10, 0, 10, 5))
        opts.pack(fill="x")
        ttk.Label(opts, text="Target:").pack(side="left")
        self.preset_var = tk.StringVar(
            value="Podcast stereo \u221216 LUFS")
        self.preset_combo = ttk.Combobox(
            opts, textvariable=self.preset_var,
            values=FREE_PRESETS, state="readonly", width=34)
        self.preset_combo.pack(side="left", padx=4)
        ttk.Label(opts, text="Custom LUFS:").pack(side="left", padx=(8, 0))
        self.custom_var = tk.StringVar(value="-14.0")
        self.custom_entry = ttk.Entry(opts, textvariable=self.custom_var,
                                      width=7, state="disabled")
        self.custom_entry.pack(side="left", padx=4)
        ttk.Label(opts, text="Output folder (Pro):").pack(
            side="left", padx=(8, 0))
        self.outdir_var = tk.StringVar(value="(same as source)")
        self.outdir_entry = ttk.Entry(opts, textvariable=self.outdir_var,
                                      width=40, state="disabled")
        self.outdir_entry.pack(side="left", padx=4)
        self.outdir_btn = ttk.Button(opts, text="Browse\u2026",
                                     command=self.pick_outdir,
                                     state="disabled")
        self.outdir_btn.pack(side="left", padx=2)

        cols = ("file", "dur", "ch", "before", "tp", "lra", "after",
                "status")
        self.tree = ttk.Treeview(self, columns=cols, show="headings",
                                 height=15)
        for col, width in (("file", 330), ("dur", 70), ("ch", 50),
                           ("before", 110), ("tp", 100), ("lra", 70),
                           ("after", 110), ("status", 390)):
            self.tree.heading(col, text={
                "file": "File", "dur": "Length", "ch": "Ch",
                "before": "Before (LUFS)", "tp": "True peak",
                "lra": "LRA", "after": "After (LUFS)",
                "status": "Status"}.get(col, col))
            self.tree.column(col, width=width)
        self.tree.pack(fill="both", expand=True, padx=10, pady=5)
        self.tree.tag_configure("IN SPEC", foreground="#1a7a1a")
        self.tree.tag_configure("TOO LOUD", foreground="#b00020")
        self.tree.tag_configure("TOO QUIET", foreground="#b00020")
        self.tree.tag_configure("PEAK TOO HIGH", foreground="#b00020")
        self.tree.tag_configure("ERROR", foreground="#b00020")

        keybar = ttk.Frame(self, padding=(10, 0, 10, 5))
        keybar.pack(fill="x")
        ttk.Label(keybar, text="Licence key:").pack(side="left")
        self.key_entry = ttk.Entry(keybar, width=24)
        self.key_entry.pack(side="left", padx=4)
        ttk.Button(keybar, text="Activate Pro",
                   command=self.activate).pack(side="left", padx=2)
        ttk.Label(keybar, text="Pro $14.99 one-time \u2014 batch folders, "
                  "mono \u221219 LUFS + custom target, keep metadata, "
                  "choose output folder.").pack(side="left", padx=8)

        limits = ttk.Label(self, text=LIMITS_TEXT, padding=(10, 0, 10, 4),
                           wraplength=1240, justify="left")
        limits.pack(fill="x")
        self.status = ttk.Label(self, text="Add MP3, WAV or M4A files, "
                                "then Measure. Free: 3 files per run, "
                                "stereo \u221216 LUFS.",
                                padding=(10, 0, 10, 8))
        self.status.pack(fill="x")

    # ------------------------------------------------------------------
    def _target_for(self, info):
        mode = PRESETS.get(self.preset_var.get(), "stereo")
        if not self.pro or mode == "stereo":
            return loudness.TARGET_STEREO
        if mode == "mono":
            return loudness.TARGET_MONO
        if mode == "auto":
            return loudness.default_target(info["channels"])
        try:
            value = float(self.custom_var.get())
        except ValueError:
            return loudness.TARGET_STEREO
        return max(-30.0, min(-6.0, value))

    def _refresh_tree(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        for entry in self.files:
            measured = entry.get("measured")
            result = entry.get("result")
            info = entry.get("info") or {}
            if measured is None:
                before = tp = lra = "\u2014"
                status = entry.get("status", "")
            else:
                before = f"{measured['integrated']:.1f}"
                tp = f"{measured['true_peak']:.1f} dBTP"
                lra = f"{measured['lra']:.1f} LU"
                status = entry.get("status", "")
            after = (f"{result['after']['integrated']:.1f}"
                     if result else "\u2014")
            self.tree.insert("", "end", values=(
                os.path.basename(entry["path"]),
                (f"{info.get('duration', 0):.1f}s"
                 if info else "\u2014"),
                info.get("channels", "\u2014"),
                before, tp, lra, after, status), tags=(status,))

    def _add_paths(self, paths):
        added = 0
        for path in sorted(paths):
            try:
                loudness.check_extension(path)
            except loudness.LoudnessError:
                continue
            if any(e["path"] == path for e in self.files):
                continue
            if not self.pro and len(self.files) >= loudness.FREE_LIMIT:
                messagebox.showinfo(
                    "Free limit",
                    "Free version: 3 files per run. Activate Pro to "
                    "normalize a whole folder.")
                break
            self.files.append({"path": path, "info": None,
                               "measured": None, "result": None,
                               "status": ""})
            added += 1
        if added:
            self._refresh_tree()
            self.status.config(text=f"Added {added} file(s). "
                               "Click Measure, then Normalize.")
        return added

    def add_files(self):
        paths = filedialog.askopenfilenames(
            title="Add audio files",
            filetypes=[("Audio files", "*.mp3 *.wav *.m4a"),
                       ("All files", "*.*")])
        if paths:
            self._add_paths(paths)

    def add_folder(self):
        if not self.pro:
            messagebox.showinfo(
                "Pro feature",
                "Adding a whole folder is a Pro feature ($14.99).")
            return
        folder = filedialog.askdirectory(title="Add folder")
        if not folder:
            return
        found = []
        for root, _dirs, names in os.walk(folder):
            for name in names:
                if os.path.splitext(name)[1].lower() in \
                        loudness.SUPPORTED_EXTS:
                    found.append(os.path.join(root, name))
        self._add_paths(found)

    def pick_outdir(self):
        folder = filedialog.askdirectory(title="Output folder")
        if folder:
            self.outdir = folder
            self.outdir_var.set(folder)

    def clear_all(self):
        self.files = []
        self._refresh_tree()
        self.status.config(text="Cleared.")

    # ------------------------------------------------------------------
    def measure_all(self):
        if not self.files:
            messagebox.showinfo("Nothing to measure",
                                "Add audio files first.")
            return
        for entry in self.files:
            try:
                entry["info"] = loudness.probe_audio(entry["path"])
                entry["measured"] = loudness.measure_loudness(
                    entry["path"])
                target = self._target_for(entry["info"])
                status, _msgs = loudness.assess_loudness(
                    entry["measured"], target)
                entry["status"] = status
            except loudness.LoudnessError as exc:
                entry["status"] = "ERROR"
                entry["error"] = str(exc)
        self._refresh_tree()
        bad = sum(1 for e in self.files
                  if e.get("status") not in ("IN SPEC", ""))
        ok = sum(1 for e in self.files
                 if e.get("status") == "IN SPEC")
        self.status.config(
            text=f"Measured {len(self.files)} file(s): {ok} in spec, "
                 f"{bad} out of spec. Click Normalize to fix them.")

    def normalize_all(self, quiet=False, outdir=None):
        if not self.files:
            if not quiet:
                messagebox.showinfo("Nothing to normalize",
                                    "Add audio files first.")
            return
        done = failed = 0
        for entry in self.files:
            if entry.get("measured") is None:
                try:
                    entry["info"] = loudness.probe_audio(entry["path"])
                    entry["measured"] = loudness.measure_loudness(
                        entry["path"])
                except loudness.LoudnessError as exc:
                    entry["status"] = "ERROR"
                    entry["error"] = str(exc)
                    failed += 1
                    continue
            target = self._target_for(entry["info"])
            dst = None
            base_out = outdir if outdir is not None else (
                self.outdir if self.pro and self.outdir else None)
            if base_out:
                name = os.path.basename(
                    loudness.output_name(entry["path"]))
                dst = os.path.join(base_out, name)
            try:
                result = loudness.normalize_file(
                    entry["path"], dst, target_lufs=target,
                    keep_metadata=self.pro,
                    measured=entry["measured"])
                entry["result"] = result
                status, _msgs = loudness.assess_loudness(
                    result["after"], target)
                entry["status"] = status
                # NOTE: entry["measured"] stays the ORIGINAL measurement
                # so the Before column keeps showing the pre-fix value;
                # result["after"] is shown in the After column.
                done += 1
            except loudness.LoudnessError as exc:
                entry["status"] = "ERROR"
                entry["error"] = str(exc)
                failed += 1
        self._refresh_tree()
        self.status.config(
            text=f"Normalized {done} file(s)"
                 + (f", {failed} failed." if failed else
                    " \u2014 all in spec." if done else "."))
        if not quiet:
            if failed:
                messagebox.showwarning(
                    "Some files failed",
                    f"{failed} file(s) could not be normalized. "
                    "See the Status column.")
            else:
                messagebox.showinfo(
                    "Done",
                    f"{done} file(s) normalized to the podcast "
                    "standard. Output files end with _fixed.")

    def export_report(self):
        if not self.files:
            messagebox.showinfo("Nothing to export",
                                "Add and measure files first.")
            return
        path = filedialog.asksaveasfilename(
            title="Save loudness report",
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt")],
            initialfile="loudness_report.txt")
        if not path:
            return
        lines = [f"{APP_TITLE} v{APP_VERSION} \u2014 loudness report", ""]
        for entry in self.files:
            measured = entry.get("measured")
            result = entry.get("result")
            lines.append(os.path.basename(entry["path"]))
            if measured:
                lines.append(
                    f"  Before: {measured['integrated']:.1f} LUFS, "
                    f"true peak {measured['true_peak']:.1f} dBTP, "
                    f"LRA {measured['lra']:.1f} LU")
            if result:
                lines.append(
                    f"  After:  {result['after']['integrated']:.1f} "
                    f"LUFS (target {result['target']:.0f}), true peak "
                    f"{result['after']['true_peak']:.1f} dBTP, "
                    f"LRA {result['after']['lra']:.1f} LU")
                lines.append(f"  Output: {result['output']}")
            lines.append(f"  Status: {entry.get('status', '')}")
            lines.append("")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines))
        self.status.config(text=f"Report saved: {path}")

    def _unlock_pro(self):
        self.pro = True
        self.pro_label.config(text="PRO version \u2014 unlocked")
        self.preset_combo.config(values=list(PRESETS))
        self.folder_btn.config(text="Add folder")
        self.outdir_entry.config(state="normal")
        self.outdir_btn.config(state="normal")
        self.custom_entry.config(state="normal")

    def activate(self):
        key = self.key_entry.get()
        if loudness.validate_key(key):
            self._unlock_pro()
            self._refresh_tree()
            self.status.config(text="Pro unlocked. Batch folders, mono "
                               "\u221219 LUFS + custom target, keep "
                               "metadata, choose output folder.")
        else:
            messagebox.showerror("Invalid key",
                                 "That licence key is not valid.")

    # ------------------------------------------------------------------
    def _demo(self, mode):
        if mode == "good":
            self._add_paths([resource_path(
                os.path.join("samples", "sample_good.wav"))])
            self.measure_all()
            self.status.config(text="Free: 1 file in spec \u2014 "
                               "\u221216.0 LUFS, true peak \u221215.3 dBTP.")
        elif mode == "bad":
            self._add_paths([
                resource_path(os.path.join(
                    "samples", "sample_bad_loud.mp3")),
                resource_path(os.path.join(
                    "samples", "sample_bad_quiet.wav"))])
            self.measure_all()
            self.status.config(text="Free: 2 files out of spec \u2014 "
                               "one too loud, one too quiet.")
        elif mode == "pro":
            self._unlock_pro()
            self._add_paths([
                resource_path(os.path.join(
                    "samples", "sample_bad_loud.mp3")),
                resource_path(os.path.join(
                    "samples", "sample_bad_quiet.wav"))])
            tmp = tempfile.mkdtemp(prefix="loudness_demo_")
            self.normalize_all(quiet=True, outdir=tmp)
            self.status.config(text="Pro: 2 files normalized to "
                               "\u221216 LUFS \u2014 both in spec, "
                               "true peak under \u22121 dBTP.")
        # Marker for the screenshot script: the demo work is done and
        # the window is about to enter mainloop.
        print("DEMO READY", flush=True)
        self.update_idletasks()


def main():
    demo = None
    if len(sys.argv) > 2 and sys.argv[1] == "--screenshot":
        demo = sys.argv[2]
    app = App(demo=demo)
    app.mainloop()


if __name__ == "__main__":
    main()
