#!/usr/bin/env python3
"""Win32 backend for Window Pin + PiP (v1.0).

All real Windows API access lives in this module, behind one small
interface (`Win32Backend`), so the rest of the app can be tested on
Linux with a fake backend and the GUI can run in demo mode there.

Two implementations:

* `RealWin32Backend` — ctypes calls into user32 / dwmapi. Only
  available on Windows (`available` is False elsewhere); on
  non-Windows every operation raises `Win32UnavailableError` with a
  clear message instead of crashing the app. For testability the
  ctypes libraries can be injected (`user32=`, `dwmapi=`), so tests
  can assert exactly which Win32 function was called with which
  arguments without a real Windows machine.
* `FakeWin32Backend` — in-memory stand-in used on Linux / in demo
  mode. It lists five plausible windows, records every call in
  `calls`, and simulates pin / opacity / click-through state. It
  can also simulate a DWM failure (`dwm_fail=True`) to exercise the
  PiP fallback path.

PiP design (see README for the full note):
  primary  — DWM thumbnail: `DwmRegisterThumbnail` +
             `DwmUpdateThumbnailProperties`, hosted in a borderless
             tkinter window. The live thumbnail mirrors the source
             window; the source window itself is untouched.
  fallback — if `DwmRegisterThumbnail` returns an error, the source
             window itself is resized to a small frame and pinned
             topmost in the bottom-right corner of the screen, and
             the fallback is recorded in the log / status line.

Win32 constants used (documented so the values can be checked
against MSDN without a Windows machine):

  HWND_TOPMOST = -1, HWND_NOTOPMOST = -2
  SWP_NOSIZE = 0x0001, SWP_NOMOVE = 0x0002, SWP_SHOWWINDOW = 0x0040
  GWL_EXSTYLE = -20
  WS_EX_LAYERED = 0x00080000, WS_EX_TRANSPARENT = 0x00000020
  LWA_ALPHA = 0x00000002
  MOD_ALT = 0x0001, VK_Z = 0x5A (hotkey Alt+Z)
  DWM_TNP_RECTDESTINATION = 0x00000001, DWM_TNP_RECTSOURCE = 0x00000002,
  DWM_TNP_OPACITY = 0x00000004, DWM_TNP_VISIBLE = 0x00000008,
  DWM_TNP_SOURCECLIENTAREAONLY = 0x00000010
"""

import ctypes
import platform

# ---------------------------------------------------------------- constants
HWND_TOPMOST = -1
HWND_NOTOPMOST = -2
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_SHOWWINDOW = 0x0040
GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
LWA_ALPHA = 0x00000002
MOD_ALT = 0x0001
VK_Z = 0x5A
HOTKEY_ID = 1
DWM_TNP_RECTDESTINATION = 0x00000001
DWM_TNP_RECTSOURCE = 0x00000002
DWM_TNP_OPACITY = 0x00000004
DWM_TNP_VISIBLE = 0x00000008
DWM_TNP_SOURCECLIENTAREAONLY = 0x00000010

# PiP fallback frame (bottom-right corner of the primary screen).
PIP_FALLBACK_WIDTH = 480
PIP_FALLBACK_HEIGHT = 270
PIP_FALLBACK_MARGIN = 16

DEMO_WINDOWS = [
    {"hwnd": 0x1001, "title": "notes.txt - Notepad", "process": "notepad.exe"},
    {"hwnd": 0x1002, "title": "YouTube (lofi hip hop radio) - Google Chrome",
     "process": "chrome.exe"},
    {"hwnd": 0x1003, "title": "VLC media player", "process": "vlc.exe"},
    {"hwnd": 0x1004, "title": "Document1.docx - Word",
     "process": "WINWORD.EXE"},
    {"hwnd": 0x1005, "title": "File Explorer", "process": "explorer.exe"},
]


class Win32UnavailableError(RuntimeError):
    """Raised when a Win32 operation is attempted off Windows."""


class PipError(RuntimeError):
    """Raised when PiP cannot be started even via the fallback."""


