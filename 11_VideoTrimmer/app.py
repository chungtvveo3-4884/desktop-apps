#!/usr/bin/env python3
"""Simple Lossless Video Trimmer — desktop GUI (v1.0).

tkinter app, Free/Pro gating, offline, no account. Drives a bundled
ffmpeg binary (ffmpeg.exe next to the exe on Windows, ffmpeg on
PATH otherwise) with stream-copy commands — nothing is re-encoded.

Free: trim 1 segment per video, 3 videos per day.
Pro ($9.99 one-time, offline licence key): unlimited trims,
multi-segment merge, extract audio, batch folder.
Licence key format: VIDTRIM- + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): VIDTRIM-00000000.

HONEST LIMIT shown in the window at all times: cuts snap to the
nearest keyframe — frame-exact cuts need re-encoding, which this
app does not do.

Demo mode for Store screenshots:
    python3 app.py --screenshot good|bad|pro
"""

import os
import sys
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import video_trim

APP_TITLE = "Simple Lossless Video Trimmer"
APP_VERSION = "1.0.0"
VIDEO_TYPES = [("Video files", "*.mp4 *.mov *.mkv *.avi *.webm *.m4v"),
               ("All files", "*.*")]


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
        self.video_path = ""
        self.info = None
        self.segments = []          # [{path, label}] trimmed temp files
        self._tmpdir = tempfile.mkdtemp(prefix="vidtrim_")
        self._syncing = False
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
        ttk.Button(bar, text="Open video",
                   command=self.open_video).pack(side="left", padx=2)
        ttk.Button(bar, text="Load sample",
                   command=self.load_sample).pack(side="left", padx=2)
        self.trim_btn = ttk.Button(bar, text="Trim & save",
                                   command=self.do_trim)
        self.trim_btn.pack(side="left", padx=2)
        self.audio_btn = ttk.Button(bar, text="Extract audio (Pro)",
                                    command=self.do_extract_audio)
        self.audio_btn.pack(side="left", padx=2)
        self.batch_btn = ttk.Button(bar, text="Batch folder (Pro)",
                                    command=self.do_batch)
        self.batch_btn.pack(side="left", padx=2)
        self.left_label = ttk.Label(bar, text="Free: 3 trims left today")
        self.left_label.pack(side="right")

        info = ttk.LabelFrame(self, text="Video", padding=8)
        info.pack(fill="x", padx=10, pady=5)
        self.file_label = ttk.Label(info, text="No video loaded.",
                                    font=("Segoe UI", 11))
        self.file_label.pack(anchor="w")
        self.meta_label = ttk.Label(info, text="")
        self.meta_label.pack(anchor="w")

        rng = ttk.LabelFrame(self, text="Cut range — drag the two "
                             "handles, or type a time (M:SS.s)",
                             padding=8)
        rng.pack(fill="x", padx=10, pady=5)
        ttk.Label(rng, text="Start:").grid(row=0, column=0, sticky="e")
        self.start_entry = ttk.Entry(rng, width=12)
        self.start_entry.grid(row=0, column=1, padx=4)
        self.start_entry.bind("<Return>", self._entry_changed)
        self.start_entry.bind("<FocusOut>", self._entry_changed)
        self.start_scale = ttk.Scale(rng, from_=0, to=10, value=0,
                                     orient="horizontal",
                                     command=self._start_moved)
        self.start_scale.grid(row=0, column=2, sticky="we", padx=4)
        self.start_show = ttk.Label(rng, text="0:00.0", width=9)
        self.start_show.grid(row=0, column=3)
        ttk.Label(rng, text="End:").grid(row=1, column=0, sticky="e")
        self.end_entry = ttk.Entry(rng, width=12)
        self.end_entry.grid(row=1, column=1, padx=4)
        self.end_entry.bind("<Return>", self._entry_changed)
        self.end_entry.bind("<FocusOut>", self._entry_changed)
        self.end_scale = ttk.Scale(rng, from_=0, to=10, value=10,
                                   orient="horizontal",
                                   command=self._end_moved)
        self.end_scale.grid(row=1, column=2, sticky="we", padx=4)
        self.end_show = ttk.Label(rng, text="0:10.0", width=9)
        self.end_show.grid(row=1, column=3)
        rng.columnconfigure(2, weight=1)
        self.clip_label = ttk.Label(rng, text="Clip length: 0:10.0",
                                    font=("Segoe UI", 11, "bold"))
        self.clip_label.grid(row=2, column=0, columnspan=4,
                             sticky="w", pady=(4, 0))
        self.range_error = ttk.Label(rng, text="", foreground="#b00020")
        self.range_error.grid(row=3, column=0, columnspan=4, sticky="w")
        ttk.Label(rng, text="⚠ " + video_trim.KEYFRAME_NOTE,
                  foreground="#8a6d00", wraplength=1220).grid(
                      row=4, column=0, columnspan=4, sticky="w",
                      pady=(4, 0))

        seg = ttk.LabelFrame(self, text="Merge segments (Pro) — "
                             "add the current range as a segment, "
                             "then merge them into one video", padding=8)
        seg.pack(fill="x", padx=10, pady=5)
        self.seg_list = tk.Listbox(seg, height=3)
        self.seg_list.pack(side="left", fill="x", expand=True)
        segbtns = ttk.Frame(seg)
        segbtns.pack(side="left", padx=6)
        self.add_seg_btn = ttk.Button(segbtns, text="Add segment (Pro)",
                                      command=self.add_segment)
        self.add_seg_btn.pack(fill="x", pady=2)
        ttk.Button(segbtns, text="Remove selected",
                   command=self.remove_segment).pack(fill="x", pady=2)
        self.merge_btn = ttk.Button(segbtns, text="Merge segments (Pro)",
                                    command=self.do_merge)
        self.merge_btn.pack(fill="x", pady=2)

        keybar = ttk.Frame(self, padding=(10, 0, 10, 5))
        keybar.pack(fill="x")
        ttk.Label(keybar, text="Licence key:").pack(side="left")
        self.key_entry = ttk.Entry(keybar, width=24)
        self.key_entry.pack(side="left", padx=4)
        ttk.Button(keybar, text="Activate Pro",
                   command=self.activate).pack(side="left", padx=2)
        ttk.Label(keybar, text="Pro $9.99 one-time — unlimited trims, "
                  "merge, extract audio, batch.").pack(side="left",
                                                       padx=8)

        logf = ttk.LabelFrame(self, text="Log", padding=8)
        logf.pack(fill="both", expand=True, padx=10, pady=5)
        self.log = tk.Text(logf, height=6, state="disabled")
        self.log.pack(fill="both", expand=True)

        self.status = ttk.Label(self, text="Open a video to start — "
                                "trimming never re-encodes, so the "
                                "quality stays exactly as recorded.",
                                padding=(10, 0, 10, 8))
        self.status.pack(fill="x")
        self._refresh_left()
        self._set_range(0.0, 10.0, duration=10.0)

    # ------------------------------------------------------------------
    def _log(self, text):
        self.log.config(state="normal")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.config(state="disabled")

    def _refresh_left(self):
        if self.pro:
            self.left_label.config(text="Pro: unlimited trims")
        else:
            left = video_trim.free_trims_left()
            self.left_label.config(
                text=f"Free: {left} trim{'s' if left != 1 else ''} "
                     f"left today")

    def _set_range(self, start, end, duration=None):
        self._syncing = True
        try:
            if duration is None:
                duration = self.info["duration"] if self.info else 10.0
            for scale, value in ((self.start_scale, start),
                                 (self.end_scale, end)):
                scale.config(to=max(duration, 0.1))
                scale.set(value)
            for entry, value in ((self.start_entry, start),
                                 (self.end_entry, end)):
                entry.delete(0, "end")
                entry.insert(0, video_trim.format_time(value))
            self.start_show.config(
                text=video_trim.format_time(start))
            self.end_show.config(text=video_trim.format_time(end))
            self.clip_label.config(
                text=f"Clip length: "
                     f"{video_trim.format_time(max(0.0, end - start))}")
        finally:
            self._syncing = False
        self._check_range()

    def _read_range(self):
        try:
            start = video_trim.parse_time(self.start_entry.get())
        except ValueError:
            return None, None, "Start time is not a valid time."
        try:
            end = video_trim.parse_time(self.end_entry.get())
        except ValueError:
            return None, None, "End time is not a valid time."
        return start, end, ""

    def _check_range(self):
        start, end, err = self._read_range()
        if err:
            self.range_error.config(text=err)
            return err
        duration = self.info["duration"] if self.info else None
        err = video_trim.validate_range(start, end, duration)
        self.range_error.config(text=err)
        return err

    def _start_moved(self, _value):
        if self._syncing:
            return
        self._set_range(self.start_scale.get(), self.end_scale.get())

    def _end_moved(self, _value):
        if self._syncing:
            return
        self._set_range(self.start_scale.get(), self.end_scale.get())

    def _entry_changed(self, _event):
        start, end, err = self._read_range()
        if err:
            self._check_range()
            return
        self._set_range(start, end)

    # ------------------------------------------------------------------
    def _load_video(self, path, label):
        ffmpeg = video_trim.find_ffmpeg()
        if not ffmpeg:
            self.status.config(text="ffmpeg not found — the app needs "
                               "its bundled ffmpeg.exe next to it.")
            self._log("ERROR: ffmpeg not found.")
            return False
        info = video_trim.probe_video(path, ffmpeg)
        if not info["ok"]:
            self.status.config(text=f"Could not open this file: "
                               f"{info['error']}")
            self._log(f"ERROR opening {os.path.basename(path)}: "
                      f"{info['error']}")
            return False
        self.video_path = path
        self.info = info
        self.segments = []
        self.seg_list.delete(0, "end")
        self.file_label.config(text=os.path.basename(path))
        audio = (f"{info['audio_codec']} audio" if info["has_audio"]
                 else "no audio track")
        self.meta_label.config(
            text=f"Duration {video_trim.format_time(info['duration'])}  •  "
                 f"{info['width']}x{info['height']}  •  "
                 f"{info['video_codec']}  •  {audio}")
        self._set_range(0.0, info["duration"], duration=info["duration"])
        self.status.config(text=f"Loaded {label}. Drag the handles to "
                           "pick your cut, then Trim & save.")
        self._log(f"Opened {os.path.basename(path)} "
                  f"({video_trim.format_time(info['duration'])}, "
                  f"{info['width']}x{info['height']}, "
                  f"{info['video_codec']})")
        return True

    def open_video(self):
        path = filedialog.askopenfilename(title="Open video",
                                          filetypes=VIDEO_TYPES)
        if not path:
            return
        self._load_video(path, os.path.basename(path))

    def load_sample(self):
        path = resource_path(os.path.join("samples", "sample.mp4"))
        if not os.path.exists(path):
            messagebox.showerror("Missing sample",
                                 f"Sample file not found:\n{path}")
            return
        self._load_video(path, "sample.mp4")

    # ------------------------------------------------------------------
    def _need_video(self):
        if not self.video_path or not self.info:
            messagebox.showinfo("No video", "Open a video first.")
            return False
        return True

    def _need_pro(self, feature):
        if self.pro:
            return True
        messagebox.showinfo("Pro feature",
                            f"{feature} needs Pro ($9.99 one-time). "
                            "Enter a licence key below to unlock it.")
        return False

    def _check_free_limit(self):
        if self.pro:
            return True
        if video_trim.free_trims_left() <= 0:
            messagebox.showinfo("Free limit reached",
                                "You used your 3 free trims for today. "
                                "Upgrade to Pro ($9.99 one-time) for "
                                "unlimited trims.")
            return False
        return True

    def do_trim(self, quiet=False):
        if not self._need_video():
            return
        err = self._check_range()
        if err:
            if not quiet:
                messagebox.showerror("Bad range", err)
            return
        if not self._check_free_limit():
            return
        start, end, _ = self._read_range()
        out = video_trim.suggest_output(self.video_path, "trim")
        path = out if quiet else filedialog.asksaveasfilename(
            title="Save trimmed video", initialfile=os.path.basename(out),
            initialdir=os.path.dirname(out),
            defaultextension=os.path.splitext(out)[1],
            filetypes=[("Video files", "*" + os.path.splitext(out)[1]),
                       ("All files", "*.*")])
        if not path:
            return
        cmd = video_trim.build_trim_cmd(self.video_path, start, end,
                                        path, video_trim.find_ffmpeg())
        self._log("$ " + " ".join(cmd))
        self.status.config(text="Trimming (no re-encoding)…")
        self.update_idletasks()
        ok, msg = video_trim.run_trim(self.video_path, start, end, path)
        if ok:
            if not self.pro:
                video_trim.record_free_trim()
                self._refresh_left()
            self._log(f"OK: {msg} "
                      f"({video_trim.format_time(end - start)} clip)")
            self.status.config(text=f"{msg} — quality unchanged, "
                               "nothing was re-encoded.")
        else:
            self._log(f"ERROR: {msg}")
            self.status.config(text=f"Trim failed: {msg}")
            if not quiet:
                messagebox.showerror("Trim failed", msg)

    def add_segment(self):
        if not self._need_video() or not self._need_pro("Merging"):
            return
        err = self._check_range()
        if err:
            messagebox.showerror("Bad range", err)
            return
        start, end, _ = self._read_range()
        tmp = os.path.join(self._tmpdir,
                           f"seg{len(self.segments) + 1}"
                           f"{os.path.splitext(self.video_path)[1]}")
        ok, msg = video_trim.run_trim(self.video_path, start, end, tmp)
        if not ok:
            messagebox.showerror("Segment failed", msg)
            return
        label = (f"{os.path.basename(self.video_path)}  "
                 f"{video_trim.format_time(start)} → "
                 f"{video_trim.format_time(end)}")
        self.segments.append({"path": tmp, "label": label})
        self.seg_list.insert("end", label)
        self._log(f"Segment added: {label}")
        self.status.config(text=f"{len(self.segments)} segment(s) "
                           "queued — add more or Merge segments.")

    def remove_segment(self):
        sel = self.seg_list.curselection()
        if not sel:
            return
        idx = sel[0]
        self.seg_list.delete(idx)
        del self.segments[idx]
        self.status.config(text=f"{len(self.segments)} segment(s) "
                           "queued.")

    def do_merge(self):
        if not self._need_pro("Merging"):
            return
        if len(self.segments) < 2:
            messagebox.showinfo("Need 2 segments",
                                "Add at least 2 segments first.")
            return
        base = (self.video_path or "merged").rsplit(".", 1)[0]
        out = video_trim.suggest_output(base + ".mp4", "merged")
        path = filedialog.asksaveasfilename(
            title="Save merged video", initialfile=os.path.basename(out),
            initialdir=os.path.dirname(out),
            defaultextension=".mp4",
            filetypes=[("Video files", "*.mp4"), ("All files", "*.*")])
        if not path:
            return
        ok, msg = video_trim.run_merge(
            [s["path"] for s in self.segments], path)
        if ok:
            self._log(f"OK: {msg} ({len(self.segments)} segments)")
            self.status.config(text=f"{msg} — segments joined "
                               "without re-encoding.")
        else:
            self._log(f"ERROR: {msg}")
            self.status.config(text=f"Merge failed: {msg}")
            messagebox.showerror("Merge failed", msg)

    def do_extract_audio(self):
        if not self._need_video() or not self._need_pro("Extract audio"):
            return
        if not self.info["has_audio"]:
            messagebox.showinfo("No audio",
                                "This video has no audio track.")
            return
        ext = video_trim.audio_output_ext(self.info["audio_codec"])
        out = video_trim.suggest_output(self.video_path, "audio", ext=ext)
        path = filedialog.asksaveasfilename(
            title="Save audio", initialfile=os.path.basename(out),
            initialdir=os.path.dirname(out),
            defaultextension=ext,
            filetypes=[("Audio files", "*" + ext),
                       ("All files", "*.*")])
        if not path:
            return
        ok, msg = video_trim.run_extract_audio(self.video_path, path)
        if ok:
            self._log(f"OK: {msg} (audio copied, not re-encoded)")
            self.status.config(text=f"{msg} — audio copied without "
                               "re-encoding.")
        else:
            self._log(f"ERROR: {msg}")
            self.status.config(text=f"Extract failed: {msg}")
            messagebox.showerror("Extract failed", msg)

    def do_batch(self):
        if not self._need_video() or not self._need_pro("Batch"):
            return
        err = self._check_range()
        if err:
            messagebox.showerror("Bad range", err)
            return
        folder = filedialog.askdirectory(title="Pick a folder of videos")
        if not folder:
            return
        start, end, _ = self._read_range()
        exts = (".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v")
        files = sorted(f for f in os.listdir(folder)
                       if f.lower().endswith(exts))
        if not files:
            messagebox.showinfo("No videos",
                                "That folder has no video files.")
            return
        done = failed = 0
        for name in files:
            src = os.path.join(folder, name)
            info = video_trim.probe_video(src)
            if not info["ok"]:
                self._log(f"SKIP {name}: {info['error']}")
                failed += 1
                continue
            s = min(start, info["duration"])
            e = min(end, info["duration"])
            if e <= s:
                self._log(f"SKIP {name}: range outside video length")
                failed += 1
                continue
            out = video_trim.suggest_output(src, "trim")
            ok, msg = video_trim.run_trim(src, s, e, out)
            if ok:
                done += 1
                self._log(f"OK {name}: {msg}")
            else:
                failed += 1
                self._log(f"FAIL {name}: {msg}")
        self.status.config(text=f"Batch done: {done} trimmed, "
                           f"{failed} skipped/failed.")
        messagebox.showinfo("Batch done",
                            f"{done} video(s) trimmed, {failed} "
                            "skipped or failed. See the log.")

    def _set_pro_ui(self):
        self.pro_label.config(text="PRO version — unlocked")
        self.audio_btn.config(text="Extract audio")
        self.batch_btn.config(text="Batch folder")
        self.add_seg_btn.config(text="Add segment")
        self.merge_btn.config(text="Merge segments")
        self._refresh_left()

    def activate(self):
        key = self.key_entry.get()
        if video_trim.validate_key(key):
            self.pro = True
            self._set_pro_ui()
            self.status.config(text="Pro unlocked. Unlimited trims, "
                               "merge, extract audio, batch.")
        else:
            messagebox.showerror("Invalid key",
                                 "That licence key is not valid.")

    # ------------------------------------------------------------------
    def _demo(self, mode):
        if mode == "good":
            self.load_sample()
            self._set_range(2.0, 8.0)
            self._log("$ ffmpeg -y -ss 00:00:02.000 -to 00:00:08.000 "
                      "-i sample.mp4 -c copy sample_trim.mp4")
            self.status.config(text="Ready: trim 0:02.0 → 0:08.0 "
                               "(0:06.0 clip, no re-encoding).")
        elif mode == "bad":
            self.load_sample()
            self._set_range(8.0, 2.0)
            self.status.config(text="End (0:02.0) must be after "
                               "Start (0:08.0) — fix the range first.")
        elif mode == "pro":
            self.pro = True
            self._set_pro_ui()
            self.load_sample()
            self._set_range(1.0, 4.0)
            for label in ("sample.mp4  0:01.0 → 0:04.0",
                          "sample.mp4  0:05.0 → 0:09.0"):
                self.seg_list.insert("end", label)
            self.segments = [{"path": "demo1", "label": "demo1"},
                             {"path": "demo2", "label": "demo2"}]
            self._log("$ ffmpeg -y -f concat -safe 0 -i segments.txt "
                      "-c copy sample_merged.mp4")
            self.status.config(text="Pro: 2 segments queued — Merge "
                               "ready. Extract audio available.")
        self.update_idletasks()


def main():
    demo = None
    if len(sys.argv) > 2 and sys.argv[1] == "--screenshot":
        demo = sys.argv[2]
    app = App(demo=demo)
    app.mainloop()


if __name__ == "__main__":
    main()
