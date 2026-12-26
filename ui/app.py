import json
import math
from array import array

import pygame as pg

from agent.models import Worker
from agent.vault import Vault
from game.config import MAPS, default, save, validate
from game.deck import Deck
from game.history import History
from game.session import Session
from ui.graphics import BG, H, W, sprite
from ui.lobby import Lobby
from ui.watch import Watch
from ui.widgets import Controls


class App(Controls, Lobby, Watch):
    def __init__(self, folder, testing=False):
        super().__init__()
        self.folder = folder
        folder.mkdir(exist_ok=True, parents=True)
        self.testing = testing
        self.options = dict(fullscreen=False, names=True, markers=True, sound=True, slot="A")
        self.option_file = folder / "preferences.json"
        if self.option_file.exists():
            try:
                self.options.update(json.loads(self.option_file.read_text("utf8")))
            except (ValueError, TypeError):
                pass
        self.decks = {k: Deck(v) for k, v in MAPS.items()}
        self.cfg = default()
        self.deck = self.decks["orbit"]
        if (folder / "last.json").exists() and not testing:
            try:
                self.read_cfg(folder / "last.json")
            except (KeyError, ValueError, TypeError, AttributeError, OSError):
                self.notify("上次配置有误，已载入离线演示")
        pg.display.init()
        pg.font.init()
        pg.display.set_caption("Among Agents   /   星环号")
        self.s = pg.Surface((W, H))
        self.set_window()
        pg.display.set_icon(sprite("DeepSeek", "front", 64, True))
        self.audio = {}
        try:
            pg.mixer.init(22050, -16, 1, 512)
            for name, duration, freq in [
                ("click", 0.07, 740),
                ("meeting", 0.48, 310),
                ("end", 0.42, 552),
            ]:
                samples = array(
                    "h",
                    (
                        int(
                            2300
                            * math.sin(i * freq * 0.000285 * (1 - i * 0.000017))
                            * (1 - i / (22050 * duration)) ** 2
                        )
                        for i in range(int(22050 * duration))
                    ),
                )
                self.audio[name] = pg.mixer.Sound(buffer=samples)
        except pg.error:
            pass
        self.worker = Worker()
        self.vault = Vault(folder / "keys")
        self.store = History(folder)
        self.running = True
        self.now = 0
        self.session = self.probe = None
        self.secret = {}
        self.go("home")

    def set_window(self):
        if self.options["fullscreen"] and not self.testing:
            self.win = pg.display.set_mode((0, 0), pg.FULLSCREEN)
        else:
            x, y = pg.display.get_desktop_sizes()[0]
            factor = min(1, (x - 32) / W, (y - 100) / H)
            self.win = pg.display.set_mode((int(W * factor), int(H * factor)), pg.RESIZABLE)
        self.resize()

    def resize(self):
        x, y = self.win.get_size()
        self.scale = min(x / W, y / H)
        self.offset = ((x - int(W * self.scale)) // 2, (y - int(H * self.scale)) // 2)

    def play(self, name):
        if self.options["sound"] and name in self.audio:
            self.audio[name].play()

    def toggle(self, key):
        self.options[key] = not self.options[key]
        if key == "fullscreen":
            self.set_window()
        self.write_options()

    def write_options(self):
        self.option_file.write_text(json.dumps(self.options), "utf8")

    def go(self, page):
        self.blur(False)
        if page != "member":
            self.secret = {}
        self.page = page
        self.drag = None
        self.scroll = 0
        self.max_scroll = 0
        self.hits = []

    def read_cfg(self, path):
        cfg = json.loads(path.read_text("utf-8-sig"))
        deck = self.decks[cfg["rules"]["deck"]]
        validate(cfg, deck)
        self.cfg, self.deck = cfg, deck

    def slot(self):
        return self.folder / ("preset-" + self.options["slot"] + ".json")

    def load_slot(self):
        if self.slot().exists():
            self.read_cfg(self.slot())
            self.notify("已加载预设 " + self.options["slot"])
        else:
            self.notify("此预设尚未保存")

    def persist(self):
        save(self.slot(), self.cfg, self.deck)
        save(self.folder / "last.json", self.cfg, self.deck)
        self.write_options()
        self.notify("已保存到预设 " + self.options["slot"])

    def launch(self):
        validate(self.cfg, self.deck)
        if self.session and not self.session.finished:
            self.session.end("重新启动")
        self.session = Session(self.cfg, self.deck, self.worker, self.vault, self.store)
        save(self.folder / "last.json", self.cfg, self.deck)
        self.rate = self.cfg["rules"]["rate"]
        self.selected = None
        self.local = False
        self.log = False
        self.zoom = 1.0
        self.pan = pg.Vector2()
        self.acc = 0
        self.tip = ""
        self.go("watch")

    def history(self):
        self.records = self.store.recent()
        self.go("records_page")

    def show_result(self, key, summary, source):
        self.result = summary
        self.timeline = self.store.events(key)
        self.source = source
        self.tab = "统计"
        self.go("settlement")

    def update(self, dt):
        self.now += dt
        if self.probe and self.probe.done():
            ans = self.probe.result()
            self.probe = None
            self.notify(ans.error or f"连接正常 · {ans.latency} ms")
        if self.page != "watch":
            return
        session = self.session
        w = session.world
        if w.paused:
            return
        self.acc += min(0.18, dt) * self.rate
        old = w.phase
        while self.acc >= 1 / 30 and not session.finished and not w.paused:
            session.step(1 / 30)
            self.acc -= 1 / 30
        if old != w.phase:
            self.scroll = 0
            self.drag = None
            if w.phase == "MEETING":
                self.play("meeting")
        if session.finished:
            self.play("end")
            self.show_result(w.id, session.summary(), "lobby")

    def escape(self):
        if self.page == "watch":
            if self.selected or self.log:
                self.deselect()
            else:
                self.pause_game()
        elif self.page == "member":
            self.go("lobby")
        elif self.page == "settlement":
            self.go(self.source)
        else:
            self.go("home")

    def event(self, e):
        if e.type == pg.QUIT:
            self.quit()
        elif e.type == pg.WINDOWSIZECHANGED:
            self.resize()
        elif self.focus and e.type in (pg.KEYDOWN, pg.TEXTINPUT, pg.TEXTEDITING):
            self.edit(e)
        elif e.type == pg.KEYDOWN:
            if e.key == pg.K_ESCAPE:
                self.escape()
            elif e.key == pg.K_F11:
                self.toggle("fullscreen")
            elif self.page == "watch" and e.key == pg.K_SPACE:
                self.pause_game()
        if e.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.mouse = tuple(int((a - b) / self.scale) for a, b in zip(e.pos, self.offset))
        if e.type == pg.MOUSEBUTTONDOWN and e.button == 1:
            self.blur()
            for r, callback in reversed(self.hits):
                if r.collidepoint(self.mouse):
                    self.play("click")
                    callback()
                    break
            else:
                if self.on_map():
                    self.drag = self.mouse
        if e.type == pg.MOUSEBUTTONUP:
            self.drag = None
        if e.type == pg.MOUSEMOTION and self.drag:
            self.pan += pg.Vector2(self.mouse) - self.drag
            self.drag = self.mouse
        if e.type == pg.MOUSEWHEEL:
            if self.on_map():
                self.zoom = max(1.0, min(2.8, round(self.zoom + e.y * 0.15, 2)))
            else:
                self.scroll = max(0, min(self.max_scroll, self.scroll - e.y * 66))

    def render(self):
        self.hits = []
        getattr(self, self.page)()
        self.footer()

    def present(self):
        self.win.fill(BG)
        size = (round(W * self.scale), round(H * self.scale))
        self.win.blit(self.s if size == (W, H) else pg.transform.smoothscale(self.s, size), self.offset)
        pg.display.flip()

    def run(self):
        clock = pg.time.Clock()
        while self.running:
            dt = clock.tick(60) / 1000
            for e in pg.event.get():
                try:
                    self.event(e)
                except ValueError as exc:
                    self.notify(str(exc))
                except (KeyError, TypeError, OSError, AttributeError, IndexError, OverflowError):
                    self.notify("操作失败，请核对配置格式和文件权限")
            self.update(dt)
            self.render()
            self.present()

    def quit(self):
        self.running = False

    def close(self):
        if self.session and not self.session.finished:
            self.session.end("窗口关闭")
        self.worker.close()
        self.store.close()
        pg.quit()