class PipHandle:
    """An active PiP session.

    `mode` is "dwm" (live DWM thumbnail) or "fallback" (source window
    resized + pinned in the screen corner). `handle` is the DWM
    thumbnail id in "dwm" mode, or the source hwnd in "fallback" mode.
    """

    def __init__(self, handle, src_hwnd, mode, dest_hwnd=None):
        self.handle = handle
        self.src_hwnd = src_hwnd
        self.mode = mode
        self.dest_hwnd = dest_hwnd

    def __repr__(self):
        return (f"PipHandle(handle={self.handle!r}, "
                f"src_hwnd={self.src_hwnd!r}, mode={self.mode!r})")


class Win32Backend:
    """Interface every backend implements.

    `available` is True only on real Windows. All methods raise
    `Win32UnavailableError` on non-Windows backends unless the
    implementation says otherwise (the fake backend is available
    in the sense that it simulates the calls).
    """

    available = False

    def list_windows(self):
        raise NotImplementedError

    def get_active_window(self):
        raise NotImplementedError

    def pin_window(self, hwnd, on):
        raise NotImplementedError

    def set_opacity(self, hwnd, pct):
        raise NotImplementedError

    def set_click_through(self, hwnd, on):
        raise NotImplementedError

    def start_pip(self, src_hwnd, dest_hwnd=None):
        raise NotImplementedError

    def stop_pip(self, pip_handle):
        raise NotImplementedError

    def register_hotkey(self, modifiers=MOD_ALT, vk=VK_Z,
                        hotkey_id=HOTKEY_ID):
        raise NotImplementedError

    def unregister_hotkey(self, hotkey_id=HOTKEY_ID):
        raise NotImplementedError


