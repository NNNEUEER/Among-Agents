import math
from functools import lru_cache

import pygame as pg

from game.deck import interval
from ui.graphics import (
    BG,
    BORDER,
    DIM,
    ICE,
    INK,
    NAVY,
    RED,
    WHITE,
    YELLOW,
    box,
    fit,
    font,
    portrait,
    sprite,
    tag,
    texture,
    txt,
)

VIEW = pg.Rect(10, 81, 1002, 657)


@lru_cache(3)
def surface(deck, sw, sh):
    img = texture(deck.folder / deck.data["image"]).copy()
    for x, y, bottom in deck.data.get("gates", []):
        # Draw sliding access bridges over the cutaway bulkheads.
        box(img, (x - 30, y - 14, 60, bottom - y + 28), "#192344", "#819bc1", 5)
        box(img, (x - 24, y - 13, 48, bottom - y + 25), "#536b90", None, 4)
        for yy in range(y - 6, bottom + 12, 13):
            pg.draw.line(img, "#344766", (x - 21, yy), (x + 21, yy), 2)
            pg.draw.line(img, "#6c82a6", (x - 21, yy + 2), (x + 21, yy + 2))
        for dx in (-26, 26):
            pg.draw.line(img, ICE, (x + dx, y), (x + dx, bottom), 3)
        for yy in (y, bottom):
            pg.draw.lines(img, "#c6f6ff", False, [(x - 9, yy), (x, yy + 6), (x + 9, yy)], 3)
    return pg.transform.smoothscale(img, (sw, sh))


@lru_cache(24)
def sight(deck, origin, radius):
    points = []
    for i in range(100):
        a = i * math.tau / 100
        dest = origin[0] + math.cos(a) * radius, origin[1] + math.sin(a) * radius
        end = 0.0
        for u, v in sorted(seg for rect in deck.floor if (seg := interval(origin, dest, rect))):
            if u > end + 1e-7:
                break
            end = max(end, v)
        points.append((origin[0] + (dest[0] - origin[0]) * end, origin[1] + (dest[1] - origin[1]) * end))
    return points


def stride(s, skin, x, y, size, face, t):
    frame = sprite(skin, face, size)
    w, h = frame.get_size()
    r = frame.get_rect(midbottom=(x, round(y)))
    # Boot strips animate independently at the end of each stride.
    lift = max(2, round(size * 0.06))
    split = h - lift
    s.blit(frame, r, (0, 0, w, split))
    step = math.sin(t * 11)
    for side, sign in ((0, -1), (1, 1)):
        start = w * side // 2
        width = w * (side + 1) // 2 - start
        offset = round(sign * step * lift * 0.55) if face in ("left", "right") else 0
        raised = round(max(0, sign * step) * lift * 0.5)
        s.blit(frame, (r.x + start + offset, r.y + split - raised), (start, split, width, lift))
    return r


