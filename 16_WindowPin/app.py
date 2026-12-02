#!/usr/bin/env python3
"""Window Pin + PiP — desktop GUI (v1.0).

tkinter app, Free/Pro gating, offline, no account.
Free: pin 1 window always-on-top (+ Alt+Z toggle).
Pro ($9.99 one-time, offline licence key): PiP + opacity +
click-through + remember settings per app.
Licence key format: WINPIN- + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): WINPIN-00000000.

On real Windows the app drives user32 / dwmapi through
win32_ops.RealWin32Backend. On Linux it runs in DEMO mode with
FakeWin32Backend (five simulated windows, calls recorded, no real
window is touched) and says so on screen. Win32 behaviour has NOT
been verified on a real Windows machine — see BUILD_REPORT.md.

Demo mode for Store screenshots:
    python3 app.py --screenshot good|bad|pro
"""

import os
import sys
import tempfile
import tkinter as tk
from tkinter import messagebox, ttk

import window_pin
from window_pin import Controller, ProRequiredError, validate_key
from win32_ops import FakeWin32Backend, make_backend

APP_TITLE = "Window Pin + PiP"
APP_VERSION = "1.0.0"
KEY_PREFIX = "WINPIN-"
TITLE_TRUNC = 52


def trunc(text, limit=TITLE_TRUNC):
    if len(text) <= limit:
        return text
    return text[:limit - 1] + "…"


