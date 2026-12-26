"""Launch the normal GUI without flags, observe its main window and request a clean exit."""

import os
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import win32gui
import win32process


def verify(exe):
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.endswith("_API_KEY") and k not in {"PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV"}
    }
    env["PATH"] = env["WINDIR"] + r"\system32;" + env["WINDIR"]
    with TemporaryDirectory() as profile:
        env["LOCALAPPDATA"] = profile
        app = subprocess.Popen(
            [str(exe.resolve())], env=env, cwd=profile, creationflags=subprocess.CREATE_NO_WINDOW
        )
        try:

            def window(hwnd, windows):
                if win32process.GetWindowThreadProcessId(hwnd)[1] == app.pid and win32gui.IsWindowVisible(
                    hwnd
                ):
                    if win32gui.GetWindowText(hwnd).startswith("Among Agents"):
                        windows.append(hwnd)

            windows = []
            for _ in range(240):
                win32gui.EnumWindows(window, windows)
                if windows or app.poll() is not None:
                    break
                time.sleep(0.1)
            assert windows, "No main window"
            time.sleep(1)
            hwnd = windows[0]
            print("Windows GUI", win32gui.GetWindowText(hwnd), win32gui.GetClientRect(hwnd))
            win32gui.PostMessage(hwnd, 0x10, 0, 0)
            assert app.wait(timeout=12) == 0
            assert (Path(profile) / "AmongAgents" / "voyages.db").exists()
            assert not (Path(profile) / "AmongAgents" / "startup.log").exists()
        finally:
            if app.poll() is None:
                app.terminate()
                app.wait(timeout=5)


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
