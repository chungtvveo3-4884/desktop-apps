# Window Pin + PiP — README

Keep any window always on top, shrink a video into a floating
picture-in-picture frame, make a window see-through, or click
through it — from one small tray-style window list. No account,
no subscription, fully offline.

## What it does

- **Pin (Free):** pick a window and pin it always on top
  (`SetWindowPos`, `HWND_TOPMOST`). Press **Alt+Z** to pin/unpin
  the active window without opening the app.
- **Picture-in-Picture (Pro):** shrink a window into a small
  floating frame (480×270) that stays on top while you work in
  another window. Primary method: a **live DWM thumbnail**
  (`DwmRegisterThumbnail` + `DwmUpdateThumbnailProperties`)
  hosted in a borderless window — the source window itself is
  untouched. If `DwmRegisterThumbnail` returns an error, the app
  **falls back** to resizing + pinning the source window itself
  in the bottom-right screen corner, and says so in the status
  line and the log.
- **Opacity (Pro):** 5–100% via `WS_EX_LAYERED` +
  `SetLayeredWindowAttributes` (alpha = pct × 255 // 100).
- **Click-through (Pro):** `WS_EX_TRANSPARENT` — mouse clicks
  pass through the window to whatever is behind it.
- **Remember per app (Pro):** opacity, click-through and PiP
  choice are saved per process name in a local JSON file
  (`%LOCALAPPDATA%\WindowPin\settings.json`) and re-applied
  when you select that app again.

## Free vs Pro

- **Free:** pin 1 window at a time (+ Alt+Z toggle).
- **Pro ($9.99 one-time):** PiP + opacity + click-through +
  remember settings per app.

Licence key format: `WINPIN-` + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): `WINPIN-00000000`.

## Run

```
python3 app.py                  # GUI (real Windows: live windows)
python3 app.py --screenshot good|bad|pro   # demo mode (Store screenshots)
python3 tests/test_desktop.py   # test suite (94 assertions, stdlib only)
```

## Honest limits — READ THIS BEFORE SUBMITTING

- **Win32 behaviour has NOT been verified on a real Windows
  machine.** This app was built and tested on Linux. The Win32
  calls are written against the documented API and are verified
  only through injected recording fakes (the test suite asserts
  the exact function + arguments: `SetWindowPos` with
  `HWND_TOPMOST=-1` / `HWND_NOTOPMOST=-2`, `SetLayeredWindowAttributes`
  alpha, `DwmRegisterThumbnail`, `RegisterHotKey` with
  `MOD_ALT`/`VK_Z`). Pin, PiP, DWM thumbnails, opacity and
  click-through need a real Windows machine to confirm — Chung
  has no Windows machine, so this is the one app in the queue
  that ships with an unverified core path. Do not claim otherwise
  in the Store listing.
- **PiP is a live mirror, not a video player.** The DWM thumbnail
  shows whatever the source window shows; it does not capture,
  record or re-encode video. If the source window is minimised
  or closed, the thumbnail goes blank. The fallback (resize +
  pin the source window) moves the real window — the user should
  know which mode is active; the app always reports it.
- **Opacity + click-through need `WS_EX_LAYERED`.** Some windows
  (notably some UWP / elevated-admin windows) may refuse the
  style change or ignore it; the app reports a failed call in
  the status line instead of pretending it worked.
- **Alt+Z is a global hotkey.** Another app may already own
  Alt+Z; registration failure is reported, not retried silently.
- **This app does not cut, trim or edit video.** (No keyframe
  cutting, no ffmpeg — that belongs to Video Trimmer.)
- **PowerToys (Microsoft, free) already offers Always on Top.**
  This app's edge is PiP + opacity + click-through in one
  $9.99 tool, at half the price of WindowTop Pro ($19).
- **Demo mode on Linux** lists five fake windows (Notepad,
  Chrome/YouTube, VLC, Word, File Explorer) and shows a red
  DEMO banner. The PiP preview in demo mode is drawn inside
  the main window because a separate borderless window is not
  captured by mss under this Xvfb (verified with a minimal
  tkinter test); on real Windows the PiP host is a separate
  borderless window.

## Sources (research round 3, 02/12/2026)

- `~/workspace/your_files/TrienKhai_Vong12/15_AppStore_TopDownloaded_2026-12-02.md`
  (candidate #3): WindowTop top paid repeatedly (Free + Pro $19
  one-time); Crosshair X #3 top paid $9.99 (overlay tools sell);
  Pin Windows $2.99; PowerToys free Always on Top (PiP is the
  differentiator).
- Win32 API surface (documented signatures, not a live test):
  `SetWindowPos`, `SetWindowLongW`, `SetLayeredWindowAttributes`,
  `DwmRegisterThumbnail` / `DwmUpdateThumbnailProperties` /
  `DwmUnregisterThumbnail`, `RegisterHotKey`.