class App(tk.Tk):
    def __init__(self, demo=None):
        super().__init__()
        self.title(f"{APP_TITLE} v{APP_VERSION}")
        self.geometry("1280x800")
        self.backend = make_backend()
        self.is_demo = getattr(self.backend, "is_simulation", False)
        settings = None
        if demo:
            # Demo runs must not write into the user's real settings.
            settings = os.path.join(tempfile.mkdtemp(prefix="winpin-"),
                                    "settings.json")
        self.ctl = Controller(self.backend, settings_path=settings)
        self.selected = None
        self.pip_toplevel = None
        self.pip_panel = None
        self.opacity_var = tk.IntVar(value=100)
        self.click_var = tk.BooleanVar(value=False)
        self.remember_var = tk.BooleanVar(value=False)
        self._build_ui()
        self.refresh_windows()
        self._register_hotkey()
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

        if self.is_demo:
            banner = ttk.Label(
                self, text="DEMO MODE — Win32 only runs on real "
                "Windows. Fake windows are listed below; no real "
                "window is touched.",
                foreground="#b00020", padding=(10, 0, 10, 4),
                font=("Segoe UI", 10, "bold"))
            banner.pack(fill="x")

        bar = ttk.Frame(self, padding=(10, 0, 10, 5))
        bar.pack(fill="x")
        ttk.Button(bar, text="Refresh windows",
                   command=self.refresh_windows).pack(side="left", padx=2)
        self.pin_btn = ttk.Button(bar, text="Pin window (always on top)",
                                  command=self.toggle_pin)
        self.pin_btn.pack(side="left", padx=2)
        self.pip_btn = ttk.Button(bar, text="Start PiP",
                                  command=self.start_pip)
        self.pip_btn.pack(side="left", padx=2)
        self.stop_pip_btn = ttk.Button(bar, text="Stop PiP",
                                       command=self.stop_pip)
        self.stop_pip_btn.pack(side="left", padx=2)
        self.hotkey_label = ttk.Label(bar, text="")
        self.hotkey_label.pack(side="left", padx=10)

        cols = ("window", "process", "state", "details")
        self.tree = ttk.Treeview(self, columns=cols, show="headings",
                                 height=11)
        # The hidden "#0" tree column still takes width by default;
        # force it to 0 or the visible columns overflow the window.
        self.tree.column("#0", width=0, stretch=False)
        for col, width in (("window", 400), ("process", 180),
                           ("state", 130), ("details", 420)):
            self.tree.heading(col, text=col.capitalize())
            self.tree.column(col, width=width, stretch=False)
        self.tree.pack(fill="both", expand=True, padx=10, pady=5)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.tag_configure("PINNED", foreground="#0a6d2b")

        detail = ttk.Frame(self, padding=(10, 0, 10, 5))
        detail.pack(fill="x")
        ttk.Label(detail, text="Selected:").pack(side="left")
        self.detail_label = ttk.Label(detail, text="No window selected.",
                                      wraplength=1180, justify="left")
        self.detail_label.pack(side="left", padx=4)

        ctrl = ttk.Frame(self, padding=(10, 0, 10, 5))
        ctrl.pack(fill="x")
        ttk.Label(ctrl, text="Opacity:").pack(side="left")
        self.opacity_scale = ttk.Scale(ctrl, from_=5, to=100,
                                       variable=self.opacity_var,
                                       length=180,
                                       command=self._on_opacity_slide)
        self.opacity_scale.pack(side="left", padx=4)
        self.opacity_label = ttk.Label(ctrl, text="100%")
        self.opacity_label.pack(side="left")
        self.apply_opacity_btn = ttk.Button(
            ctrl, text="Apply opacity", command=self.apply_opacity)
        self.apply_opacity_btn.pack(side="left", padx=6)
        self.click_check = ttk.Checkbutton(
            ctrl, text="Click-through", variable=self.click_var,
            command=self.apply_click_through)
        self.click_check.pack(side="left", padx=6)
        self.remember_check = ttk.Checkbutton(
            ctrl, text="Remember for this app",
            variable=self.remember_var, command=self.apply_remember)
        self.remember_check.pack(side="left", padx=6)

        self.notice = ttk.Label(self, text="", foreground="#b00020",
                                padding=(10, 0, 10, 4), wraplength=1240,
                                font=("Segoe UI", 10, "bold"))
        self.notice.pack(fill="x")

        keybar = ttk.Frame(self, padding=(10, 0, 10, 5))
        keybar.pack(fill="x")
        ttk.Label(keybar, text="Licence key:").pack(side="left")
        self.key_entry = ttk.Entry(keybar, width=24)
        self.key_entry.pack(side="left", padx=4)
        ttk.Button(keybar, text="Activate Pro",
                   command=self.activate).pack(side="left", padx=2)
        ttk.Label(keybar, text="Pro $9.99 one-time — PiP, opacity, "
                  "click-through, remember per app.").pack(side="left",
                                                           padx=8)

        self.status = ttk.Label(self, text="Select a window, then pin "
                                "it or start PiP.",
                                padding=(10, 0, 10, 8))
        self.status.pack(fill="x")
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ------------------------------------------------------------------
    def _register_hotkey(self):
        ok = self.ctl.register_hotkey()
        if self.is_demo:
            self.hotkey_label.config(
                text="Hotkey Alt+Z: Windows only (not registered "
                     "in this Linux demo)")
        elif ok:
            self.hotkey_label.config(
                text="Hotkey Alt+Z: registered (toggle pin on the "
                     "active window)")
        else:
            self.hotkey_label.config(text="Hotkey Alt+Z: not registered")

    def _on_opacity_slide(self, _value):
        self.opacity_label.config(text="%d%%" % self.opacity_var.get())

    def _on_close(self):
        self.stop_pip()
        self.destroy()

    # ------------------------------------------------------------------
    def _detail_text(self, w):
        """Full one-line state for a window (tree shows a truncated
        copy; the Selected line below the tree shows this in full)."""
        detail = ""
        if w["hwnd"] in self.ctl.opacity:
            detail += "Opacity %d%%. " % self.ctl.opacity[w["hwnd"]]
        if self.ctl.click_through.get(w["hwnd"]):
            detail += "Click-through. "
        saved = self.ctl.settings_for(w["process"])
        if saved:
            detail += "Saved: %d%%, click-through %s, PiP %s." % (
                saved.get("opacity", 100),
                "on" if saved.get("click_through") else "off",
                "on" if saved.get("pip") else "off")
        return detail

    def refresh_windows(self):
        try:
            windows = self.ctl.list_windows()
        except Exception as exc:  # noqa: BLE001 - show, don't crash
            self.status.config(text="Could not list windows: %s" % exc)
            return
        for item in self.tree.get_children():
            self.tree.delete(item)
        for w in windows:
            state = []
            if w["hwnd"] in self.ctl.pinned:
                state.append("Pinned")
            if self.ctl.pip_src and \
                    w["hwnd"] == self.ctl.pip_src["hwnd"]:
                state.append("PiP")
            tags = ("PINNED",) if state else ()
            self.tree.insert("", "end", iid=str(w["hwnd"]), values=(
                trunc(w["title"]), w["process"],
                " + ".join(state) if state else "—",
                trunc(self._detail_text(w), 60)), tags=tags)
        self._refresh_controls()

    def _on_select(self, _event):
        sel = self.tree.selection()
        if not sel:
            self.selected = None
            self.detail_label.config(text="No window selected.")
            self._refresh_controls()
            return
        hwnd = int(sel[0])
        self.selected = self.ctl.find_window(hwnd)
        if self.selected is None:
            self.selected = {"hwnd": hwnd, "title": sel[0],
                             "process": "unknown"}
        w = self.selected
        detail = self._detail_text(w)
        self.detail_label.config(
            text="%s  —  %s%s" % (w["title"], w["process"],
                                 ("  |  " + detail) if detail else ""))
        saved = self.ctl.settings_for(w["process"])
        if saved:
            self.opacity_var.set(saved.get("opacity", 100))
            self.click_var.set(bool(saved.get("click_through")))
            self.remember_var.set(True)
            self._on_opacity_slide(None)
        self._refresh_controls()

    def _refresh_controls(self):
        has_sel = self.selected is not None
        pinned = has_sel and \
            self.selected["hwnd"] in self.ctl.pinned
        self.pin_btn.config(
            text="Unpin window" if pinned
            else "Pin window (always on top)",
            state="normal" if has_sel else "disabled")
        self.pip_btn.config(
            state="normal" if (has_sel and self.ctl.pro
                               and self.ctl.pip is None) else "disabled")
        self.stop_pip_btn.config(
            state="normal" if self.ctl.pip is not None else "disabled")
        pro_state = "normal" if self.ctl.pro else "disabled"
        self.opacity_scale.config(state=pro_state)
        self.apply_opacity_btn.config(
            state="normal" if (has_sel and self.ctl.pro)
            else "disabled")
        self.click_check.config(state=pro_state)
        self.remember_check.config(state=pro_state)

    # ------------------------------------------------------------------
    def toggle_pin(self):
        if not self.selected:
            return
        w = self.selected
        if w["hwnd"] in self.ctl.pinned:
            if self.ctl.pin(w, on=False):
                self.status.config(text="Unpinned: %s." % w["title"])
            else:
                self.status.config(text=self.ctl.last_error)
        else:
            if self.ctl.pin(w, on=True):
                self.status.config(
                    text="Pinned: %s — always on top. Free allows "
                         "1 pinned window." % trunc(w["title"], 60))
            else:
                self.status.config(text=self.ctl.last_error)
                messagebox.showwarning("Free limit", self.ctl.last_error)
        self.refresh_windows()

    def start_pip(self):
        if not self.selected:
            return
        w = self.selected
        try:
            handle = self.ctl.start_pip(w, dest_hwnd=self._pip_dest_hwnd())
        except ProRequiredError as exc:
            self.notice.config(text=str(exc))
            self.status.config(text="PiP needs Pro.")
            return
        if handle is None:
            self.status.config(text=self.ctl.last_error)
            return
        self._show_pip_window(w, handle)
        mode = "DWM thumbnail" if handle.mode == "dwm" else \
            "fallback (source resized + pinned)"
        self.status.config(text="PiP active: %s — mode: %s."
                           % (trunc(w["title"], 60), mode))
        self.refresh_windows()

    def _pip_dest_hwnd(self):
        # The PiP host window must exist before DWM can paint into it.
        # In demo mode (Linux) there is no real DWM host: the fake
        # backend only records the call, and the preview is drawn
        # inside the main window instead (see _show_pip_window) —
        # a separate Toplevel is invisible to mss under this Xvfb.
        if self.is_demo:
            return 0x9001
        if self.pip_toplevel is None:
            self._create_pip_window("PiP")
        return self.pip_toplevel.winfo_id()

    def _create_pip_window(self, title):
        """Real PiP host: a borderless window (Windows only)."""
        win = tk.Toplevel(self)
        win.overrideredirect(True)
        win.geometry("%dx%d+%d+%d" % (window_pin.PIP_WIDTH,
                                      window_pin.PIP_HEIGHT,
                                      1280 - window_pin.PIP_WIDTH - 16,
                                      800 - window_pin.PIP_HEIGHT - 16))
        win.title(title)
        frame = tk.Frame(win, bg="#202020", highlightthickness=2,
                         highlightbackground="#888888")
        frame.pack(fill="both", expand=True)
        self.pip_title_label = tk.Label(
            frame, text=title, bg="#202020", fg="#ffffff",
            font=("Segoe UI", 11, "bold"))
        self.pip_title_label.pack(pady=(90, 4))
        tk.Label(frame, text="PiP preview — DWM thumbnail",
                 bg="#202020", fg="#bbbbbb",
                 font=("Segoe UI", 9)).pack()
        self.pip_toplevel = win

    def _create_pip_panel(self, title):
        """Demo-only in-window PiP preview (Linux screenshots).

        A separate Toplevel is not captured by mss under this Xvfb
        (verified with a minimal tkinter test: mapped=1, yet the
        screenshot shows only the main window), so the demo draws
        the preview as a panel placed over the main window instead.
        On real Windows the borderless Toplevel above is used.
        """
        panel = tk.Frame(self, bg="#202020", highlightthickness=2,
                         highlightbackground="#888888")
        panel.place(x=780, y=360, width=480, height=270)
        self.pip_title_label = tk.Label(
            panel, text=title, bg="#202020", fg="#ffffff",
            font=("Segoe UI", 11, "bold"))
        self.pip_title_label.pack(pady=(90, 4))
        tk.Label(panel, text="PiP preview (DEMO — DWM thumbnail "
                 "simulated)", bg="#202020", fg="#bbbbbb",
                 font=("Segoe UI", 9)).pack()
        self.pip_panel = panel

    def _show_pip_window(self, window, handle):
        if self.is_demo:
            if getattr(self, "pip_panel", None) is None:
                self._create_pip_panel(window["title"])
            self.pip_title_label.config(
                text="PiP — %s" % trunc(window["title"], 40))
            if handle.mode == "fallback":
                self.pip_title_label.config(
                    text="PiP (fallback) — %s" % trunc(window["title"], 40))
            return
        if self.pip_toplevel is None:
            self._create_pip_window(window["title"])
        self.pip_toplevel.deiconify()
        self.pip_title_label.config(
            text="PiP — %s" % trunc(window["title"], 40))
        if handle.mode == "fallback":
            self.pip_title_label.config(
                text="PiP (fallback) — %s" % trunc(window["title"], 40))

    def _destroy_pip_host(self):
        if self.pip_toplevel is not None:
            self.pip_toplevel.destroy()
            self.pip_toplevel = None
        if self.pip_panel is not None:
            self.pip_panel.destroy()
            self.pip_panel = None

    def stop_pip(self):
        if self.ctl.pip is None:
            self._destroy_pip_host()
            return
        if self.ctl.stop_pip():
            self.status.config(text="PiP stopped.")
        else:
            self.status.config(text=self.ctl.last_error)
        self._destroy_pip_host()
        self.refresh_windows()

    def apply_opacity(self):
        if not self.selected:
            return
        try:
            if self.ctl.set_opacity(self.selected,
                                    self.opacity_var.get()):
                self.status.config(
                    text="Opacity %d%% applied to %s."
                    % (self.opacity_var.get(),
                       trunc(self.selected["title"], 50)))
            else:
                self.status.config(text=self.ctl.last_error)
        except ProRequiredError as exc:
            self.notice.config(text=str(exc))
        self.refresh_windows()

    def apply_click_through(self):
        if not self.selected:
            return
        try:
            if self.ctl.set_click_through(self.selected,
                                          self.click_var.get()):
                self.status.config(
                    text="Click-through %s for %s."
                    % ("ON" if self.click_var.get() else "OFF",
                       trunc(self.selected["title"], 50)))
            else:
                self.status.config(text=self.ctl.last_error)
        except ProRequiredError as exc:
            self.notice.config(text=str(exc))
        self.refresh_windows()

    def apply_remember(self):
        if not self.selected:
            return
        try:
            entry = self.ctl.remember_app(
                self.selected, opacity=self.opacity_var.get(),
                click_through=self.click_var.get(),
                pip=self.ctl.pip_src is not None and
                self.ctl.pip_src["hwnd"] == self.selected["hwnd"])
            self.status.config(
                text="Settings saved for %s: opacity %d%%, "
                     "click-through %s, PiP %s."
                     % (self.selected["process"], entry["opacity"],
                        "on" if entry["click_through"] else "off",
                        "on" if entry["pip"] else "off"))
        except ProRequiredError as exc:
            self.notice.config(text=str(exc))
        self.refresh_windows()

    def activate(self):
        key = self.key_entry.get()
        if validate_key(key):
            self.ctl.pro = True
            self.pro_label.config(text="PRO version — unlocked")
            self.notice.config(text="")
            self.status.config(text="Pro unlocked. PiP, opacity, "
                               "click-through and per-app memory "
                               "enabled.")
            self._refresh_controls()
            self.refresh_windows()
        else:
            messagebox.showerror("Invalid key",
                                 "That licence key is not valid.")

    # ------------------------------------------------------------------
    def _select_hwnd(self, hwnd):
        self.tree.selection_set(str(hwnd))
        self._on_select(None)

    def _demo(self, mode):
        if mode == "good":
            self._select_hwnd(0x1002)  # Chrome — YouTube
            self.toggle_pin()
        elif mode == "bad":
            self._select_hwnd(0x1002)  # Chrome — YouTube
            try:
                self.ctl.start_pip(self.selected)
            except ProRequiredError as exc:
                self.notice.config(text=str(exc))
            self.status.config(
                text="PiP is a Pro feature — upgrade to Pro ($9.99) "
                     "to use Picture-in-Picture.")
        elif mode == "pro":
            self.key_entry.insert(0, "WINPIN-00000000")
            self.activate()
            self._select_hwnd(0x1003)  # VLC media player
            self.opacity_var.set(80)
            self._on_opacity_slide(None)
            self.click_var.set(True)
            self.remember_var.set(True)
            self.start_pip()
            self.apply_opacity()
            self.apply_click_through()
            self.apply_remember()
            self.status.config(
                text="Pro: PiP active (DWM thumbnail) on VLC media "
                     "player — opacity 80%, click-through ON, "
                     "settings remembered for vlc.exe.")
        # refresh_windows() rebuilds the tree and drops the visual
        # selection; re-select so the screenshot shows the row.
        self._select_hwnd(0x1003 if mode == "pro" else 0x1002)
        self.update_idletasks()


def main():
    demo = None
    if len(sys.argv) > 2 and sys.argv[1] == "--screenshot":
        demo = sys.argv[2]
    app = App(demo=demo)
    app.mainloop()


if __name__ == "__main__":
    main()
