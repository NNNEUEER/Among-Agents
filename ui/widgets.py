import pygame as pg

from ui.graphics import (
    BG,
    BLUE,
    BORDER,
    DIM,
    ICE,
    INK,
    NAVY,
    PANEL,
    RED,
    WHITE,
    YELLOW,
    W,
    box,
    font,
    txt,
)


class Controls:
    def __init__(self):
        self.hits = []
        self.focus = None
        self.buffer = ""
        self.preedit = ""
        self.select_all = False
        self.tip = ""
        self.until = 0
        self.mouse = (0, 0)

    def notify(self, message):
        self.tip = message
        self.until = pg.time.get_ticks() + 4500

    def footer(self):
        if self.tip and pg.time.get_ticks() < self.until:
            width = min(W - 80, font(18, True).size(self.tip)[0] + 66)
            box(self.s, ((W - width) // 2, 732, width, 52), "#213e56", ICE, 16)
            txt(self.s, self.tip, 720, 758, 18, WHITE, True, "center", width - 32)

    def hit(self, r, cb):
        r = pg.Rect(r).clip(self.s.get_clip())
        if r.w and r.h:
            self.hits.append((r, cb))
        return r.collidepoint(self.mouse)

    def button(self, r, label, cb, kind="", size=17):
        hover = self.hit(r, cb)
        bg, fg, stroke = {
            "hot": (ICE, INK, None),
            "red": ("#4b213a", RED, "#83415b"),
            "on": ("#214358", ICE, ICE),
            "plain": (None, DIM, None),
            "gold": (YELLOW, INK, None),
        }.get(kind, (PANEL, WHITE, BORDER))
        if hover:
            bg = pg.Color(bg or NAVY).lerp(pg.Color(WHITE), 0.18)
            if kind == "plain":
                fg = WHITE
        if bg:
            box(self.s, r, bg, stroke, 12)
        txt(self.s, label, *pg.Rect(r).center, size, fg, True, "center", r[2] - 12)

    def choose(self, r, label, obj, k, options, onchange=None, display=None):
        x, y, w, h = r
        txt(self.s, label, x, y - 16, 15, DIM)

        def rotate(step):
            obj[k] = options[(options.index(obj[k]) + step) % len(options)]
            if onchange:
                onchange()

        box(self.s, r, BG, BORDER, 10)
        self.button((x, y, 36, h), "‹", lambda: rotate(-1), "plain", 24)
        self.button((x + w - 36, y, 36, h), "›", lambda: rotate(1), "plain", 24)
        txt(self.s, display or obj[k], x + w // 2, y + h // 2, 17, ICE, True, "center", w - 67)
        self.hit((x + 36, y, w - 72, h), lambda: rotate(1))

    def field(self, r, label, obj, k, secret=False, limit=160):
        x, y, w, h = r
        txt(self.s, label, x, y - 16, 15, DIM)

        def activate():
            self.focus = (obj, k, limit)
            self.select_all = True
            self.buffer = str(obj[k])
            pg.key.start_text_input()
            pg.key.set_text_input_rect(pg.Rect(x, y + h, 50, 30))

        on = self.focus and self.focus[0] is obj and self.focus[1] == k
        hover = self.hit(r, activate)
        box(self.s, r, BG, ICE if on else BLUE if hover else BORDER, 10)
        msg = self.buffer if on else str(obj[k])
        if secret:
            msg = "•" * min(len(msg), 30)
        if on:
            msg += self.preedit + "│"
            if self.select_all:
                box(self.s, (x + 7, y + 5, min(w - 14, font(17).size(msg)[0]), h - 10), PANEL, None, 5)
            while len(msg) > 1 and font(17).size(msg)[0] > w - 22:
                msg = msg[1:]
        txt(self.s, msg, x + 12, y + h // 2, 17, WHITE, maxw=w - 21)

    def blur(self, commit=True):
        if self.focus:
            obj, k, _ = self.focus
            if commit:
                try:
                    obj[k] = type(obj[k])(self.buffer.strip())
                except ValueError:
                    self.notify("数字格式有误，已保留原值")
            self.focus = None
            self.preedit = self.buffer = ""
            pg.key.stop_text_input()

    def insert(self, value):
        self.buffer = (
            ("" if self.select_all else self.buffer) + value.replace("\n", " ").replace("\r", "")
        )[: self.focus[2]]
        self.select_all = False
        self.preedit = ""

    def edit(self, e):
        if e.type == pg.TEXTEDITING:
            self.preedit = e.text
        if e.type == pg.TEXTINPUT:
            self.insert(e.text)
        if e.type != pg.KEYDOWN:
            return
        if e.key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_ESCAPE, pg.K_TAB):
            self.blur(e.key != pg.K_ESCAPE)
        elif e.key in (pg.K_BACKSPACE, pg.K_DELETE):
            self.buffer = "" if self.select_all else self.buffer[:-1]
            self.select_all = False
        elif e.mod & pg.KMOD_CTRL and e.key == pg.K_a:
            self.select_all = True
        elif e.mod & pg.KMOD_CTRL and e.key == pg.K_v:
            import win32clipboard as clipboard

            try:
                clipboard.OpenClipboard()
                try:
                    self.insert(clipboard.GetClipboardData(13))
                finally:
                    clipboard.CloseClipboard()
            except Exception:
                self.notify("剪贴板没有可粘贴文本")
