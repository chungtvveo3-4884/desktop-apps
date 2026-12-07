#!/usr/bin/env python3
"""Podcast Audiogram Maker — desktop GUI (v1.0).

tkinter app, Free/Pro gating, offline, no account.
Turn podcast audio into a vertical (9:16) or square (1:1) video
with an animated waveform, cover art, episode title and a
progress bar — one click, batch a whole queue in Pro.

Free: 3 renders per run, Bars style only, 9:16 only, one file
at a time (no batch).
Pro ($14.99 one-time, offline licence key): unlimited renders,
all 3 waveform styles, 9:16 + 1:1, batch a whole queue, choose
output folder.
Licence key format: AUDI- + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): AUDI-00000000.

Honest limits (shown in the app):
- no automatic captions (no speech-to-text in v1.0).
- render time grows with episode length; a 60-minute episode
  takes minutes, and ffmpeg runs one file at a time.
- the waveform shows amplitude, not a transcript.
- WAV/FLAC/OGG sources are re-encoded to AAC 192k; MP3/AAC
  sources are copied untouched.

Demo / screenshot mode:
    python3 app.py --screenshot <output-path> <mode>
    good|bad|pro — the app renders its own screenshot with mss,
    saves it, and exits.
"""

import os
import sys
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import audiogram

APP_TITLE = "Podcast Audiogram Maker"
APP_VERSION = "1.0.0"
KEY_PREFIX = "AUDI-"

LIMITS_TEXT = (
    "Honest limits: no automatic captions (no speech-to-text in "
    "v1.0). Render time grows with episode length \u2014 a "
    "60-minute episode takes minutes, one file at a time. The "
    "waveform shows amplitude, not a transcript. WAV/FLAC/OGG "
    "sources are re-encoded to AAC 192k; MP3/AAC are copied "
    "untouched."
)

