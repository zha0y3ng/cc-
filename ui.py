"""
番茄钟 UI — 圆形进度条、控制按钮、模式选择、主窗口。

基于 tkinter + ttk 标准库。CircularProgressBar 使用 Canvas.create_arc()
绘制平滑的圆环进度指示器。
"""

import tkinter as tk
from tkinter import ttk

from timer_engine import TimerEngine, TimerState
from notification import play_sound, send_notification


# ---------------------------------------------------------------------------
# 颜色方案 (暗色主题)
# ---------------------------------------------------------------------------
BG = "#1E1E1E"
SURFACE = "#2A2A2A"
TRACK = "#3A3A3A"
TEXT_PRIMARY = "#FFFFFF"
TEXT_SECONDARY = "#AAAAAA"
TEXT_MUTED = "#666666"
WORK_COLOR = "#E53935"          # 番茄红
BREAK_COLOR = "#43A047"         # 休息绿
LONG_BREAK_COLOR = "#1E88E5"    # 长休息蓝
BTN_BG = "#333333"
BTN_HOVER = "#444444"
BTN_PRESSED = "#555555"
BTN_ACTIVE_BG = "#E53935"       # 激活模式按钮背景

# 字体
FONT_TIMER = ("Consolas", 52, "bold")
FONT_MODE = ("Microsoft YaHei UI", 13, "bold")
FONT_LABEL = ("Microsoft YaHei UI", 11)
FONT_BUTTON = ("Microsoft YaHei UI", 12)
FONT_SMALL = ("Microsoft YaHei UI", 9)
FONT_MODE_BTN = ("Microsoft YaHei UI", 10, "bold")


# ---------------------------------------------------------------------------
# CircularProgressBar
# ---------------------------------------------------------------------------
class CircularProgressBar(tk.Canvas):
    """Canvas 控件，绘制圆形进度环及中央文字。"""

    def __init__(self, parent, size: int = 280, thickness: int = 20, **kwargs):
        super().__init__(
            parent,
            width=size,
            height=size,
            bg=BG,
            highlightthickness=0,
            **kwargs,
        )
        self._size = size
        self._thickness = thickness
        self._cx = size / 2
        self._cy = size / 2
        self._radius = (size - thickness) / 2 - 4

        r = self._radius
        self._bbox = (self._cx - r, self._cy - r, self._cx + r, self._cy + r)

        # 背景轨道 — 两个 180° 半圆，避免近 360° extent 的渲染异常
        self.create_arc(
            self._bbox, start=90, extent=-180,
            style="arc", width=thickness, outline=TRACK, tags="track",
        )
        self.create_arc(
            self._bbox, start=270, extent=-180,
            style="arc", width=thickness, outline=TRACK, tags="track",
        )

        # 进度弧（覆盖在轨道之上）
        self._progress = self.create_arc(
            self._bbox,
            start=90,
            extent=-0.001,
            style="arc",
            width=thickness,
            outline=WORK_COLOR,
            tags="progress",
        )

        # 中央倒计时文字 (MM:SS)
        self._timer_text_id = self.create_text(
            self._cx,
            self._cy - 8,
            text="25:00",
            font=FONT_TIMER,
            fill=TEXT_PRIMARY,
            anchor="center",
            tags="timer",
        )

        # 模式标签
        self._mode_text_id = self.create_text(
            self._cx,
            self._cy + 36,
            text="就绪",
            font=FONT_MODE,
            fill=TEXT_SECONDARY,
            anchor="center",
            tags="mode",
        )

        self._current_color = WORK_COLOR

    # ------------------------------------------------------------------
    # 公开更新方法
    # ------------------------------------------------------------------

    def set_progress(self, ratio: float) -> None:
        """更新进度弧。ratio: 0.0（无进度）→ 1.0（满环）。"""
        clamped = max(0.0, min(1.0, ratio))
        # 保持极小下限，避免零 extent 导致的闪烁
        if clamped < 0.002:
            clamped = 0.002
        extent = -360.0 * clamped
        self.itemconfig(self._progress, extent=extent)

    def set_timer_text(self, text: str) -> None:
        """更新中央倒计时文字（如 '24:59'）。"""
        self.itemconfig(self._timer_text_id, text=text)

    def set_mode_label(self, text: str) -> None:
        """更新模式标签。"""
        self.itemconfig(self._mode_text_id, text=text)

    def set_color(self, color: str) -> None:
        """设置进度环和模式标签的颜色。"""
        self._current_color = color
        self.itemconfig(self._progress, outline=color)
        self.itemconfig(self._mode_text_id, fill=color)


