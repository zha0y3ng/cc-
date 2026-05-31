"""
Pomodoro Timer — a desktop focus timer with the classic
25-minute work / 5-minute break cycle.

Launch:   python main.py
"""

import sys
import os

# Ensure the pomodoro package is on the path so that imports work
# regardless of the working directory.
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

from ui import PomodoroUI


def main() -> None:
    app = PomodoroUI()

    # Centre on screen
    app.update_idletasks()
    w = app.winfo_width()
    h = app.winfo_height()
    sw = app.winfo_screenwidth()
    sh = app.winfo_screenheight()
    x = (sw - w) // 2
    y = (sh - h) // 2
    app.geometry(f"+{x}+{y}")

    app.mainloop()


if __name__ == "__main__":
    main()