# ------------------------------------------------------------------ real
class RealWin32Backend(Win32Backend):
    """ctypes backend. `user32` / `dwmapi` may be injected (tests).

    On non-Windows `available` is False and every method raises
    `Win32UnavailableError` — the app never crashes, it falls back
    to the fake backend in demo mode.
    """

    def __init__(self, user32=None, dwmapi=None):
        self._is_windows = platform.system() == "Windows"
        self.available = self._is_windows
        self.log = []
        self._user32 = user32
        self._dwmapi = dwmapi
        if self._is_windows:
            if self._user32 is None:
                self._user32 = ctypes.windll.user32
            if self._dwmapi is None:
                self._dwmapi = ctypes.windll.dwmapi
            self._setup_prototypes()

    # -- prototypes (Windows only) -------------------------------------
    def _setup_prototypes(self):
        u = self._user32
        u.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                   ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int,
                                   ctypes.c_uint]
        u.SetWindowPos.restype = ctypes.c_bool
        u.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
        u.GetWindowLongW.restype = ctypes.c_long
        u.SetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int,
                                     ctypes.c_long]
        u.SetWindowLongW.restype = ctypes.c_long
        u.SetLayeredWindowAttributes.argtypes = [
            ctypes.c_void_p, ctypes.c_uint, ctypes.c_ubyte,
            ctypes.c_uint]
        u.SetLayeredWindowAttributes.restype = ctypes.c_bool
        u.RegisterHotKey.argtypes = [ctypes.c_void_p, ctypes.c_int,
                                     ctypes.c_uint, ctypes.c_uint]
        u.RegisterHotKey.restype = ctypes.c_bool
        u.UnregisterHotKey.argtypes = [ctypes.c_void_p, ctypes.c_int]
        u.UnregisterHotKey.restype = ctypes.c_bool
        u.GetForegroundWindow.restype = ctypes.c_void_p
        u.GetSystemMetrics.argtypes = [ctypes.c_int]
        u.GetSystemMetrics.restype = ctypes.c_int

    def _require_windows(self):
        if not self._is_windows:
            raise Win32UnavailableError(
                "Win32 is only available on real Windows; this "
                "machine is %s." % platform.system())

    # -- window enumeration --------------------------------------------
    def list_windows(self):
        self._require_windows()
        windows = []
        user32 = self._user32

        def _enum_cb(hwnd, _lparam):
            if not user32.IsWindowVisible(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length == 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value
            if not title:
                return True
            pid = ctypes.c_ulong(0)
            user32.GetWindowThreadProcessId(
                hwnd, ctypes.byref(pid))
            windows.append({"hwnd": hwnd, "title": title,
                            "process": "pid:%d" % pid.value})
            return True

        cb_type = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p,
                                     ctypes.c_long)
        user32.EnumWindows(cb_type(_enum_cb), 0)
        return windows

    def get_active_window(self):
        self._require_windows()
        return self._user32.GetForegroundWindow()

    # -- pin ------------------------------------------------------------
    def pin_window(self, hwnd, on):
        """SetWindowPos HWND_TOPMOST (-1) / HWND_NOTOPMOST (-2)."""
        self._require_windows()
        target = HWND_TOPMOST if on else HWND_NOTOPMOST
        ok = self._user32.SetWindowPos(
            hwnd, target, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE)
        self.log.append(("SetWindowPos", hwnd, target,
                         SWP_NOMOVE | SWP_NOSIZE, bool(ok)))
        return bool(ok)

    # -- opacity ----------------------------------------------------------
    def set_opacity(self, hwnd, pct):
        """WS_EX_LAYERED + SetLayeredWindowAttributes(alpha)."""
        self._require_windows()
        if not 5 <= pct <= 100:
            raise ValueError("opacity pct must be 5..100, got %r" % pct)
        user32 = self._user32
        ex = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        if not (ex & WS_EX_LAYERED):
            user32.SetWindowLongW(hwnd, GWL_EXSTYLE,
                                  ex | WS_EX_LAYERED)
        alpha = pct * 255 // 100
        ok = user32.SetLayeredWindowAttributes(hwnd, 0, alpha,
                                               LWA_ALPHA)
        self.log.append(("SetLayeredWindowAttributes", hwnd, alpha,
                         LWA_ALPHA, bool(ok)))
        return bool(ok)

    # -- click-through ----------------------------------------------------
    def set_click_through(self, hwnd, on):
        """Add / remove WS_EX_TRANSPARENT via SetWindowLong."""
        self._require_windows()
        user32 = self._user32
        ex = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        if on:
            new_ex = ex | WS_EX_TRANSPARENT | WS_EX_LAYERED
        else:
            new_ex = ex & ~WS_EX_TRANSPARENT
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, new_ex)
        self.log.append(("SetWindowLongW", hwnd, GWL_EXSTYLE, new_ex))
        return True

    # -- PiP --------------------------------------------------------------
    def start_pip(self, src_hwnd, dest_hwnd=None):
        """DWM thumbnail first; resize+pin fallback on DWM error."""
        self._require_windows()
        if dest_hwnd is None:
            raise ValueError(
                "PiP needs a host window handle (dest_hwnd) for the "
                "DWM thumbnail; pass the borderless PiP window hwnd.")
        dwmapi = self._dwmapi
        thumb = ctypes.c_void_p(0)
        hr = dwmapi.DwmRegisterThumbnail(
            dest_hwnd, src_hwnd, ctypes.byref(thumb))
        self.log.append(("DwmRegisterThumbnail", dest_hwnd, src_hwnd,
                         int(hr)))
        if int(hr) == 0 and thumb.value:
            props = _DwmThumbnailProperties()
            props.dwFlags = (DWM_TNP_RECTDESTINATION
                             | DWM_TNP_RECTSOURCE | DWM_TNP_OPACITY
                             | DWM_TNP_VISIBLE
                             | DWM_TNP_SOURCECLIENTAREAONLY)
            props.rcDestination = _Rect(0, 0, PIP_FALLBACK_WIDTH,
                                        PIP_FALLBACK_HEIGHT)
            props.rcSource = _Rect(0, 0, 0, 0)
            props.opacity = 255
            props.fVisible = True
            props.fSourceClientAreaOnly = True
            dwmapi.DwmUpdateThumbnailProperties(thumb, ctypes.byref(props))
            self.log.append(("DwmUpdateThumbnailProperties",
                             thumb.value, "visible"))
            return PipHandle(thumb.value, src_hwnd, "dwm",
                             dest_hwnd=dest_hwnd)
        # Fallback: resize + pin the source window in the corner.
        return self._pip_fallback(src_hwnd, reason="DwmRegisterThumbnail "
                                 "returned HRESULT %d" % int(hr))

    def _pip_fallback(self, src_hwnd, reason):
        user32 = self._user32
        sw = user32.GetSystemMetrics(0)
        sh = user32.GetSystemMetrics(1)
        x = max(0, sw - PIP_FALLBACK_WIDTH - PIP_FALLBACK_MARGIN)
        y = max(0, sh - PIP_FALLBACK_HEIGHT - PIP_FALLBACK_MARGIN)
        ok = user32.SetWindowPos(
            src_hwnd, HWND_TOPMOST, x, y,
            PIP_FALLBACK_WIDTH, PIP_FALLBACK_HEIGHT,
            SWP_SHOWWINDOW)
        self.log.append(("PIP_FALLBACK", src_hwnd, x, y,
                         PIP_FALLBACK_WIDTH, PIP_FALLBACK_HEIGHT,
                         reason, bool(ok)))
        if not ok:
            raise PipError("PiP fallback failed: SetWindowPos "
                           "returned FALSE (%s)" % reason)
        return PipHandle(src_hwnd, src_hwnd, "fallback")

    def stop_pip(self, pip_handle):
        self._require_windows()
        if pip_handle.mode == "dwm":
            hr = self._dwmapi.DwmUnregisterThumbnail(pip_handle.handle)
            self.log.append(("DwmUnregisterThumbnail",
                             pip_handle.handle, int(hr)))
            return int(hr) == 0
        # Fallback mode: unpin the source window; size is left alone.
        return self.pin_window(pip_handle.src_hwnd, False)

    # -- hotkey -----------------------------------------------------------
    def register_hotkey(self, modifiers=MOD_ALT, vk=VK_Z,
                        hotkey_id=HOTKEY_ID):
        self._require_windows()
        ok = self._user32.RegisterHotKey(None, hotkey_id,
                                         modifiers, vk)
        self.log.append(("RegisterHotKey", hotkey_id, modifiers, vk,
                         bool(ok)))
        return bool(ok)

    def unregister_hotkey(self, hotkey_id=HOTKEY_ID):
        self._require_windows()
        ok = self._user32.UnregisterHotKey(None, hotkey_id)
        self.log.append(("UnregisterHotKey", hotkey_id, bool(ok)))
        return bool(ok)


