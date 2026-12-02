#!/usr/bin/env python3
"""Test suite for Window Pin + PiP (v1.0) — run from 16_WindowPin/:
    python3 tests/test_desktop.py
Exit 0 = all pass. No network, no GUI, no real Windows needed:
the real backend is exercised with injected recording fakes for
user32 / dwmapi, and the fake backend drives the controller tests.
Regenerates samples first.
"""

import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import window_pin  # noqa: E402
import win32_ops  # noqa: E402
from win32_ops import FakeWin32Backend, RealWin32Backend  # noqa: E402
from window_pin import Controller, ProRequiredError, validate_key  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "samples")

PASSED = 0
FAILED = 0


def check(name, condition, detail=""):
    global PASSED, FAILED
    if condition:
        PASSED += 1
        print(f"  PASS {name}")
    else:
        FAILED += 1
        print(f"  FAIL {name} {detail}")


def fresh_controller(pro=False, dwm_fail=False):
    backend = FakeWin32Backend(dwm_fail=dwm_fail)
    tmp = tempfile.mkdtemp(prefix="winpin-test-")
    ctl = Controller(backend,
                     settings_path=os.path.join(tmp, "settings.json"),
                     pro=pro)
    return ctl, backend


def window(ctl, hwnd=0x1002):
    for w in ctl.list_windows():
        if w["hwnd"] == hwnd:
            return w
    raise AssertionError("hwnd %#x not listed" % hwnd)


# --------------------------------------------------------------------------
# Recording fakes for the REAL backend (injected user32 / dwmapi).
# --------------------------------------------------------------------------
class FakeUser32:
    """Records Win32 calls; mimics Get/SetWindowLong ex-style bits."""

    def __init__(self):
        self.calls = []
        self.exstyle = {}

    def SetWindowPos(self, hwnd, target, x, y, w, h, flags):
        self.calls.append(("SetWindowPos", hwnd, target, x, y, w, h,
                           flags))
        return True

    def GetWindowLongW(self, hwnd, index):
        self.calls.append(("GetWindowLongW", hwnd, index))
        return self.exstyle.get(hwnd, 0)

    def SetWindowLongW(self, hwnd, index, value):
        self.calls.append(("SetWindowLongW", hwnd, index, value))
        self.exstyle[hwnd] = value
        return value

    def SetLayeredWindowAttributes(self, hwnd, key, alpha, flags):
        self.calls.append(("SetLayeredWindowAttributes", hwnd, key,
                           alpha, flags))
        return True

    def RegisterHotKey(self, hwnd, hid, modifiers, vk):
        self.calls.append(("RegisterHotKey", hwnd, hid, modifiers, vk))
        return True

    def UnregisterHotKey(self, hwnd, hid):
        self.calls.append(("UnregisterHotKey", hwnd, hid))
        return True

    def GetForegroundWindow(self):
        self.calls.append(("GetForegroundWindow",))
        return 0x1002

    def GetSystemMetrics(self, index):
        self.calls.append(("GetSystemMetrics", index))
        return 1920 if index == 0 else 1080


class FakeDwmapi:
    def __init__(self, register_hr=0):
        self.calls = []
        self.register_hr = register_hr

    def DwmRegisterThumbnail(self, dest, src, thumb_ptr):
        self.calls.append(("DwmRegisterThumbnail", dest, src))
        # Fill the byref(c_void_p) the real backend passed, so the
        # DWM-success path can be tested without Windows.
        try:
            thumb_ptr._obj.value = 0x5001
        except Exception:
            pass
        return self.register_hr

    def DwmUpdateThumbnailProperties(self, thumb, props):
        self.calls.append(("DwmUpdateThumbnailProperties", thumb))
        return 0

    def DwmUnregisterThumbnail(self, thumb):
        self.calls.append(("DwmUnregisterThumbnail", thumb))
        return 0


