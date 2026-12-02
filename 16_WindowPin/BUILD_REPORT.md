# BUILD REPORT — Window Pin + PiP v1.0.0 (02/12/2026)

## Decision
Chung chose "làm hết tất cả" on 02/12/2026; this is batch 3,
candidate #3 from the round-3 research file (file 15):
WindowTop top paid repeatedly (Free + Pro $19 one-time);
Crosshair X #3 top paid $9.99 proves overlay tools sell; Pin
Windows $2.99. PowerToys (Microsoft, free) already has Always
on Top, so PiP is the differentiator; price $9.99, half of
WindowTop Pro.

## Design
Win32 access is isolated in one module so the logic is testable
without Windows:

- `win32_ops.py` — `Win32Backend` interface
  (`list_windows`, `pin_window`, `set_opacity`,
  `set_click_through`, `start_pip`, `stop_pip`,
  `register_hotkey`) + `RealWin32Backend` (ctypes, Windows
  only; `available=False` elsewhere, every op raises
  `Win32UnavailableError` instead of crashing) + `FakeWin32Backend`
  (5 demo windows, records every call, optional DWM failure).
  Real backend accepts injected `user32`/`dwmapi` so tests can
  assert exact calls.
- `window_pin.py` — `Controller`: Free/Pro gating, pin limit,
  Alt+Z toggle, per-app settings JSON. Key validation
  `WINPIN-` + 8 hex, digit-sum mod 16 == 0.
- `app.py` — tkinter GUI, Free/Pro gating, `--screenshot`
  demo mode, DEMO banner on Linux.

## PiP method (stated plainly)
- **Primary: DWM thumbnail.** `DwmRegisterThumbnail` +
  `DwmUpdateThumbnailProperties`, hosted in a borderless
  tkinter window (480×270, bottom-right). Source window untouched.
- **Fallback: resize + pin.** If `DwmRegisterThumbnail` returns
  a non-zero HRESULT, the source window itself is resized to
  480×270 and pinned topmost in the bottom-right corner
  (`SetWindowPos`, `SWP_SHOWWINDOW`); the fallback is logged
  (`PIP_FALLBACK`) and reported in the status line.
- The app does NOT cut/trim/edit video (no keyframe cutting,
  no ffmpeg — that is Video Trimmer's job).

## Files
`~/workspace/your_files/TrienKhai_Vong11/16_WindowPin/`
- `win32_ops.py` — Win32 backend (real + fake), constants.
- `window_pin.py` — engine/controller, key validation, settings.
- `app.py` — tkinter GUI, Free/Pro gating, `--screenshot` demo.
- `tests/test_desktop.py` — 94 assertions, stdlib only.
- `tests/make_samples.py` — generates `samples/windows.json`.
- `samples/windows.json` — 5 demo windows.
- `requirements.txt` — stdlib only (tkinter + ctypes).
- `STORE_LISTING.md`, `README.md`, this file.

## Verification (02/12/2026)
- `python3 tests/test_desktop.py` — **94/94 PASS**, exit 0,
  run twice (once after writing, once final before reporting).
  Covers: key format/checksum (incl. lowercase, bad checksum,
  F1000000 valid / F2000000 invalid); real backend unavailable
  off Windows (all 6 ops raise `Win32UnavailableError`); real
  backend with injected recording fakes — pin calls
  `SetWindowPos` with `HWND_TOPMOST=-1` / `HWND_NOTOPMOST=-2`
  and `SWP_NOMOVE|SWP_NOSIZE`; opacity adds `WS_EX_LAYERED`
  then `SetLayeredWindowAttributes` alpha 204 @ 80%, 127 @ 50%,
  rejects 0/101/4; click-through adds/clears
  `WS_EX_TRANSPARENT`; `RegisterHotKey` with `MOD_ALT=1`,
  `VK_Z=0x5A`; PiP DWM-success path (register + update +
  unregister) and DWM-failure fallback (resize+pin in corner,
  logged); fake backend list/state; Free 1-pin limit + refusal
  message; Free blocks PiP/opacity/click-through/remember with
  `ProRequiredError`; Pro PiP start/stop/second-PiP-stops-first;
  per-app JSON round-trip (save/reload/apply/forget, persists
  to disk); Alt+Z toggle pins/unpins active window and respects
  the Free limit; `unpin_all`.
- Screenshots (1280×800, **visually checked by reading the
  images**): `winpin_free_good.png` (Free, Chrome/YouTube
  pinned, status OK), `winpin_free_bad.png` (Free, PiP blocked —
  red Pro notice + Start PiP/opacity/click-through greyed),
  `winpin_pro_good.png` (Pro, PiP active on VLC, opacity 80%,
  click-through on, settings remembered for vlc.exe). Saved in
  `00_MSIX_Packaging/screenshots/`. Xvfb :90 (separate display;
  :99 was in use), venv with mss, venv deleted after capture.

## Bugs found during testing/screenshots and fixed
1. **First `good` screenshot was all black** (3 KB PNG). Cause:
   race — the capture ran before the window had mapped on the
   freshly started Xvfb. Fix: capture script waits 4 s and
   checks the app process is alive before shooting; re-shot
   clean.
2. **Details column text cut off at the right edge** in the Pro
   screenshot ("…click-through o"). Cause: the hidden `#0` tree
   column still takes ~200 px of width by default, pushing the
   visible columns past the window. Fix: `#0` forced to width 0
   + `stretch=False`, column widths reduced; long Details text
   is now truncated with "…" in the tree and shown in full in
   the Selected line below the tree.
3. **PiP preview window invisible in screenshots.** The
   borderless `Toplevel` host reported `mapped=1` but never
   appeared in mss captures. A minimal tkinter test proved it
   is an Xvfb/mss artifact: even a decorated Toplevel is not
   captured, while the main window is. Fix (demo only): on
   Linux the PiP preview is drawn as a panel placed inside the
   main window; on real Windows the separate borderless
   Toplevel host is still used. Documented in README + app.py.
4. **Test placeholder.** The first draft asserted the DWM
   success path with a trivially-true check because the fake
   could not fill the `byref` thumbnail. Fix: the fake fills
   `thumb_ptr._obj.value`, so the test now asserts the real
   DWM-success path (register → update → unregister).

## Pricing / licensing
Free (Store) — Pro $9.99 one-time, offline licence key.
Key: `WINPIN-` + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): `WINPIN-00000000`.

## Store status
- **Not yet submitted.** Name "Window Pin + PiP" has NOT been
  availability-checked on Partner Center — check it when
  creating the draft.
- **NOT pushed to GitHub, Partner Center untouched, workflow
  untouched** — build + local verification only, per the task.
  MSIX packaging / workflow entry belong to a later step.

## Honest limits
- **Win32 behaviour has NOT been verified on a real Windows
  machine.** This was built and tested on Linux; the Win32
  calls are written against the documented API and verified
  only via injected recording fakes. Pin / PiP / DWM
  thumbnails / opacity / click-through need a real Windows
  machine to confirm. Chung has no Windows machine — this is
  the one app in the queue carrying an unverified core path.
  Nothing in this report, the README or the listing claims a
  Windows test happened.
- PiP is a live mirror, not a video player: minimised/closed
  source → blank frame. Fallback mode moves the real window.
- UWP / elevated-admin windows may refuse `WS_EX_LAYERED` or
  click-through; failures are reported, not hidden.
- Alt+Z may already be owned by another app; registration
  failure is reported.
- PowerToys (free) already offers Always on Top — this app's
  edge is PiP + opacity + click-through at $9.99.
- This app does not cut video (no keyframe cutting).
