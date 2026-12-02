#!/usr/bin/env python3
"""Window Pin + PiP — engine / controller (v1.0).

Pure logic, no GUI and no direct Win32 calls: everything goes
through a `Win32Backend` (see win32_ops.py), so this module is fully
testable on Linux with `FakeWin32Backend`.

Free vs Pro (Pro $9.99 one-time, offline licence key):
  Free: pin ONE window always-on-top. Alt+Z toggle works.
  Pro : PiP + opacity + click-through + remember settings per app
        (keyed by process name, stored in a local JSON file).

Licence key format: `WINPIN-` + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): `WINPIN-00000000`.
"""

import json
import os
import re

from win32_ops import MOD_ALT, VK_Z, Win32UnavailableError

KEY_PREFIX = "WINPIN-"
KEY_RE = re.compile(r"^WINPIN-[0-9A-F]{8}$")
FREE_PIN_LIMIT = 1
PIP_WIDTH = 480
PIP_HEIGHT = 270


def validate_key(key):
    """True iff the key matches WINPIN- + 8 hex, digit-sum mod 16 == 0."""
    if not isinstance(key, str):
        return False
    key = key.strip().upper()
    if not KEY_RE.match(key):
        return False
    return sum(int(ch, 16) for ch in key.split("-")[1]) % 16 == 0


def default_settings_path():
    """Local per-user settings file (no network, no registry)."""
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    folder = os.path.join(base, "WindowPin")
    return os.path.join(folder, "settings.json")


class ProRequiredError(RuntimeError):
    """Raised when a Pro-only feature is used while Free."""


