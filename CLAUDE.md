# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
python main.py          # Launch the Pomodoro Timer GUI
```

Pure Python standard library — no dependencies to install.

## Architecture

### Module layout

| File | Role |
|---|---|
| `main.py` | Entry point — creates `PomodoroUI`, centers window, calls `mainloop()` |
| `ui.py` | tkinter UI — `PomodoroUI` (main window), `CircularProgressBar` (Canvas ring), `SettingsDialog`, `ModeButton` |
| `timer_engine.py` | State machine + drift-free timekeeping + settings persistence |
| `notification.py` | Cross-platform sound (`play_sound`) and desktop toast (`send_notification`) |

### TimerEngine state machine

```
IDLE ──start()/start_mode()──> WORKING
                                 │
                  ┌──────────────┴──────────────┐
                  │ complete / skip              │ complete / skip
                  ▼                              ▼
          SHORT_BREAK ──> IDLE          LONG_BREAK ──> IDLE
               (not last in interval)        (every Nth work session)
```

- **Drift-free**: all countdown math derives from `time.time()` wall-clock timestamps, never accumulated tick counts. The 100ms `tick()` loop only reads; accuracy lives in the timestamps.
- **Callbacks**: `register_callback("state_change"|"complete", fn)` — the UI subscribes to these to react without polling.
- **Settings** persist to `~/.pomodoro_settings.json` (JSON, best-effort save).

### UI layer

- `PomodoroUI(tk.Tk)` — single-window, no menu bar. Contains: mode indicator, always-on-top toggle, settings gear, `CircularProgressBar`, session counter, mode selector buttons, main/reset/skip buttons, status bar.
- `CircularProgressBar(tk.Canvas)` — custom-drawn ring arc with center timer text and mode label. Progress arc uses `create_arc()` with `extent` in degrees; track uses two 180° half-arcs to avoid the near-360° rendering glitch on Windows.
- `ModeButton(tk.Label)` — clickable mode tab with hover/active states. Active buttons get colored background matching the mode.

### Notification layer

- Sound on daemon thread (non-blocking). Windows: `winsound.PlaySound`; macOS: `afplay`; Linux: `paplay` → `aplay` fallback.
- Desktop toast (best-effort). Windows: PowerShell Windows Runtime toast; macOS: `osascript`; Linux: `notify-send`.
- All failures silently caught — notifications are non-critical.

## Key design decisions

- **Zero external dependencies** — pure stdlib, portable across Windows/macOS/Linux.
- **Settings are mutable instance attributes** (`work_duration`, `short_break_duration`, etc.) — the engine exposes them directly; UI reads/writes them freely.
- **No test framework** — manually tested. The engine is stateless enough to unit-test in isolation if needed.