STYLE_LABELS = [audiogram.STYLES[k]["label"] for k in audiogram.STYLES]
STYLE_KEYS = list(audiogram.STYLES)
ASPECT_LABELS = list(audiogram.ASPECTS)
BG_LABELS = list(audiogram.BG_COLORS)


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
        self.files = []  # dicts: path, info, status, output
        self.cover_path = ""
        self.outdir = ""
        self.rendered_count = 0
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
        ttk.Button(bar, text="Add audio files",
                   command=self.add_files).pack(side="left", padx=2)
        self.cover_btn = ttk.Button(bar, text="Cover image: none",
                                    command=self.pick_cover)
        self.cover_btn.pack(side="left", padx=2)
        self.render_btn = ttk.Button(bar, text="Render",
                                     command=self.render_all)
        self.render_btn.pack(side="left", padx=2)
        ttk.Button(bar, text="Clear",
                   command=self.clear_all).pack(side="left", padx=2)

        opts = ttk.Frame(self, padding=(10, 0, 10, 5))
        opts.pack(fill="x")
        ttk.Label(opts, text="Waveform:").pack(side="left")
        self.style_var = tk.StringVar(value="Bars")
        self.style_combo = ttk.Combobox(
            opts, textvariable=self.style_var,
            values=["Bars"], state="readonly", width=12)
        self.style_combo.pack(side="left", padx=4)
        ttk.Label(opts, text="Aspect:").pack(side="left", padx=(8, 0))
        self.aspect_var = tk.StringVar(value="9:16")
        self.aspect_combo = ttk.Combobox(
            opts, textvariable=self.aspect_var,
            values=["9:16"], state="readonly", width=7)
        self.aspect_combo.pack(side="left", padx=4)
        ttk.Label(opts, text="Background:").pack(
            side="left", padx=(8, 0))
        self.bg_var = tk.StringVar(value="Dark navy")
        ttk.Combobox(opts, textvariable=self.bg_var,
                     values=BG_LABELS, state="readonly",
                     width=12).pack(side="left", padx=4)
        ttk.Label(opts, text="Output folder (Pro):").pack(
            side="left", padx=(8, 0))
        self.outdir_var = tk.StringVar(value="(same as source)")
        self.outdir_entry = ttk.Entry(opts, textvariable=self.outdir_var,
                                      width=28, state="disabled")
        self.outdir_entry.pack(side="left", padx=4)
        self.outdir_btn = ttk.Button(opts, text="Browse\u2026",
                                     command=self.pick_outdir,
                                     state="disabled")
        self.outdir_btn.pack(side="left", padx=2)

        titles = ttk.Frame(self, padding=(10, 0, 10, 5))
        titles.pack(fill="x")
        ttk.Label(titles, text="Episode title:").pack(side="left")
        self.title_var = tk.StringVar()
        ttk.Entry(titles, textvariable=self.title_var,
                  width=52).pack(side="left", padx=4)
        ttk.Label(titles, text="Subtitle:").pack(
            side="left", padx=(8, 0))
        self.subtitle_var = tk.StringVar()
        ttk.Entry(titles, textvariable=self.subtitle_var,
                  width=34).pack(side="left", padx=4)

        cols = ("file", "dur", "style", "aspect", "status", "output")
        self.tree = ttk.Treeview(self, columns=cols, show="headings",
                                 height=15)
        for col, width in (("file", 330), ("dur", 80),
                           ("style", 90), ("aspect", 70),
                           ("status", 150), ("output", 490)):
            self.tree.heading(col, text={
                "file": "File", "dur": "Length", "style": "Waveform",
                "aspect": "Aspect", "status": "Status",
                "output": "Output"}.get(col, col))
            self.tree.column(col, width=width)
        self.tree.pack(fill="both", expand=True, padx=10, pady=5)
        self.tree.tag_configure("Done", foreground="#1a7a1a")
        self.tree.tag_configure("ERROR", foreground="#b00020")
        self.tree.tag_configure("Ready", foreground="#1a4d8f")

        keybar = ttk.Frame(self, padding=(10, 0, 10, 5))
        keybar.pack(fill="x")
        ttk.Label(keybar, text="Licence key:").pack(side="left")
        self.key_entry = ttk.Entry(keybar, width=24)
        self.key_entry.pack(side="left", padx=4)
        ttk.Button(keybar, text="Activate Pro",
                   command=self.activate).pack(side="left", padx=2)
        ttk.Label(keybar, text="Pro $14.99 one-time \u2014 unlimited "
                  "renders, all waveform styles, 9:16 + 1:1, batch "
                  "a whole queue, choose output folder.").pack(
                      side="left", padx=8)

        limits = ttk.Label(self, text=LIMITS_TEXT, padding=(10, 0, 10, 4),
                           wraplength=1240, justify="left")
        limits.pack(fill="x")
        self.status = ttk.Label(
            self, text="Add an MP3 or WAV file, pick a cover image, "
            "then Render. Free: 3 renders per run, Bars style, "
            "9:16 only.", padding=(10, 0, 10, 8))
        self.status.pack(fill="x")

    # ------------------------------------------------------------------
    def _refresh_tree(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        for entry in self.files:
            info = entry.get("info") or {}
            self.tree.insert("", "end", values=(
                os.path.basename(entry["path"]),
                (audiogram.format_time(info.get("duration", 0))
                 if info else "\u2014"),
                entry.get("style", ""),
                entry.get("aspect", ""),
                entry.get("status", ""),
                os.path.basename(entry.get("output") or "")),
                tags=(entry.get("status", ""),))

    def _style(self):
        label = self.style_var.get()
        for key in STYLE_KEYS:
            if audiogram.STYLES[key]["label"] == label:
                return key
        return "bars"

    def _add_paths(self, paths, quiet=False):
        added = 0
        for path in sorted(paths):
            if any(e["path"] == path for e in self.files):
                continue
            # Only renderable files count toward the Free limit;
            # rejected (ERROR) entries never consume a slot.
            ready = sum(1 for e in self.files
                        if e.get("status") == "Ready")
            if not self.pro and ready >= 1:
                if not quiet:
                    messagebox.showinfo(
                        "Free limit",
                        "Free version: one file at a time. Activate "
                        "Pro to batch a whole queue.")
                break
            try:
                audiogram.check_extension(
                    path, audiogram.SUPPORTED_AUDIO_EXTS, "Audio file")
            except audiogram.AudiogramError as exc:
                self.files.append({"path": path, "info": None,
                                   "status": "ERROR", "output": None,
                                   "error": str(exc),
                                   "style": "", "aspect": ""})
                continue
            self.files.append({"path": path, "info": None,
                               "status": "Ready", "output": None,
                               "error": "",
                               "style": self._style(),
                               "aspect": self.aspect_var.get()})
            added += 1
        if added:
            self._refresh_tree()
            self.status.config(
                text=f"Added {added} file(s). Set the episode title, "
                     "then Render.")
        else:
            self._refresh_tree()
        return added

    def add_files(self):
        paths = filedialog.askopenfilenames(
            title="Add audio files",
            filetypes=[("Audio files",
                        "*.mp3 *.wav *.m4a *.aac *.flac *.ogg"),
                       ("All files", "*.*")])
        if paths:
            self._add_paths(paths)

    def pick_cover(self):
        path = filedialog.askopenfilename(
            title="Pick cover image",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.webp *.bmp"),
                       ("All files", "*.*")])
        if not path:
            return
        info = audiogram.probe_image(path)
        if not info["ok"]:
            messagebox.showerror("Bad cover image", info["error"])
            return
        self.cover_path = path
        self.cover_btn.config(
            text=f"Cover: {os.path.basename(path)}")
        self.status.config(text=f"Cover image set: "
                           f"{os.path.basename(path)} "
                           f"({info['width']}x{info['height']}).")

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
    def render_all(self):
        todo = [e for e in self.files if e.get("status") == "Ready"]
        if not todo:
            messagebox.showinfo("Nothing to render",
                                "Add audio files first.")
            return
        if not self.pro:
            left = audiogram.free_renders_left(self.rendered_count)
            if left <= 0:
                messagebox.showinfo(
                    "Free limit",
                    "Free version: 3 renders per run. Activate Pro "
                    "for unlimited renders.")
                return
            todo = todo[:left]
        done = failed = 0
        for entry in todo:
            title = self.title_var.get().strip()
            if len(todo) > 1 and not title:
                title = ""
            ok, msg, out = audiogram.render_one(
                entry["path"],
                cover_path=self.cover_path or None,
                title=title,
                subtitle=self.subtitle_var.get().strip(),
                style=entry.get("style") or self._style(),
                aspect=entry.get("aspect") or self.aspect_var.get(),
                bg_color=audiogram.BG_COLORS[self.bg_var.get()],
                outdir=self.outdir if self.pro and self.outdir else None)
            if ok:
                entry["status"] = "Done"
                entry["output"] = out
                self.rendered_count += 1
                audiogram.record_render()
                done += 1
            else:
                entry["status"] = "ERROR"
                entry["error"] = msg
                failed += 1
            self._refresh_tree()
            self.update_idletasks()
        self.status.config(
            text=f"Rendered {done} file(s)"
                 + (f", {failed} failed." if failed else
                    " \u2014 done." if done else "."))
        if failed:
            messagebox.showwarning(
                "Some files failed",
                f"{failed} file(s) could not be rendered. "
                "See the Status column.")

    def _unlock_pro(self):
        self.pro = True
        self.pro_label.config(text="PRO version \u2014 unlocked")
        self.style_combo.config(values=STYLE_LABELS)
        self.aspect_combo.config(values=ASPECT_LABELS)
        self.outdir_entry.config(state="normal")
        self.outdir_btn.config(state="normal")

    def activate(self):
        key = self.key_entry.get()
        if audiogram.validate_key(key):
            self._unlock_pro()
            self._refresh_tree()
            self.status.config(text="Pro unlocked. Unlimited renders, "
                               "all waveform styles, 9:16 + 1:1, "
                               "batch a whole queue, choose output "
                               "folder.")
        else:
            messagebox.showerror("Invalid key",
                                 "That licence key is not valid.")

    # ------------------------------------------------------------------
    def _demo(self, mode):
        cover = resource_path(os.path.join("samples",
                                           "sample_cover.png"))
        if mode == "good":
            self.title_var.set("Ep 12 \u2014 The Last Train")
            self.subtitle_var.set("Midnight Case Files")
            self.cover_path = cover
            self.cover_btn.config(text="Cover: sample_cover.png")
            self._add_paths([resource_path(
                os.path.join("samples", "sample_ep1.mp3"))],
                quiet=True)
            for entry in self.files:
                entry["info"] = audiogram.probe_audio(entry["path"])
            self._refresh_tree()
            self.status.config(text="Free: 1 file ready \u2014 6s, "
                               "Bars, 9:16. Click Render.")
        elif mode == "bad":
            self._add_paths([resource_path(
                os.path.join("samples", "sample_bad.txt")),
                resource_path(os.path.join(
                    "samples", "sample_ep1.mp3"))], quiet=True)
            self.status.config(text="Free: 1 file rejected \u2014 "
                               "sample_bad.txt is not an audio file.")
        elif mode == "pro":
            self._unlock_pro()
            self.title_var.set("Ep 12 \u2014 The Last Train")
            self.subtitle_var.set("Midnight Case Files")
            self.cover_path = cover
            self.cover_btn.config(text="Cover: sample_cover.png")
            self.style_var.set("Wave")
            self.aspect_var.set("1:1")
            self._add_paths([
                resource_path(os.path.join(
                    "samples", "sample_ep1.mp3")),
                resource_path(os.path.join(
                    "samples", "sample_ep2.wav"))], quiet=True)
            tmp = tempfile.mkdtemp(prefix="audiogram_demo_")
            for entry in self.files:
                entry["info"] = audiogram.probe_audio(entry["path"])
            self._refresh_tree()
            self.update_idletasks()
            # Render both to the temp dir so the table shows Done.
            for entry in list(self.files):
                if entry.get("status") != "Ready":
                    continue
                ok, msg, out = audiogram.render_one(
                    entry["path"], cover_path=cover,
                    title=self.title_var.get(),
                    subtitle=self.subtitle_var.get(),
                    style="wave", aspect="1:1",
                    bg_color=audiogram.BG_COLORS[self.bg_var.get()],
                    outdir=tmp)
                if ok:
                    entry["status"] = "Done"
                    entry["output"] = out
                    self.rendered_count += 1
                else:
                    entry["status"] = "ERROR"
                    entry["error"] = msg
                self._refresh_tree()
                self.update_idletasks()
            self.status.config(text="Pro: 2 files rendered \u2014 "
                               "Wave style, 1:1, batch.")
        print("DEMO READY", flush=True)
        self.update_idletasks()


def main():
    out_path = None
    demo = None
    if len(sys.argv) > 3 and sys.argv[1] == "--screenshot":
        out_path = sys.argv[2]
        demo = sys.argv[3]
    elif len(sys.argv) > 2 and sys.argv[1] == "--screenshot":
        demo = sys.argv[2]
    app = App(demo=demo)
    if out_path:
        def snap():
            try:
                import mss
                with mss.mss() as s:
                    s.shot(mon=1, output=out_path)
                print("wrote", out_path)
            except Exception as exc:  # noqa: BLE001
                print(f"screenshot failed: {exc}", file=sys.stderr)
                app.destroy()
                sys.exit(2)
            app.destroy()
        app.after(1500, snap)
    app.mainloop()


if __name__ == "__main__":
    main()