def scene(app):
    s = app.s
    w = app.session.world
    deck = w.deck
    sw, sh = deck.data["size"]
    scale = app.zoom * min(VIEW.w / sw, VIEW.h / sh)
    mw, mh = round(sw * scale), round(sh * scale)
    for axis, extra in enumerate((mw - VIEW.w, mh - VIEW.h)):
        limit = max(0, extra / 2)
        app.pan[axis] = min(limit, max(-limit, app.pan[axis]))
    ox = VIEW.centerx - mw // 2 + app.pan.x
    oy = VIEW.centery - mh // 2 + app.pan.y

    def at(pos):
        return round(ox + pos[0] * scale), round(oy + pos[1] * scale)

    s.set_clip(VIEW)
    s.blit(surface(deck, mw, mh), (ox, oy))
    focus = w.people.get(app.selected)
    local = focus and app.local
    for k, room in deck.rooms.items():
        x, y = at(room.get("label", (room["center"][0] - 107, room["center"][1] - 97)))
        ww = font(15, True).size(k)[0] + 24
        box(s, (x - ww // 2, y - 14, ww, 28), NAVY, BORDER, 9)
        txt(s, k, x, y, 15, WHITE, True, "center")
    if app.options["markers"]:
        for k, task in deck.tasks.items():
            if focus and k not in focus.tasks:
                continue
            x, y = at(task["at"])
            pg.draw.circle(s, YELLOW, (x, y), 11, 2)
            pg.draw.circle(s, INK, (x, y), 9)
            txt(s, "!", x, y, 14, YELLOW, True, "center")
        x, y = at(deck.console)
        pg.draw.circle(s, "#3d1826", (x, y), 12)
        pg.draw.circle(s, RED, (x, y), 8)
        pg.draw.circle(s, WHITE, (x - 2, y - 2), 2)
    if focus and focus.alive and focus.path:
        pg.draw.lines(s, ICE, False, list(map(at, [focus.pos] + focus.path)), 2)
    if local:
        mist = pg.Surface(VIEW.size, pg.SRCALPHA)
        mist.fill((3, 7, 25, 192))
        if focus.alive:
            points = [
                (x - VIEW.x, y - VIEW.y) for x, y in map(at, sight(deck, focus.pos, w.rules["vision"]))
            ]
            pg.draw.polygon(mist, (0, 0, 0, 0), points)
            pg.draw.lines(mist, (90, 239, 221, 195), True, points, 2)
        s.blit(mist, VIEW)
    for name, pos in w.bodies.items():
        if not local or w.visible(focus, pos):
            x, y = at(pos)
            pg.draw.ellipse(s, RED, (x - 28, y - 10, 56, 16), 2)
            portrait(s, app.session.agents[name].spec["skin"], x, y, max(38, scale * 62), dead=True)

    positions = []
    obstacles = [
        pg.Rect(at(pos)[0] - 27, at(pos)[1] + 8, 55, 30)
        for pos in w.bodies.values()
        if not local or w.visible(focus, pos)
    ]
    labels = []
    for p in sorted(w.alive(), key=lambda q: q.pos[1]):
        if local and p != focus and not w.visible(focus, p.pos):
            continue
        x, y = at(p.pos)
        a = app.session.agents[p.name]
        size = int(min(132, max(52, scale * 80)))
        ground = x, y
        # Fan out co-located portraits without moving the simulation anchor.
        for j in range(1, 18):
            if not any(abs(x - X) < size * 0.72 and abs(y - Y) < size * 0.48 for X, Y in positions):
                break
            x = ground[0] + int(size * 0.74 * ((j + 1) // 2) * (1 if j % 2 else -1))
        positions.append((x, y))
        obstacles.append(pg.Rect(x - size * 0.33, y - size * 0.77, size * 0.66, size * 0.73))
        if x != ground[0]:
            pg.draw.line(s, DIM, ground, (x, y), 1)
        color = ICE if p == focus else RED if p.role.name == "狼人" and not local else WHITE
        pg.draw.ellipse(s, NAVY, (x - size * 0.33, y - 8, size * 0.66, 13))
        if p == focus:
            pg.draw.ellipse(s, ICE, (x - size * 0.43, y - 10, size * 0.86, 18), 3)
        t = w.travel
        dy = -abs(math.sin(t * 11)) * size * 0.085 if p.path else math.sin(t * 2.8 + x) * 1.4
        if p.path:
            rect = stride(s, a.spec["skin"], x, y + dy, size, p.facing, t)
        else:
            rect = portrait(s, a.spec["skin"], x, y + dy, size, p.facing)
        if p.alive and any(item.endswith(" 的遗体") for item in p.seen):
            tag(s, "!", x - 11, y - size - 18, YELLOW)
        app.hit(rect, lambda name=p.name: app.select(name))
        if app.options["names"] or p == focus:
            labels.append((p, x, y, color))
        if p.busy:
            f = 1 - p.remaining / deck.tasks[p.busy]["seconds"]
            box(s, (x - 25, y - size - 11, 50, 7), BG, None, 3)
            box(s, (x - 24, y - size - 10, round(48 * f), 5), YELLOW, None, 3)
    for name, pos in w.bodies.items():
        if local and not w.visible(focus, pos):
            continue
        x, y = at(pos)
        tag(s, "倒地", x - 25, y + 24, RED, 13)
    for p, x, y, color in labels:
        name = fit(p.name, 92, 13, True)
        width = font(13, True).size(name)[0] + 13
        rect = pg.Rect(x - width // 2, y, width, 20)
        for dy in (0, 21, -size - 21, 42, -size - 42, 63):
            option = rect.move(0, dy)
            if option.collidelist(obstacles) < 0:
                rect = option
                break
        obstacles.append(rect.inflate(3, 1))
        if abs(rect.y - y) > size and rect.y < y:
            pg.draw.line(s, color, rect.midbottom, (x, y - size), 1)
        box(s, rect, BG, None, 5)
        txt(s, name, *rect.center, 13, color, True, "center")
    s.set_clip(None)
    if app.zoom > 1:
        app.button((26, 96, 100, 36), "复位镜头", app.reset_view)