# ---------------------------------------------------------------------------
# SettingsDialog
# ---------------------------------------------------------------------------
class SettingsDialog(tk.Toplevel):
    """模态设置弹窗。"""

    def __init__(self, parent, engine: TimerEngine):
        super().__init__(parent)
        self.title("设置")
        self.configure(bg=SURFACE)
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self._engine = engine

        self._var_work = tk.IntVar(value=engine.work_duration // 60)
        self._var_short = tk.IntVar(value=engine.short_break_duration // 60)
        self._var_long = tk.IntVar(value=engine.long_break_duration // 60)
        self._var_interval = tk.IntVar(value=engine.long_break_interval)

        self._build()
        self._centre_on_parent(parent)

    def _build(self) -> None:
        pad = {"padx": 20, "pady": (10, 2)}
        lbl_opts = {
            "font": FONT_LABEL,
            "background": SURFACE,
            "foreground": TEXT_PRIMARY,
        }

        # 专注时长
        tk.Label(self, text="专注时长（分钟）：", **lbl_opts).pack(anchor="w", **pad)
        s = ttk.Spinbox(
            self, from_=1, to=120, textvariable=self._var_work,
            width=6, font=FONT_LABEL, state="readonly",
        )
        s.pack(anchor="w", padx=20, pady=(0, 8))

        # 短休息时长
        tk.Label(self, text="短休息时长（分钟）：", **lbl_opts).pack(anchor="w", **pad)
        s = ttk.Spinbox(
            self, from_=1, to=60, textvariable=self._var_short,
            width=6, font=FONT_LABEL, state="readonly",
        )
        s.pack(anchor="w", padx=20, pady=(0, 8))

        # 长休息时长
        tk.Label(self, text="长休息时长（分钟）：", **lbl_opts).pack(anchor="w", **pad)
        s = ttk.Spinbox(
            self, from_=1, to=120, textvariable=self._var_long,
            width=6, font=FONT_LABEL, state="readonly",
        )
        s.pack(anchor="w", padx=20, pady=(0, 8))

        # 长休息间隔
        tk.Label(self, text="每 N 次专注后长休息：", **lbl_opts).pack(anchor="w", **pad)
        s = ttk.Spinbox(
            self, from_=1, to=10, textvariable=self._var_interval,
            width=6, font=FONT_LABEL, state="readonly",
        )
        s.pack(anchor="w", padx=20, pady=(0, 12))

        # 按钮
        btn_frame = ttk.Frame(self)
        btn_frame.pack(fill="x", padx=20, pady=(0, 16))
        ttk.Button(btn_frame, text="取消", command=self.destroy).pack(
            side="right", padx=(8, 0)
        )
        ttk.Button(btn_frame, text="保存", command=self._on_save).pack(side="right")

    def _on_save(self) -> None:
        e = self._engine
        e.work_duration = self._var_work.get() * 60
        e.short_break_duration = self._var_short.get() * 60
        e.long_break_duration = self._var_long.get() * 60
        e.long_break_interval = self._var_interval.get()
        e.save_settings()
        self.destroy()

    def _centre_on_parent(self, parent) -> None:
        self.update_idletasks()
        pw, ph = parent.winfo_width(), parent.winfo_height()
        px, py = parent.winfo_rootx(), parent.winfo_rooty()
        w, h = self.winfo_width(), self.winfo_height()
        x = px + (pw - w) // 2
        y = py + (ph - h) // 2
        self.geometry(f"+{x}+{y}")


# ---------------------------------------------------------------------------
# ModeButton — 模式选择按钮（自定义 tk Label，可高亮）
# ---------------------------------------------------------------------------
class ModeButton(tk.Label):
    """可高亮的模式选择按钮。"""

    _NORMAL_BG = SURFACE
    _NORMAL_FG = TEXT_SECONDARY

    def __init__(self, parent, text: str, active_bg: str, **kwargs):
        super().__init__(
            parent,
            text=text,
            font=FONT_MODE_BTN,
            bg=self._NORMAL_BG,
            fg=self._NORMAL_FG,
            cursor="hand2",
            padx=12,
            pady=6,
            **kwargs,
        )
        self._active_bg = active_bg
        self._active = False
        self._bind_hover()

    def _bind_hover(self) -> None:
        self.bind("<Enter>", lambda e: self._on_enter())
        self.bind("<Leave>", lambda e: self._on_leave())

    def _on_enter(self) -> None:
        if not self._active:
            self.config(bg="#3A3A3A")

    def _on_leave(self) -> None:
        if not self._active:
            self.config(bg=self._NORMAL_BG)

    def set_active(self, active: bool) -> None:
        self._active = active
        if active:
            self.config(bg=self._active_bg, fg="#FFFFFF")
        else:
            self.config(bg=self._NORMAL_BG, fg=self._NORMAL_FG)


# ---------------------------------------------------------------------------
# PomodoroUI — 主窗口
# ---------------------------------------------------------------------------
class PomodoroUI(tk.Tk):
    """番茄钟主窗口。"""

    def __init__(self):
        super().__init__()
        self.title("番茄钟")
        self.configure(bg=BG)
        self.resizable(False, False)

        # 引擎
        self._engine = TimerEngine()
        self._engine.register_callback("state_change", self._on_state_change)
        self._engine.register_callback("complete", self._on_complete)

        self._last_state = self._engine.state
        self._tick_after_id: str | None = None

        # 构建界面
        self._setup_ttk_style()
        self._build()

        # 恢复置顶设置
        if self._engine.always_on_top:
            self.attributes("-topmost", True)
            self._var_top.set(True)

        self._sync_display()
        self._tick_loop()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ------------------------------------------------------------------
    # ttk 样式
    # ------------------------------------------------------------------
    def _setup_ttk_style(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")

        style.configure(
            "Pomodoro.TButton",
            font=FONT_BUTTON,
            padding=(16, 8),
            background=BTN_BG,
            foreground=TEXT_PRIMARY,
            borderwidth=0,
            focusthickness=0,
        )
        style.map(
            "Pomodoro.TButton",
            background=[("active", BTN_HOVER), ("pressed", BTN_PRESSED)],
        )

        style.configure(
            "Pomodoro.TCheckbutton",
            font=FONT_SMALL,
            background=BG,
            foreground=TEXT_SECONDARY,
        )
        style.map(
            "Pomodoro.TCheckbutton",
            background=[("active", BG)],
        )

    # ------------------------------------------------------------------
    # 布局
    # ------------------------------------------------------------------
    def _build(self) -> None:
        """从上到下组装界面。"""

        # ---- 顶栏：模式指示 + 置顶 + 设置按钮 ----
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", padx=16, pady=(14, 0))

        self._lbl_mode_badge = tk.Label(
            top, text="● 就绪", font=FONT_MODE, bg=BG, fg=TEXT_SECONDARY,
        )
        self._lbl_mode_badge.pack(side="left")

        # 设置齿轮
        self._btn_settings = tk.Label(
            top, text="⚙", font=("Segoe UI", 14), bg=BG,
            fg=TEXT_MUTED, cursor="hand2",
        )
        self._btn_settings.pack(side="right", padx=(8, 0))
        self._btn_settings.bind("<Button-1>", lambda e: self._open_settings())

        # 置顶
        self._var_top = tk.BooleanVar(value=False)
        self._chk_top = ttk.Checkbutton(
            top, text="置顶", variable=self._var_top,
            command=self._on_always_on_top_toggle,
            style="Pomodoro.TCheckbutton",
        )
        self._chk_top.pack(side="right")

        # ---- 圆形进度环 ----
        self._progress = CircularProgressBar(self, size=280, thickness=20)
        self._progress.pack(pady=(20, 8))

        # ---- 会话计数 ----
        self._lbl_sessions = tk.Label(
            self, text="已完成：0 次专注",
            font=FONT_LABEL, bg=BG, fg=TEXT_SECONDARY,
        )
        self._lbl_sessions.pack(pady=(0, 10))

        # ---- 模式选择按钮 ----
        mode_frame = tk.Frame(self, bg=BG)
        mode_frame.pack(pady=(0, 6))

        self._btn_mode_work = ModeButton(mode_frame, "🍅 专注", WORK_COLOR)
        self._btn_mode_work.pack(side="left", padx=4)
        self._btn_mode_work.bind("<Button-1>", lambda e: self._on_mode_select(TimerState.WORKING))

        self._btn_short_break = ModeButton(mode_frame, "☕ 短休息", BREAK_COLOR)
        self._btn_short_break.pack(side="left", padx=4)
        self._btn_short_break.bind("<Button-1>", lambda e: self._on_mode_select(TimerState.SHORT_BREAK))

        self._btn_long_break = ModeButton(mode_frame, "🌴 长休息", LONG_BREAK_COLOR)
        self._btn_long_break.pack(side="left", padx=4)
        self._btn_long_break.bind("<Button-1>", lambda e: self._on_mode_select(TimerState.LONG_BREAK))

        self._mode_buttons = {
            TimerState.WORKING: self._btn_mode_work,
            TimerState.SHORT_BREAK: self._btn_short_break,
            TimerState.LONG_BREAK: self._btn_long_break,
        }

        # ---- 控制按钮 ----
        btn_frame = tk.Frame(self, bg=BG)
        btn_frame.pack(pady=(8, 4))

        self._btn_main = ttk.Button(
            btn_frame, text="▶  开始专注",
            style="Pomodoro.TButton", command=self._on_start_pause, width=16,
        )
        self._btn_main.pack(side="left", padx=6)

        self._btn_reset = ttk.Button(
            btn_frame, text="↺  重置",
            style="Pomodoro.TButton", command=self._on_reset, width=16,
        )
        self._btn_reset.pack(side="left", padx=6)

        # ---- 跳过按钮 ----
        self._btn_skip = ttk.Button(
            self, text="跳过当前阶段", style="Pomodoro.TButton",
            command=self._on_skip, width=16,
        )
        self._btn_skip.pack(pady=(0, 10))

        # ---- 状态栏 ----
        self._lbl_status = tk.Label(
            self, text="就绪 — 点击「开始专注」或选择一个模式",
            font=FONT_SMALL, bg=BG, fg=TEXT_MUTED,
        )
        self._lbl_status.pack(side="bottom", fill="x", pady=(0, 12))

    # ------------------------------------------------------------------
    # Tick 循环
    # ------------------------------------------------------------------
    def _tick_loop(self) -> None:
        """每 ~100ms 刷新显示。"""
        remaining = self._engine.tick()
        self._progress.set_timer_text(self._format_time(remaining))
        self._progress.set_progress(self._engine.progress_ratio)

        state = self._engine.state
        if state == TimerState.IDLE:
            self._lbl_status.config(text="就绪 — 点击「开始专注」或选择一个模式")
        elif self._engine.is_running:
            self._lbl_status.config(
                text=f"{self._engine.mode_label}中 — 剩余 {self._format_time(remaining)}"
            )
        else:
            self._lbl_status.config(
                text=f"已暂停 — 剩余 {self._format_time(remaining)}"
            )

        if state != self._last_state:
            self._sync_display()
            self._last_state = state

        self._tick_after_id = self.after(100, self._tick_loop)

    # ------------------------------------------------------------------
    # 事件处理
    # ------------------------------------------------------------------
    def _on_start_pause(self) -> None:
        if self._engine.is_running:
            self._engine.pause()
        elif self._engine.state == TimerState.IDLE:
            self._engine.start()
        else:
            self._engine.start()
        self._sync_display()

    def _on_mode_select(self, mode: TimerState) -> None:
        """点击模式按钮，直接开始该模式的计时。"""
        self._engine.start_mode(mode)
        self._sync_display()

    def _on_reset(self) -> None:
        self._engine.reset()
        self._sync_display()
        self._lbl_status.config(text="已重置 — 选择一个模式开始")

    def _on_skip(self) -> None:
        if self._engine.state == TimerState.IDLE:
            return
        self._engine.skip()
        self._sync_display()

    def _on_always_on_top_toggle(self) -> None:
        on = self._var_top.get()
        self.attributes("-topmost", on)
        self._engine.always_on_top = on
        self._engine.save_settings()

    def _on_state_change(self, old: TimerState, new: TimerState) -> None:
        self._last_state = new
        self._sync_display()

    def _on_complete(self, prev_state: TimerState, next_state: TimerState) -> None:
        """计时结束回调。"""
        play_sound()

        if prev_state == TimerState.WORKING:
            title = "专注完成！"
            msg = (
                f"太棒了！休息一下吧（{self._engine.mode_label}"
                f" {self._engine.total_seconds // 60} 分钟）"
            )
        else:
            title = "休息结束"
            msg = "该开始下一轮专注了！"

        send_notification(title, msg)
        self._flash_window()
        self._sync_display()

    def _on_close(self) -> None:
        if self._tick_after_id:
            self.after_cancel(self._tick_after_id)
            self._tick_after_id = None
        self._engine.save_settings()
        self.destroy()

    def _open_settings(self) -> None:
        SettingsDialog(self, self._engine)

    # ------------------------------------------------------------------
    # 辅助方法
    # ------------------------------------------------------------------
    def _sync_display(self) -> None:
        """同步所有 UI 元素到当前引擎状态。"""
        state = self._engine.state
        remaining = self._engine.remaining_seconds

        self._progress.set_timer_text(self._format_time(remaining))
        self._progress.set_progress(self._engine.progress_ratio)

        # 颜色映射
        color_map = {
            TimerState.WORKING: WORK_COLOR,
            TimerState.SHORT_BREAK: BREAK_COLOR,
            TimerState.LONG_BREAK: LONG_BREAK_COLOR,
            TimerState.IDLE: WORK_COLOR,
        }
        color = color_map[state]
        self._progress.set_color(color)
        self._progress.set_mode_label(self._engine.mode_label)

        # 模式徽章
        self._lbl_mode_badge.config(
            text=f"● {self._engine.mode_label}", fg=color,
        )

        # 会话计数
        self._lbl_sessions.config(
            text=f"已完成：{self._engine.session_count} 次专注"
        )

        # 主按钮文字
        if self._engine.is_running:
            self._btn_main.config(text="⏸  暂停")
        elif state == TimerState.IDLE:
            self._btn_main.config(text="▶  开始专注")
        else:
            self._btn_main.config(text="▶  继续")

        # 跳过按钮：空闲时禁用
        if state == TimerState.IDLE:
            self._btn_skip.state(["disabled"])
        else:
            self._btn_skip.state(["!disabled"])

        # 模式按钮高亮
        for mode, btn in self._mode_buttons.items():
            btn.set_active(state == mode)

    def _flash_window(self) -> None:
        """短暂窗口闪烁以引起注意。"""
        try:
            self.attributes("-topmost", True)
            self.update()
            self.after(400, lambda: self.attributes("-topmost", self._var_top.get()))
        except Exception:
            pass

    @staticmethod
    def _format_time(seconds: float) -> str:
        s = max(0, int(seconds))
        m, s = divmod(s, 60)
        return f"{m:02d}:{s:02d}"