def real_backend(user32=None, dwmapi=None):
    """RealWin32Backend forced onto the Windows path (tests only)."""
    backend = RealWin32Backend.__new__(RealWin32Backend)
    backend._is_windows = True
    backend.available = True
    backend.log = []
    backend._user32 = user32 or FakeUser32()
    backend._dwmapi = dwmapi or FakeDwmapi()
    return backend


def main():
    subprocess.run([sys.executable, "tests/make_samples.py"],
                   cwd=ROOT, check=True)

    print("== licence key format ==")
    check("test key WINPIN-00000000 valid",
          validate_key("WINPIN-00000000"))
    check("lowercase key accepted",
          validate_key("winpin-00000000"))
    check("key with surrounding spaces accepted",
          validate_key("  WINPIN-00000000  "))
    check("bad checksum rejected", not validate_key("WINPIN-00000001"))
    check("wrong prefix rejected", not validate_key("AMAZONQA-00000000"))
    check("short key rejected", not validate_key("WINPIN-0000000"))
    check("non-hex rejected", not validate_key("WINPIN-0000000G"))
    check("non-string rejected", not validate_key(None))
    # digit-sum check: 0xF + 0x1 = 16 -> mod 16 == 0, so F1000000 valid.
    check("checksum math: F1000000 valid",
          validate_key("WINPIN-F1000000"))
    check("checksum math: F2000000 invalid",
          not validate_key("WINPIN-F2000000"))

    print("== samples ==")
    with open(os.path.join(SAMPLES, "windows.json"),
              encoding="utf-8") as fh:
        sample_windows = json.load(fh)
    check("samples: 5 demo windows", len(sample_windows) == 5,
          f"got {len(sample_windows)}")
    check("samples match DEMO_WINDOWS",
          sample_windows == win32_ops.DEMO_WINDOWS)

    print("== real backend unavailable off Windows ==")
    plain = RealWin32Backend()
    check("real backend not available on Linux",
          plain.available is False)
    for name, fn in (("list_windows", lambda: plain.list_windows()),
                     ("pin", lambda: plain.pin_window(0x1001, True)),
                     ("opacity", lambda: plain.set_opacity(0x1001, 80)),
                     ("click-through",
                      lambda: plain.set_click_through(0x1001, True)),
                     ("pip", lambda: plain.start_pip(0x1001, 0x9001)),
                     ("hotkey", lambda: plain.register_hotkey())):
        try:
            fn()
            check(f"real backend off Windows: {name} raises", False)
        except win32_ops.Win32UnavailableError:
            check(f"real backend off Windows: {name} raises", True)
        except Exception as exc:  # noqa: BLE001
            check(f"real backend off Windows: {name} raises", False,
                  f"wrong exception {type(exc).__name__}: {exc}")

    print("== real backend: pin calls SetWindowPos ==")
    u32 = FakeUser32()
    rb = real_backend(user32=u32)
    check("real pin returns True", rb.pin_window(0x1001, True) is True)
    check("pin calls SetWindowPos HWND_TOPMOST=-1",
          ("SetWindowPos", 0x1001, -1, 0, 0, 0, 0, 0x0003)
          in u32.calls, str(u32.calls))
    check("unpin calls SetWindowPos HWND_NOTOPMOST=-2",
          rb.pin_window(0x1001, False) is True
          and ("SetWindowPos", 0x1001, -2, 0, 0, 0, 0, 0x0003)
          in u32.calls, str(u32.calls))

    print("== real backend: opacity ==")
    u32 = FakeUser32()
    rb = real_backend(user32=u32)
    check("real opacity returns True",
          rb.set_opacity(0x1001, 80) is True)
    check("opacity adds WS_EX_LAYERED via SetWindowLongW",
          ("SetWindowLongW", 0x1001, -20, 0x00080000) in u32.calls,
          str(u32.calls))
    check("opacity 80% -> alpha 204",
          ("SetLayeredWindowAttributes", 0x1001, 0, 204, 0x00000002)
          in u32.calls, str(u32.calls))
    u32.calls.clear()
    rb.set_opacity(0x1001, 50)
    check("opacity 50% -> alpha 127",
          ("SetLayeredWindowAttributes", 0x1001, 0, 127, 0x00000002)
          in u32.calls, str(u32.calls))
    try:
        rb.set_opacity(0x1001, 0)
        check("opacity 0 rejected", False)
    except ValueError:
        check("opacity 0 rejected", True)
    try:
        rb.set_opacity(0x1001, 101)
        check("opacity 101 rejected", False)
    except ValueError:
        check("opacity 101 rejected", True)

    print("== real backend: click-through ==")
    u32 = FakeUser32()
    rb = real_backend(user32=u32)
    rb.set_click_through(0x1001, True)
    check("click-through adds WS_EX_TRANSPARENT",
          ("SetWindowLongW", 0x1001, -20,
           0x00080000 | 0x00000020) in u32.calls, str(u32.calls))
    rb.set_click_through(0x1001, False)
    check("click-through off clears WS_EX_TRANSPARENT",
          ("SetWindowLongW", 0x1001, -20, 0x00080000) in u32.calls,
          str(u32.calls))

    print("== real backend: hotkey ==")
    u32 = FakeUser32()
    rb = real_backend(user32=u32)
    check("register Alt+Z returns True",
          rb.register_hotkey() is True)
    check("RegisterHotKey called with MOD_ALT=1, VK_Z=0x5A",
          ("RegisterHotKey", None, 1, 0x0001, 0x5A) in u32.calls,
          str(u32.calls))
    check("unregister hotkey returns True",
          rb.unregister_hotkey() is True)

    print("== real backend: PiP DWM path + fallback ==")
    dwm = FakeDwmapi(register_hr=0)
    rb = real_backend(dwmapi=dwm)
    handle = rb.start_pip(0x1002, dest_hwnd=0x9001)
    check("DWM success -> dwm handle",
          handle is not None and handle.mode == "dwm", repr(handle))
    check("DWM success: DwmRegisterThumbnail called with dest+src",
          ("DwmRegisterThumbnail", 0x9001, 0x1002) in dwm.calls,
          str(dwm.calls))
    check("DWM success: DwmUpdateThumbnailProperties called",
          any(c[0] == "DwmUpdateThumbnailProperties"
              for c in dwm.calls), str(dwm.calls))
    check("DWM success: stop unregisters thumbnail",
          rb.stop_pip(handle) is True
          and ("DwmUnregisterThumbnail", 0x5001) in dwm.calls,
          str(dwm.calls))
    dwm_fail = FakeDwmapi(register_hr=-2147024891)
    u32f = FakeUser32()
    rb2 = real_backend(user32=u32f, dwmapi=dwm_fail)
    handle = rb2.start_pip(0x1002, dest_hwnd=0x9001)
    check("DWM failure -> fallback handle",
          handle is not None and handle.mode == "fallback",
          repr(handle))
    check("fallback resizes + pins source in corner",
          ("SetWindowPos", 0x1002, -1, 1920 - 480 - 16,
           1080 - 270 - 16, 480, 270, 0x0040) in u32f.calls,
          str(u32f.calls))
    check("fallback logged",
          any(c[0] == "PIP_FALLBACK" for c in rb2.log), str(rb2.log))
    check("stop_pip on fallback unpins source",
          rb2.stop_pip(handle) is True
          and ("SetWindowPos", 0x1002, -2, 0, 0, 0, 0, 0x0003)
          in u32f.calls, str(u32f.calls))

    print("== fake backend: list + state ==")
    ctl, backend = fresh_controller()
    wins = ctl.list_windows()
    check("fake lists 5 windows", len(wins) == 5, f"got {len(wins)}")
    check("fake lists Chrome/YouTube",
          any("YouTube" in w["title"] for w in wins))
    check("fake EnumWindows recorded",
          backend.calls[0][0] == "EnumWindows")
    check("active window is Chrome (0x1002)",
          backend.get_active_window() == 0x1002)

    print("== Free gating: pin limit ==")
    ctl, backend = fresh_controller(pro=False)
    w1, w2 = window(ctl, 0x1001), window(ctl, 0x1002)
    check("free: pin first window ok", ctl.pin(w1, on=True) is True)
    check("free: second pin refused", ctl.pin(w2, on=True) is False)
    check("free: refusal message mentions 1 window",
          "1 window" in ctl.last_error, ctl.last_error)
    check("free: only first window pinned",
          list(ctl.pinned) == [0x1001], str(list(ctl.pinned)))
    check("free: unpin then pin second ok",
          ctl.pin(w1, on=False) is True
          and ctl.pin(w2, on=True) is True)
    check("pin recorded SetWindowPos TOPMOST",
          ("SetWindowPos", 0x1002, -1, 0x0003) in backend.calls,
          str(backend.calls))

    print("== Free gating: Pro features blocked ==")
    ctl, _backend = fresh_controller(pro=False)
    w = window(ctl, 0x1003)
    for label, fn in (
            ("PiP", lambda: ctl.start_pip(w)),
            ("opacity", lambda: ctl.set_opacity(w, 80)),
            ("click-through", lambda: ctl.set_click_through(w, True)),
            ("remember", lambda: ctl.remember_app(w))):
        try:
            fn()
            check(f"free: {label} raises ProRequiredError", False)
        except ProRequiredError as exc:
            check(f"free: {label} raises ProRequiredError", True)
            check(f"free: {label} message mentions Pro",
                  "Pro" in str(exc), str(exc))

    print("== Pro: PiP via DWM ==")
    ctl, backend = fresh_controller(pro=True)
    w = window(ctl, 0x1003)
    handle = ctl.start_pip(w, dest_hwnd=0x9001)
    check("pro: PiP handle returned", handle is not None)
    check("pro: PiP mode is dwm",
          handle is not None and handle.mode == "dwm",
          repr(handle))
    check("pro: DwmRegisterThumbnail recorded",
          ("DwmRegisterThumbnail", 0x9001, 0x1003, 0) in backend.calls,
          str(backend.calls))
    check("pro: DwmUpdateThumbnailProperties recorded",
          any(c[0] == "DwmUpdateThumbnailProperties"
              for c in backend.calls), str(backend.calls))
    check("pro: starting second PiP stops first",
          ctl.start_pip(window(ctl, 0x1002)) is not None
          and any(c[0] == "DwmUnregisterThumbnail"
                  for c in backend.calls), str(backend.calls))
    check("pro: stop_pip unregisters thumbnail",
          ctl.stop_pip() is True
          and any(c[0] == "DwmUnregisterThumbnail"
                  for c in backend.calls), str(backend.calls))
    check("pro: stop_pip twice is harmless",
          ctl.stop_pip() is True)

    print("== Pro: PiP fallback when DWM fails ==")
    ctl, backend = fresh_controller(pro=True, dwm_fail=True)
    w = window(ctl, 0x1002)
    handle = ctl.start_pip(w)
    check("dwm fail: fallback handle",
          handle is not None and handle.mode == "fallback",
          repr(handle))
    check("dwm fail: PIP_FALLBACK recorded",
          any(c[0] == "PIP_FALLBACK" for c in backend.calls),
          str(backend.calls))
    check("dwm fail: stop unpins source",
          ctl.stop_pip() is True)

    print("== Pro: opacity + click-through ==")
    ctl, backend = fresh_controller(pro=True)
    w = window(ctl, 0x1003)
    check("pro: opacity 80 ok", ctl.set_opacity(w, 80) is True)
    check("opacity 80 -> alpha 204 recorded",
          ("SetLayeredWindowAttributes", 0x1003, 204, 0x00000002)
          in backend.calls, str(backend.calls))
    check("pro: opacity 100 -> alpha 255",
          ctl.set_opacity(w, 100) is True
          and ("SetLayeredWindowAttributes", 0x1003, 255, 0x00000002)
          in backend.calls)
    try:
        ctl.set_opacity(w, 4)
        check("pro: opacity 4 rejected", False)
    except ValueError:
        check("pro: opacity 4 rejected", True)
    check("pro: click-through on ok",
          ctl.set_click_through(w, True) is True)
    check("click-through adds WS_EX_TRANSPARENT",
          ("SetWindowLongW", 0x1003, -20,
           0x00080000 | 0x00000020) in backend.calls,
          str(backend.calls))
    check("pro: click-through off ok",
          ctl.set_click_through(w, False) is True)

    print("== per-app memory (JSON) ==")
    ctl, backend = fresh_controller(pro=True)
    w = window(ctl, 0x1003)  # vlc.exe
    ctl.set_opacity(w, 80)
    ctl.set_click_through(w, True)
    entry = ctl.remember_app(w, pip=True)
    check("remember stores opacity 80", entry["opacity"] == 80)
    check("remember stores click-through True",
          entry["click_through"] is True)
    check("remember stores pip True", entry["pip"] is True)
    check("settings file written",
          os.path.exists(ctl.settings_path))
    with open(ctl.settings_path, encoding="utf-8") as fh:
        saved = json.load(fh)
    check("settings JSON keyed by process",
          saved.get("vlc.exe", {}).get("opacity") == 80, str(saved))
    # Reload from disk and apply.
    ctl2 = Controller(backend, settings_path=ctl.settings_path, pro=True)
    check("reload: settings_for vlc.exe found",
          ctl2.settings_for("vlc.exe") is not None)
    applied = ctl2.apply_remembered(w)
    check("apply remembered returns entry", applied is not None)
    check("apply remembered sets opacity 80",
          ctl2.opacity.get(0x1003) == 80, str(ctl2.opacity))
    check("apply remembered sets click-through",
          ctl2.click_through.get(0x1003) is True)
    check("apply with no saved settings returns None",
          ctl2.apply_remembered(window(ctl2, 0x1001)) is None)
    ctl2.forget_app("vlc.exe")
    check("forget removes entry",
          ctl2.settings_for("vlc.exe") is None)
    ctl3 = Controller(backend, settings_path=ctl.settings_path, pro=True)
    check("forget persists to disk",
          ctl3.settings_for("vlc.exe") is None)

    print("== Alt+Z hotkey toggle ==")
    ctl, backend = fresh_controller(pro=False)
    check("register hotkey ok", ctl.register_hotkey() is True)
    check("RegisterHotKey recorded with MOD_ALT/VK_Z",
          ("RegisterHotKey", 1, 0x0001, 0x5A) in backend.calls,
          str(backend.calls))
    check("Alt+Z pins active window (Chrome)",
          ctl.toggle_active_pin() is True
          and 0x1002 in ctl.pinned, str(list(ctl.pinned)))
    check("Alt+Z again unpins it",
          ctl.toggle_active_pin() is True
          and 0x1002 not in ctl.pinned)
    # Free limit via hotkey: pin Notepad, then switch active to Chrome.
    ctl.pin(window(ctl, 0x1001), on=True)
    backend.set_active_window(0x1002)
    check("Alt+Z respects Free 1-pin limit",
          ctl.toggle_active_pin() is False
          and 0x1002 not in ctl.pinned)

    print("== unpin_all ==")
    ctl, _b = fresh_controller(pro=True)
    ctl.pin(window(ctl, 0x1001), on=True)
    ctl.pin(window(ctl, 0x1002), on=True)
    ctl.unpin_all()
    check("unpin_all clears pinned", ctl.pinned == {})

    print(f"\n{PASSED} passed, {FAILED} failed")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
