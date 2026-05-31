"""
Cross-platform notification manager — sound alerts and desktop toasts.

Uses only the Python standard library.  Notification paths are best-effort:
if the OS mechanism fails the sound still plays and the app window
provides a visual cue.
"""

import platform
import subprocess
import threading


_SYSTEM = platform.system()


def play_sound() -> None:
    """Play a notification sound on a daemon thread (non-blocking)."""
    t = threading.Thread(target=_play_sound_impl, daemon=True)
    t.start()


def _play_sound_impl() -> None:
    """Platform-specific sound implementation."""
    try:
        if _SYSTEM == "Windows":
            import winsound

            winsound.PlaySound(
                "SystemExclamation", winsound.SND_ALIAS | winsound.SND_ASYNC
            )
        elif _SYSTEM == "Darwin":
            subprocess.run(
                ["afplay", "/System/Library/Sounds/Ping.aiff"],
                capture_output=True,
                timeout=2,
            )
        else:  # Linux / other
            # Try PulseAudio / PipeWire first, fall back to ALSA
            try:
                subprocess.run(
                    ["paplay", "/usr/share/sounds/freedesktop/stereo/complete.oga"],
                    capture_output=True,
                    timeout=2,
                )
            except FileNotFoundError:
                subprocess.run(
                    ["aplay", "/usr/share/sounds/purple/alert.wav"],
                    capture_output=True,
                    timeout=2,
                )
    except Exception:
        pass  # sound is non-critical


def send_notification(title: str, message: str) -> None:
    """Send a desktop toast notification (best-effort)."""
    try:
        if _SYSTEM == "Windows":
            _notify_windows(title, message)
        elif _SYSTEM == "Darwin":
            _notify_macos(title, message)
        else:
            _notify_linux(title, message)
    except Exception:
        pass  # notification is non-critical


def _notify_windows(title: str, message: str) -> None:
    """Windows toast via PowerShell."""
    # Escape single quotes for PowerShell
    safe_title = title.replace("'", "''")
    safe_msg = message.replace("'", "''")
    ps_script = f"""
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
$template = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
$textNodes = $template.GetElementsByTagName('text')
$textNodes.Item(0).AppendChild($template.CreateTextNode('{safe_title}')) > $null
$textNodes.Item(1).AppendChild($template.CreateTextNode('{safe_msg}')) > $null
$toast = [Windows.UI.Notifications.ToastNotification]::new($template)
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('Pomodoro').Show($toast)
"""
    subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_script],
        capture_output=True,
        timeout=5,
    )


def _notify_macos(title: str, message: str) -> None:
    """macOS Notification Center via osascript."""
    safe_title = title.replace('"', '\\"')
    safe_msg = message.replace('"', '\\"')
    subprocess.run(
        [
            "osascript",
            "-e",
            f'display notification "{safe_msg}" with title "{safe_title}"',
        ],
        capture_output=True,
        timeout=3,
    )


def _notify_linux(title: str, message: str) -> None:
    """Linux freedesktop notification via notify-send."""
    subprocess.run(
        ["notify-send", title, message],
        capture_output=True,
        timeout=3,
    )
