# Window Pin + PiP — Microsoft Store listing

## App name
**Window Pin + PiP**

## Short description (Store, 1 line)
Pin any window always on top, float a video in picture-in-picture, or make a window see-through and click-through.

## Description
Working with two windows at once on one screen means constant
Alt-Tabbing: the tutorial disappears behind your editor, the video
call hides your notes. Windows has no built-in way to keep a
window floating — except PowerToys' Always on Top, which pins but
never shrinks.

Window Pin + PiP does three small jobs, and only those three:

- **Pin any window always on top** — one click, or Alt+Z to
  pin/unpin whatever window is active right now.
- **Picture-in-Picture** — shrink a video, tutorial or call into
  a small floating frame (480×270) that stays visible while you
  work elsewhere. It uses a live DWM thumbnail, so the source
  window is untouched; if DWM is unavailable the app falls back
  to resizing and pinning the source window in the screen corner
  and tells you which mode is active.
- **Opacity and click-through** — make a window 5–100% opaque so
  you can see through it, or click straight through it to the
  window behind.

The free version pins one window at a time. Pro ($9.99 one-time)
unlocks PiP, opacity, click-through, and remembering your
settings per app — open VLC again tomorrow and your opacity and
PiP choice are already there.

The app runs fully offline. It reads the list of open windows
and changes only the windows you choose. No account, no
subscription.

**Please note:** PiP mirrors the source window live; it does not
record video, and a minimised or closed source window leaves the
frame blank. Some windows (notably UWP and elevated-admin
windows) may refuse opacity or click-through changes.

## Keywords (7)
always on top, picture in picture, pin window, window on top,
floating video, opacity, click through

## Category
Productivity + Utilities & tools

## Age rating
Everyone / 3+

## Pricing
Free (Store) — Pro $9.99 one-time, unlocked in-app with an offline
licence key.

## Screenshots (1280x800, in order)
1. `winpin_free_good.png` — Free version, Chrome/YouTube pinned
   always on top.
2. `winpin_free_bad.png` — Free version, PiP blocked with a clear
   "Pro feature" notice; Pro controls greyed out.
3. `winpin_pro_good.png` — Pro version: PiP active on VLC media
   player (DWM thumbnail), opacity 80%, click-through on,
   settings remembered for vlc.exe.

## Privacy
The app collects no personal information and runs locally. It
lists open windows, changes only the windows you choose, and
stores per-app settings in a local JSON file on your computer.
It makes no network requests.

## Notes for submission (internal — NOT part of the Store description)
- **Win32 behaviour has NOT been verified on a real Windows
  machine.** Built and tested on Linux; Win32 calls are written
  against the documented API and verified only via injected
  recording fakes. Pin / PiP / DWM thumbnails / opacity /
  click-through need a real Windows machine to confirm before
  this app is submitted. Do not claim a Windows test happened.
- Name "Window Pin + PiP" has NOT been availability-checked on
  Partner Center — check it when creating the draft.
- Test key `WINPIN-00000000` is for screenshots only, never ship.
