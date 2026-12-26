import os
import sys
import tempfile
import traceback
from pathlib import Path


def main():
    folder = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "AmongAgents"
    smoke = "--smoke" in sys.argv
    if smoke:
        temporary = tempfile.TemporaryDirectory(prefix="AmongAgentsQA-")
        folder = Path(temporary.name)
    try:
        from ui.app import App

        app = App(folder, smoke)
        try:
            if smoke:
                from ui.smoke import exercise

                exercise(app, Path(sys.argv[sys.argv.index("--smoke") + 1]))
            else:
                app.run()
        finally:
            app.close()
        if smoke:
            temporary.cleanup()
    except Exception as exc:
        folder.mkdir(parents=True, exist_ok=True)
        frames = traceback.extract_tb(exc.__traceback__)
        log = folder / "startup.log"
        log.write_text(
            "\n".join(f"{Path(f.filename).name}:{f.lineno} {f.name}" for f in frames)
            + "\n"
            + type(exc).__name__,
            "utf8",
        )
        if not smoke and getattr(sys, "frozen", False):
            import ctypes

            ctypes.windll.user32.MessageBoxW(
                None, "启动失败，请检查资源包。诊断文件 " + str(log), "Among Agents", 16
            )
        raise


if __name__ == "__main__":
    main()
