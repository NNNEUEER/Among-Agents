import json
import math
import os
from functools import lru_cache
from pathlib import Path

import pygame as pg

from game.config import ROOT, SKINS

W, H = 1440, 810
BG = "#080e23"
NAVY = "#101c36"
PANEL = "#152744"
BORDER = "#304563"
WHITE = "#f1f6ff"
DIM = "#9db3ce"
ICE = "#68eadf"
BLUE = "#7cafff"
RED = "#ff8095"
YELLOW = "#ffd28c"
VIOLET = "#baabff"
INK = "#071b27"
ASSETS = ROOT / "assets"


@lru_cache(64)
def font(size, bold=False, latin=False):
    folder = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    file = "bahnschrift.ttf" if latin else "msyhbd.ttc" if bold else "msyh.ttc"
    if (folder / file).is_file():
        return pg.font.Font(folder / file, size)
    return pg.font.SysFont("microsoftyahei,simhei,arial", size, bold)


@lru_cache(1500)
def letters(msg, size, col, bold, latin):
    return font(size, bold, latin).render(msg, True, col)


def fit(msg, width, size, bold=False):
    f = font(size, bold)
    if f.size(msg)[0] <= width:
        return msg
    while msg and f.size(msg + "…")[0] > width:
        msg = msg[:-1]
    return msg + "…"


@lru_cache(4096)
def lines(msg, width, size):
    out = []
    f = font(size)
    for part in str(msg).splitlines():
        line = ""
        for ch in part:
            if f.size(line + ch)[0] > width:
                out.append(line)
                line = ""
            line += ch
        out.append(line)
    return out


def txt(s, msg, x, y, size=18, col=WHITE, bold=False, anchor="midleft", maxw=0, latin=False):
    msg = str(msg).replace("\x00", "").replace("\n", " ")
    if maxw:
        msg = fit(msg, maxw, size, bold)
    if msg:
        label = letters(msg, size, col, bold, latin)
        rect = label.get_rect(**{anchor: (int(x), int(y))})
        s.blit(label, rect)
        return rect


def box(s, r, col=NAVY, border=None, radius=14):
    r = pg.Rect(r)
    pg.draw.rect(s, col, r, border_radius=radius)
    if border:
        pg.draw.rect(s, border, r, 1, border_radius=radius)
    return r


@lru_cache(24)
def shade(w, h, color, alpha):
    img = pg.Surface((w, h), pg.SRCALPHA)
    img.fill((*pg.Color(color)[:3], alpha))
    return img


def tag(s, msg, x, y, color=ICE, size=14):
    width = font(size, True).size(msg)[0] + 20
    box(s, (x, y - 14, width, 28), pg.Color(BG).lerp(pg.Color(color), 0.15), None, 8)
    txt(s, msg, x + 10, y, size, color, True)
    return width


def clock(t):
    return f"{int(t) // 60:02d}:{int(t) % 60:02d}"


@lru_cache(32)
def texture(path):
    return pg.image.load(str(path)).convert_alpha()


@lru_cache(8)
def wallpaper(name):
    return pg.transform.smoothscale(texture(ASSETS / name), (W, H))


@lru_cache(40)
def frames(name):
    file = SKINS[name]
    spec = json.loads(file.read_text("utf8"))
    if "atlas" in spec:
        i = spec["atlas"]
        result = {}
        for side in ("front", "right", "back"):
            sheet = texture(ASSETS / (side + ".png"))
            y0, y1 = ([0, 416, 832, 1254] if side == "front" else [0, 412, 825, 1254])[
                i // 3 : i // 3 + 2
            ]
            result[side] = sheet.subsurface((418 * (i % 3), y0, 418, y1 - y0))
        result["left"] = pg.transform.flip(result["right"], True, False)
    elif "sheet" in spec:
        # Existing three-view sheets are loaded unchanged. Alpha-test the paper
        # connected to the edge of each viewport, preserving enclosed white areas.
        sheet = texture(file.parent / spec["sheet"])
        a, b, y, end = spec["cuts"]
        edges = [3, a, b, sheet.get_width() - 3]
        result = {}
        for i, side in enumerate(("front", "left", "back")):
            x = edges[i]
            img = sheet.subsurface((x, y, edges[i + 1] - x, end - y)).copy()
            if spec.get("material") == "paper":
                white = pg.mask.from_threshold(img, pg.Color("white"), (21, 21, 21, 255))
                outer = white.connected_component((1, 1))
                outer.to_surface(img, setcolor=(0, 0, 0, 0), unsetcolor=None)
                body = pg.mask.from_surface(img).connected_component()
                body.to_surface(img, setcolor=None, unsetcolor=(0, 0, 0, 0))
            result[side] = img
        result["right"] = pg.transform.flip(result["left"], True, False)
    else:
        result = {side: texture(file.parent / spec[side]) for side in ("front", "left", "back", "right")}
    return result


@lru_cache(480)
def sprite(name, face, height, avatar=False, dead=False):
    img = frames(name)[face]
    w, h = img.get_size()
    if avatar:
        d = min(w, int(h * 0.58))
        img = img.subsurface(((w - d) // 2, 0, d, d))
        w = h = d
    out = pg.transform.smoothscale(img, (max(1, round(height * w / h)), height))
    if dead:
        out = pg.transform.grayscale(out)
        if not avatar:
            out = pg.transform.rotate(out, -78)
    return out


def portrait(s, name, x, y, h, face="front", dead=False, avatar=False):
    pic = sprite(name, face, int(h), avatar, dead)
    r = pic.get_rect(**{("center" if avatar else "midbottom"): (int(x), int(y))})
    s.blit(pic, r)
    return r


def radar(s, x, y, r, color=ICE):
    pg.draw.circle(s, color, (x, y), r, 2)
    pg.draw.circle(s, color, (x, y), r // 2, 1)
    pg.draw.line(s, color, (x, y), (x + r - 3, y - r + 3), 2)
    pg.draw.circle(s, color, (x - 4, y + 2), 2)


def stars(s, t):
    for i in range(56):
        x = (i * 289.3 + t * 6 * (1 + i % 3)) % W
        y = (i * 123.2 + 42) % H
        k = round(128 + 80 * math.sin(i + t))
        pg.draw.circle(s, (k, k, 234), (x, y), 1 + (i % 7 == 0))