class Controller:
    """Owns window state, Free/Pro gating and per-app settings."""

    def __init__(self, backend, settings_path=None, pro=False):
        self.backend = backend
        self.pro = pro
        self.settings_path = settings_path or default_settings_path()
        self.pinned = {}        # hwnd -> {"title": str, "process": str}
        self.pip = None        # PipHandle or None
        self.pip_src = None    # {"hwnd","title","process"} for active PiP
        self.opacity = {}      # hwnd -> pct
        self.click_through = {}  # hwnd -> bool
        self.remember = {}     # process -> {"opacity","click_through","pip"}
        self.last_error = ""
        self._load_settings()

    # ------------------------------------------------------------ settings
    def _load_settings(self):
        try:
            with open(self.settings_path, encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                self.remember = data
        except (OSError, ValueError):
            self.remember = {}

    def save_settings(self):
        folder = os.path.dirname(self.settings_path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(self.settings_path, "w", encoding="utf-8") as fh:
            json.dump(self.remember, fh, indent=2, sort_keys=True)

    # ------------------------------------------------------------ windows
    def list_windows(self):
        return self.backend.list_windows()

    def find_window(self, hwnd):
        for w in self.list_windows():
            if w["hwnd"] == hwnd:
                return w
        return None

    # ------------------------------------------------------------ pin
    def pin(self, window, on=True):
        """Pin/unpin a window. Free may pin at most one window."""
        hwnd = window["hwnd"]
        if on and not self.pro and len(self.pinned) >= FREE_PIN_LIMIT \
                and hwnd not in self.pinned:
            self.last_error = (
                "Free version pins 1 window at a time. Unpin the "
                "current window or upgrade to Pro ($9.99) to pin "
                "more.")
            return False
        try:
            ok = self.backend.pin_window(hwnd, on)
        except Win32UnavailableError as exc:
            self.last_error = str(exc)
            return False
        if not ok:
            self.last_error = "SetWindowPos failed for %r." % (
                window["title"],)
            return False
        if on:
            self.pinned[hwnd] = window
        else:
            self.pinned.pop(hwnd, None)
        self.last_error = ""
        return True

    def unpin_all(self):
        for hwnd in list(self.pinned):
            self.backend.pin_window(hwnd, False)
        self.pinned.clear()

    def toggle_active_pin(self):
        """Alt+Z: pin/unpin the currently active (foreground) window."""
        hwnd = self.backend.get_active_window()
        if hwnd is None:
            self.last_error = "No active window found."
            return False
        if hwnd in self.pinned:
            return self.pin(self.pinned[hwnd], on=False)
        window = self.find_window(hwnd)
        if window is None:
            window = {"hwnd": hwnd, "title": "Active window",
                      "process": "unknown"}
        return self.pin(window, on=True)

    # ------------------------------------------------------------ PiP
    def start_pip(self, window, dest_hwnd=None):
        """PiP is Pro-only. Returns the PipHandle, or None on failure."""
        if not self.pro:
            raise ProRequiredError(
                "Picture-in-Picture is a Pro feature. Upgrade to Pro "
                "($9.99 one-time) to use PiP, opacity, click-through "
                "and per-app memory.")
        if self.pip is not None:
            self.stop_pip()
        try:
            handle = self.backend.start_pip(window["hwnd"],
                                            dest_hwnd=dest_hwnd)
        except Win32UnavailableError as exc:
            self.last_error = str(exc)
            return None
        self.pip = handle
        self.pip_src = window
        self.last_error = ""
        return handle

    def stop_pip(self):
        if self.pip is None:
            return True
        try:
            ok = self.backend.stop_pip(self.pip)
        except Win32UnavailableError as exc:
            self.last_error = str(exc)
            return False
        self.pip = None
        self.pip_src = None
        return bool(ok)

    # ------------------------------------------------------------ opacity
    def set_opacity(self, window, pct):
        """Opacity is Pro-only. pct 5..100; alpha = pct*255//100."""
        if not self.pro:
            raise ProRequiredError(
                "Opacity is a Pro feature. Upgrade to Pro ($9.99 "
                "one-time) to change window opacity.")
        if not 5 <= pct <= 100:
            raise ValueError("opacity pct must be 5..100, got %r" % pct)
        try:
            ok = self.backend.set_opacity(window["hwnd"], pct)
        except Win32UnavailableError as exc:
            self.last_error = str(exc)
            return False
        if ok:
            self.opacity[window["hwnd"]] = pct
        return bool(ok)

    # ------------------------------------------------------- click-through
    def set_click_through(self, window, on):
        """Click-through is Pro-only (WS_EX_TRANSPARENT)."""
        if not self.pro:
            raise ProRequiredError(
                "Click-through is a Pro feature. Upgrade to Pro "
                "($9.99 one-time) to make a window click-through.")
        try:
            ok = self.backend.set_click_through(window["hwnd"], on)
        except Win32UnavailableError as exc:
            self.last_error = str(exc)
            return False
        if ok:
            self.click_through[window["hwnd"]] = bool(on)
        return bool(ok)

    # ------------------------------------------------- per-app memory (Pro)
    def remember_app(self, window, opacity=None, click_through=None,
                     pip=False):
        """Remember settings for this window's process. Pro-only."""
        if not self.pro:
            raise ProRequiredError(
                "Remembering settings per app is a Pro feature. "
                "Upgrade to Pro ($9.99 one-time).")
        entry = {
            "opacity": opacity if opacity is not None else
            self.opacity.get(window["hwnd"], 100),
            "click_through": click_through if click_through is not None
            else self.click_through.get(window["hwnd"], False),
            "pip": bool(pip),
        }
        self.remember[window["process"]] = entry
        self.save_settings()
        return entry

    def forget_app(self, process):
        self.remember.pop(process, None)
        self.save_settings()

    def settings_for(self, process):
        """Saved settings for a process, or None."""
        return self.remember.get(process)

    def apply_remembered(self, window):
        """Apply saved settings for this window's process (Pro).

        Returns the applied entry, or None if nothing was saved.
        Opacity / click-through are applied through the backend;
        PiP is reported but NOT auto-started here — the GUI starts
        it so the PiP host window exists first.
        """
        entry = self.remember.get(window["process"])
        if entry is None:
            return None
        if entry.get("opacity") is not None:
            self.set_opacity(window, entry["opacity"])
        if entry.get("click_through") is not None:
            self.set_click_through(window, entry["click_through"])
        return entry

    # ------------------------------------------------------------ hotkey
    def register_hotkey(self):
        """Register Alt+Z. On Linux the fake backend records the call;
        the real backend only registers on Windows."""
        try:
            return bool(self.backend.register_hotkey(MOD_ALT, VK_Z))
        except Win32UnavailableError as exc:
            self.last_error = str(exc)
            return False