class _Rect(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

    def __init__(self, left=0, top=0, right=0, bottom=0):
        super().__init__(left, top, right, bottom)


class _DwmThumbnailProperties(ctypes.Structure):
    _fields_ = [("dwFlags", ctypes.c_uint),
                ("rcDestination", _Rect),
                ("rcSource", _Rect),
                ("opacity", ctypes.c_ubyte),
                ("fVisible", ctypes.c_bool),
                ("fSourceClientAreaOnly", ctypes.c_bool)]


# ------------------------------------------------------------------ fake
class FakeWin32Backend(Win32Backend):
    """In-memory stand-in for Linux / demo mode.

    `available` is True here in the sense that the simulation works;
    `is_simulation` marks it as fake so the GUI can show the DEMO
    banner. Every call is appended to `calls` as a tuple whose first
    item is the Win32 function name, so tests can assert the exact
    call sequence.
    """

    available = True
    is_simulation = True

    def __init__(self, windows=None, dwm_fail=False):
        self.windows = [dict(w) for w in (windows or DEMO_WINDOWS)]
        self.dwm_fail = dwm_fail
        self.calls = []
        self.log = self.calls
        self.state = {w["hwnd"]: {"pinned": False, "opacity": 100,
                                  "click_through": False}
                      for w in self.windows}
        self._next_thumb = 0x5001
        self._active_hwnd = self.windows[1]["hwnd"] if self.windows else None
        self.hotkey_registered = False

    def list_windows(self):
        self.calls.append(("EnumWindows", len(self.windows)))
        return [dict(w) for w in self.windows]

    def get_active_window(self):
        self.calls.append(("GetForegroundWindow", self._active_hwnd))
        return self._active_hwnd

    def set_active_window(self, hwnd):
        """Test/demo helper: choose which window is 'active'."""
        self._active_hwnd = hwnd

    def pin_window(self, hwnd, on):
        target = HWND_TOPMOST if on else HWND_NOTOPMOST
        self.calls.append(("SetWindowPos", hwnd, target,
                           SWP_NOMOVE | SWP_NOSIZE))
        if hwnd in self.state:
            self.state[hwnd]["pinned"] = bool(on)
        return True

    def set_opacity(self, hwnd, pct):
        if not 5 <= pct <= 100:
            raise ValueError("opacity pct must be 5..100, got %r" % pct)
        ex = WS_EX_LAYERED if self.state.get(hwnd, {}).get(
            "opacity", 100) != 100 else 0
        self.calls.append(("GetWindowLongW", hwnd, GWL_EXSTYLE))
        self.calls.append(("SetWindowLongW", hwnd, GWL_EXSTYLE,
                           ex | WS_EX_LAYERED))
        alpha = pct * 255 // 100
        self.calls.append(("SetLayeredWindowAttributes", hwnd, alpha,
                           LWA_ALPHA))
        if hwnd in self.state:
            self.state[hwnd]["opacity"] = pct
        return True

    def set_click_through(self, hwnd, on):
        ex = WS_EX_LAYERED
        new_ex = (ex | WS_EX_TRANSPARENT | WS_EX_LAYERED) if on \
            else (ex & ~WS_EX_TRANSPARENT)
        self.calls.append(("GetWindowLongW", hwnd, GWL_EXSTYLE))
        self.calls.append(("SetWindowLongW", hwnd, GWL_EXSTYLE, new_ex))
        if hwnd in self.state:
            self.state[hwnd]["click_through"] = bool(on)
        return True

    def start_pip(self, src_hwnd, dest_hwnd=None):
        if dest_hwnd is None:
            # Fake host window handle for the simulation.
            dest_hwnd = 0x9001
        if self.dwm_fail:
            self.calls.append(("DwmRegisterThumbnail", dest_hwnd,
                               src_hwnd, -2147024891))
            x, y = 1440 - PIP_FALLBACK_WIDTH - PIP_FALLBACK_MARGIN, \
                900 - PIP_FALLBACK_HEIGHT - PIP_FALLBACK_MARGIN
            self.calls.append(("SetWindowPos", src_hwnd, HWND_TOPMOST,
                               x, y, PIP_FALLBACK_WIDTH,
                               PIP_FALLBACK_HEIGHT, SWP_SHOWWINDOW))
            self.calls.append(("PIP_FALLBACK", src_hwnd,
                               "DwmRegisterThumbnail failed (simulated)"))
            return PipHandle(src_hwnd, src_hwnd, "fallback",
                             dest_hwnd=dest_hwnd)
        thumb = self._next_thumb
        self._next_thumb += 1
        self.calls.append(("DwmRegisterThumbnail", dest_hwnd, src_hwnd, 0))
        self.calls.append(("DwmUpdateThumbnailProperties", thumb,
                           "visible"))
        return PipHandle(thumb, src_hwnd, "dwm", dest_hwnd=dest_hwnd)

    def stop_pip(self, pip_handle):
        if pip_handle.mode == "dwm":
            self.calls.append(("DwmUnregisterThumbnail",
                               pip_handle.handle, 0))
            return True
        self.calls.append(("PIP_FALLBACK_STOP", pip_handle.src_hwnd))
        return self.pin_window(pip_handle.src_hwnd, False)

    def register_hotkey(self, modifiers=MOD_ALT, vk=VK_Z,
                        hotkey_id=HOTKEY_ID):
        self.calls.append(("RegisterHotKey", hotkey_id, modifiers, vk))
        self.hotkey_registered = True
        return True

    def unregister_hotkey(self, hotkey_id=HOTKEY_ID):
        self.calls.append(("UnregisterHotKey", hotkey_id))
        self.hotkey_registered = False
        return True


def make_backend():
    """Real backend on Windows, fake backend everywhere else."""
    if platform.system() == "Windows":
        return RealWin32Backend()
    return FakeWin32Backend()
