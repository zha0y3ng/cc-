"""
Pomodoro Timer Engine — core logic, state machine, and settings persistence.

Drift-free timekeeping: all countdown math uses wall-clock timestamps
(time.time()), never accumulated tick counts. The UI refresh loop only
updates the display; accuracy is guaranteed by the timestamps.
"""

import enum
import json
import os
import time


# ---------------------------------------------------------------------------
# Settings file path
# ---------------------------------------------------------------------------
SETTINGS_PATH = os.path.join(os.path.expanduser("~"), ".pomodoro_settings.json")


# ---------------------------------------------------------------------------
# Default durations (seconds)
# ---------------------------------------------------------------------------
DEFAULT_WORK = 25 * 60           # 25 minutes
DEFAULT_SHORT_BREAK = 5 * 60     # 5 minutes
DEFAULT_LONG_BREAK = 15 * 60     # 15 minutes
DEFAULT_LONG_BREAK_INTERVAL = 4  # every 4 work sessions


# ---------------------------------------------------------------------------
# State enum
# ---------------------------------------------------------------------------
class TimerState(enum.Enum):
    IDLE = "idle"
    WORKING = "working"
    SHORT_BREAK = "short_break"
    LONG_BREAK = "long_break"


# ---------------------------------------------------------------------------
# TimerEngine
# ---------------------------------------------------------------------------
class TimerEngine:
    """Drift-free Pomodoro timer engine.

    Public API
    ----------
    start()           – begin or resume the current segment
    pause()           – pause without resetting
    reset()           – return to IDLE (discard current segment)
    tick() -> float   – return remaining seconds (call at ~100 ms)
    skip()            – jump to end of current segment immediately

    Properties
    ----------
    state             – TimerState enum
    remaining_seconds – float
    total_seconds     – int (configured duration for current state)
    progress_ratio    – float (0.0 → 1.0, fraction *elapsed*)
    session_count     – int (completed work sessions)
    mode_label        – str ("Focus", "Short Break", "Long Break")
    is_running        – bool

    Callbacks
    ---------
    register_callback(event: str, fn)   – 'tick', 'state_change', 'complete'
    """

    def __init__(self):
        # --- mutable state ---
        self._state = TimerState.IDLE
        self._session_count = 0
        self._running = False
        self._start_time: float | None = None
        self._accumulated_seconds: float = 0.0

        # --- callbacks ---
        self._callbacks: dict[str, list] = {
            "tick": [],
            "state_change": [],
            "complete": [],
        }

        # --- settings (loaded from disk) ---
        self.work_duration = DEFAULT_WORK
        self.short_break_duration = DEFAULT_SHORT_BREAK
        self.long_break_duration = DEFAULT_LONG_BREAK
        self.long_break_interval = DEFAULT_LONG_BREAK_INTERVAL
        self.always_on_top = False
        self._load_settings()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Start or resume the timer (defaults to WORKING mode)."""
        if self._state == TimerState.IDLE:
            self._set_state(TimerState.WORKING)
            self._accumulated_seconds = 0.0

        if not self._running:
            self._start_time = time.time()
            self._running = True

    def start_mode(self, mode: TimerState) -> None:
        """Start the timer in a specific mode (WORKING, SHORT_BREAK, or LONG_BREAK).

        If already running, the current segment is discarded and replaced.
        """
        if mode == TimerState.IDLE:
            return
        self._running = False
        self._start_time = None
        self._accumulated_seconds = 0.0
        self._set_state(mode)
        self._start_time = time.time()
        self._running = True

    def pause(self) -> None:
        """Pause the timer, preserving elapsed time."""
        if not self._running:
            return
        self._accumulated_seconds += time.time() - self._start_time
        self._running = False
        self._start_time = None

    def reset(self) -> None:
        """Reset to IDLE state."""
        self._running = False
        self._start_time = None
        self._accumulated_seconds = 0.0
        self._set_state(TimerState.IDLE)

    def tick(self) -> float:
        """Return remaining seconds.  Call at display-refresh rate (~100 ms).

        When the timer reaches 0:00 this method automatically transitions
        to the next state and fires the 'complete' callback.
        """
        if self._state == TimerState.IDLE:
            return float(self.total_seconds)

        if not self._running:
            remaining = float(self.total_seconds) - self._accumulated_seconds
            return max(0.0, remaining)

        elapsed = time.time() - self._start_time
        remaining = float(self.total_seconds) - self._accumulated_seconds - elapsed

        if remaining <= 0:
            self._running = False
            self._accumulated_seconds = 0.0
            self._complete_session()
            remaining = 0.0

        return max(0.0, remaining)

    def skip(self) -> None:
        """Jump to the end of the current segment."""
        if self._state == TimerState.IDLE:
            return
        self._running = False
        self._accumulated_seconds = 0.0
        self._complete_session()

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def state(self) -> TimerState:
        return self._state

    @property
    def remaining_seconds(self) -> float:
        return self.tick()

    @property
    def total_seconds(self) -> int:
        """Configured duration for the current state (seconds)."""
        match self._state:
            case TimerState.WORKING:
                return self.work_duration
            case TimerState.SHORT_BREAK:
                return self.short_break_duration
            case TimerState.LONG_BREAK:
                return self.long_break_duration
            case _:
                return self.work_duration  # IDLE → show work duration

    @property
    def progress_ratio(self) -> float:
        """Fraction elapsed (0.0 → 1.0)."""
        if self.total_seconds == 0:
            return 0.0
        remain = self.remaining_seconds
        return 1.0 - (remain / self.total_seconds)

    @property
    def session_count(self) -> int:
        return self._session_count

    @property
    def mode_label(self) -> str:
        """Human-readable label for the current state."""
        match self._state:
            case TimerState.IDLE:
                return "就绪"
            case TimerState.WORKING:
                return "专注"
            case TimerState.SHORT_BREAK:
                return "短休息"
            case TimerState.LONG_BREAK:
                return "长休息"

    @property
    def is_running(self) -> bool:
        return self._running

    # ------------------------------------------------------------------
    # Callback registration
    # ------------------------------------------------------------------

    def register_callback(self, event: str, fn) -> None:
        """Register *fn* for *event* ('tick', 'state_change', 'complete')."""
        if event in self._callbacks:
            self._callbacks[event].append(fn)

    def _fire(self, event: str, *args) -> None:
        for fn in self._callbacks.get(event, []):
            try:
                fn(*args)
            except Exception:
                pass  # never let a callback crash the engine

    # ------------------------------------------------------------------
    # Settings persistence
    # ------------------------------------------------------------------

    def save_settings(self) -> None:
        """Write current settings to disk."""
        data = {
            "work_duration": self.work_duration,
            "short_break_duration": self.short_break_duration,
            "long_break_duration": self.long_break_duration,
            "long_break_interval": self.long_break_interval,
            "always_on_top": self.always_on_top,
        }
        try:
            with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except OSError:
            pass  # non-critical — use defaults next time

    def _load_settings(self) -> None:
        """Read settings from disk.  Silently keeps defaults on any failure."""
        if not os.path.exists(SETTINGS_PATH):
            return
        try:
            with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            for key in (
                "work_duration",
                "short_break_duration",
                "long_break_duration",
                "long_break_interval",
            ):
                if key in data and isinstance(data[key], int) and data[key] > 0:
                    setattr(self, key, data[key])
            if "always_on_top" in data:
                self.always_on_top = bool(data["always_on_top"])
        except (OSError, json.JSONDecodeError, KeyError):
            pass

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _set_state(self, new_state: TimerState) -> None:
        if self._state == new_state:
            return
        old = self._state
        self._state = new_state
        self._fire("state_change", old, new_state)

    def _complete_session(self) -> None:
        """Called when the current segment reaches 0:00."""
        prev_state = self._state

        if prev_state == TimerState.WORKING:
            self._session_count += 1
            # Determine break type
            if self._session_count % self.long_break_interval == 0:
                next_state = TimerState.LONG_BREAK
            else:
                next_state = TimerState.SHORT_BREAK
        else:
            # Any break → back to IDLE
            next_state = TimerState.IDLE

        self._set_state(next_state)
        self._fire("complete", prev_state, next_state)
