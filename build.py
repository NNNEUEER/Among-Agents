"""Build from the project root using Python 3.12 x64. No user profiles enter the package."""

import io
import os
import shutil
import struct
import subprocess
import sys
import zipfile
from importlib import metadata
from pathlib import Path

import pygame as pg

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "release"
APP = OUT / "AmongAgents"
WORK = ROOT / "build"


def icon():
    # Original vector radar motif shared with the in-game toolbar.
    png = []
    for n in (16, 32, 48, 64, 128, 256):
        img = pg.Surface((256, 256), pg.SRCALPHA)
        pg.draw.rect(img, "#121b3a", (0, 0, 256, 256), border_radius=59)
        for radius in (94, 63):
            pg.draw.circle(img, "#68eadf", (128, 128), radius, 9)
        pg.draw.circle(img, "#ff8095", (90, 158), 16)
        pg.draw.line(img, "#ffffff", (128, 128), (207, 49), 13)
        pg.draw.circle(img, "white", (128, 128), 12)
        buf = io.BytesIO()
        pg.image.save(pg.transform.smoothscale(img, (n, n)), buf, "icon.png")
        png.append((n % 256, buf.getvalue()))
    with (WORK / "radar.ico").open("wb") as f:
        f.write(struct.pack("<HHH", 0, 1, len(png)))
        cursor = 6 + 16 * len(png)
        for n, data in png:
            f.write(struct.pack("<BBBBHHII", n, n, 0, 0, 1, 32, len(data), cursor))
            cursor += len(data)
        for _, data in png:
            f.write(data)


def resources():
    for name in ("assets", "maps", "skins", "configs", "docs"):
        if (ROOT / name).exists():
            shutil.copytree(ROOT / name, APP / name, dirs_exist_ok=True)
    for name in ("README.md", "NOTICE.md"):
        if (ROOT / name).exists():
            shutil.copy2(ROOT / name, APP / name)
    licenses = APP / "licenses"
    licenses.mkdir(exist_ok=True)
    shutil.copy2(Path(sys.base_prefix) / "LICENSE.txt", licenses / "Python.txt")
    shutil.copy2(Path(pg.__file__).parent / "docs/generated/LGPL.txt", licenses / "pygame-ce-LGPL.txt")
    for name in (
        "pygame-ce",
        "httpx",
        "pywin32",
        "anyio",
        "idna",
        "certifi",
        "h11",
        "httpcore",
        "typing_extensions",
    ):
        dist = metadata.distribution(name)
        for file in dist.files or []:
            if file.name.lower().startswith(("license", "copying", "authors")) and file.suffix not in (
                ".py",
                ".pyc",
            ):
                src = Path(file.locate())
                dest = licenses / name / file.name
                dest.parent.mkdir(exist_ok=True, parents=True)
                shutil.copy2(src, dest)


def run(*cmd):
    subprocess.run(cmd, cwd=ROOT, check=True)


def main():
    WORK.mkdir(exist_ok=True)
    icon()
    run(sys.executable, "-m", "pytest", "-q")
    run(
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--windowed",
        "--onedir",
        "--noupx",
        "--log-level",
        "WARN",
        "--name",
        "AmongAgents",
        "--icon",
        str(WORK / "radar.ico"),
        "--distpath",
        str(OUT),
        "--specpath",
        str(WORK),
        "--workpath",
        str(WORK / "freeze"),
        "--hidden-import",
        "win32timezone",
        "--exclude-module",
        "pytest",
        str(ROOT / "main.py"),
    )
    resources()
    run(sys.executable, "tests/check_windows.py", str(APP / "AmongAgents.exe"))
    run(str(APP / "AmongAgents.exe"), "--smoke", str(WORK / "verification"))
    with zipfile.ZipFile(OUT / "AmongAgents-Windows-x64.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for file in APP.rglob("*"):
            if file.is_file():
                z.write(file, file.relative_to(OUT))
    print("Verified", APP / "AmongAgents.exe")


if __name__ == "__main__":
    os.chdir(ROOT)
    main()
