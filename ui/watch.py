import pygame as pg

from game.roles import CREW
from ui.archive import Archive
from ui.graphics import (
    BG,
    BLUE,
    BORDER,
    DIM,
    ICE,
    NAVY,
    RED,
    VIOLET,
    WHITE,
    YELLOW,
    W,
    box,
    clock,
    lines,
    portrait,
    radar,
    shade,
    tag,
    txt,
    wallpaper,
)
from ui.scene import VIEW, scene

SIGNALS = {
    "PlayerKilled": RED,
    "BodyReported": YELLOW,
    "MeetingStarted": YELLOW,
    "AgentError": RED,
    "TaskCompleted": ICE,
    "PlayerEjected": RED,
    "PlayerMoved": DIM,
    "VotesRevealed": VIOLET,
    "GameStarted": ICE,
    "PlayerSpoke": BLUE,
    "GameEnded": ICE,
    "TaskStarted": BLUE,
    "ReturnToDeck": ICE,
    "NoEjection": DIM,
}
PHASES = {"PLAYING": "自由行动", "MEETING": "会议讨论", "VOTING": "独立投票", "EJECTION": "投票结果"}


class Watch(Archive):
    def reset_view(self):
        self.pan = pg.Vector2()
        self.zoom = 1.0

    def on_map(self):
        return (
            self.page == "watch"
            and self.session.world.phase == "PLAYING"
            and VIEW.collidepoint(self.mouse)
        )

    def select(self, name):
        self.selected = name
        self.log = False
        self.scroll = 0

    def deselect(self):
        self.selected = None
        self.log = self.local = False
        self.scroll = 0

    def logs(self):
        self.deselect()
        self.log = True

    def pause_game(self):
        self.session.pause(not self.session.world.paused)
        self.session.alert = ""

    def speed(self):
        self.rate = next((v for v in (0.25, 0.5, 1.0, 1.5, 2.0, 4.0, 8.0) if v > self.rate), 0.25)

    def toggle_local(self):
        self.local = not self.local

    def watch(self):
        s = self.s
        session = self.session
        w = session.world
        s.fill(BG)
        if w.phase == "PLAYING":
            scene(self)
            self.feed()
        else:
            self.council()
        self.sidebar()
        box(s, (0, 0, W, 73), NAVY, None, 0)
        radar(s, 37, 37, 15)
        txt(s, self.deck.name, 70, 36, 21, WHITE, True, maxw=105)
        tag(
            s,
            "会议讨论" if w.speaking else PHASES.get(w.phase, "结算"),
            182,
            37,
            ICE if w.phase == "PLAYING" else YELLOW,
        )
        txt(s, clock(w.time), 304, 37, 27, WHITE, latin=True)
        players = [p for p in w.alive() if p.role.faction == CREW]
        done = sum(p.done for p in players)
        total = sum(len(p.tasks) + p.done for p in players)
        txt(s, f"任务  {done} / {total}", 413, 37, 16, DIM, True)
        box(s, (535, 33, 135, 8), BORDER, None, 4)
        box(s, (535, 33, round(135 * done / max(total, 1)), 8), ICE, None, 4)
        real = len(session.keys)
        txt(
            s,
            f"模型请求 {session.calls}" if real else "Mock 离线演示",
            713,
            37,
            15,
            YELLOW if real else DIM,
        )
        self.button(
            (888, 15, 122, 43),
            "继续" if w.paused else "暂停",
            self.pause_game,
            "hot" if w.paused else "on",
        )
        self.button((1022, 15, 96, 43), f"{self.rate:g} ×", self.speed)
        self.button((1131, 15, 129, 43), "重新开始", self.launch)
        self.button((1273, 15, 139, 43), "终止对局", session.end, "red")
        if w.paused:
            box(s, (114, 370, 792, 75), BG, YELLOW)
            txt(
                s,
                session.alert or "航行已暂停   /   按空格继续",
                510,
                407,
                20,
                YELLOW,
                True,
                "center",
                760,
            )

    def sidebar(self):
        s = self.s
        session = self.session
        w = session.world
        box(s, (1020, 85, 406, 710), NAVY, BORDER, 18)
        if self.selected:
            self.detail(w.people[self.selected])
            return
        if self.log:
            txt(s, "实时记录", 1040, 120, 21, WHITE, True)
            self.button((1310, 103, 98, 36), "成员", self.deselect)
            self.event_list(w.events, pg.Rect(1036, 158, 374, 618), False, True)
            return
        txt(s, f"成员    {len(w.alive())} / {len(w.people)}", 1042, 120, 20, WHITE, True)
        self.button((1294, 102, 111, 37), "事件记录", self.logs)
        area = pg.Rect(1028, 151, 390, 637)
        s.set_clip(area)
        self.max_scroll = max(0, len(w.people) * 79 - area.h)
        for i, p in enumerate(w.people.values()):
            a = session.agents[p.name]
            y = 154 + i * 79 - self.scroll
            r = (1032, y, 382, 74)
            hover = self.hit(r, lambda name=p.name: self.select(name))
            box(s, r, "#243858" if hover else "#142440", BLUE if hover else None, 11)
            portrait(s, a.spec["avatar"], 1068, y + 36, 55, dead=not p.alive, avatar=True)
            txt(s, p.name, 1106, y + 18, 17, WHITE if p.alive else DIM, True, maxw=176)
            role = p.role.name
            txt(
                s,
                role if p.alive else role + " · 出局",
                1396,
                y + 18,
                15,
                RED if role == "狼人" else ICE,
                True,
                "midright",
            )
            status = self.action(p)
            txt(s, status, 1106, y + 42, 14, WHITE if p.alive else DIM, maxw=288)
            txt(
                s,
                ("Mock" if a.spec["provider"] == "Mock" else a.spec["model"]) + "   /   " + a.state,
                1106,
                y + 61,
                13,
                YELLOW if p.name in session.pending else DIM,
                maxw=285,
            )
        s.set_clip(None)

    def action(self, p):
        w = self.session.world
        if not p.alive:
            return "已出局"
        if w.phase == "PLAYING":
            return self.deck.room(p.pos) + "    ·    " + ("前往 " if p.path else "") + p.goal
        if w.phase == "MEETING" or w.speaking:
            return "正在发言" if p.name == w.speaking else "聆听"
        return ("已封票" if p.name in w.ballots else "投票中") if w.phase == "VOTING" else "查阅票型"

    def detail(self, p):
        s = self.s
        a = self.session.agents[p.name]
        w = self.session.world
        portrait(s, a.spec["avatar"], 1073, 140, 75, dead=not p.alive, avatar=True)
        txt(s, p.name, 1124, 124, 20, WHITE, True, maxw=160)
        txt(s, p.role.name + "   /   " + a.spec["provider"], 1124, 157, 15, ICE)
        self.button((1312, 104, 92, 40), "返回", self.deselect)
        self.button(
            (1042, 194, 362, 40),
            "回到全局视野" if self.local else "切换个人视野",
            self.toggle_local,
            "on",
        )
        data = w.snapshot(p)
        visible = data.get("nearby", []) + [name + " 遗体" for name in data.get("bodies", [])]
        spec = a.spec
        rows = [
            ("当前行动", self.action(p)),
            ("视野内", "、".join(visible) or "无人"),
            ("任务清单", "、".join(p.tasks) or "无"),
            ("目标", p.role.faction.goal),
            ("怀疑", a.suspect or "暂无"),
            ("简短依据", a.reason or "暂无"),
            ("工具结果", a.last or "暂无"),
            ("模型", spec["model"] + " · " + a.state),
            (
                "调用统计",
                f"{a.calls} 次 / 输入 {a.inp} / 输出 {a.out} / 均值 {a.ms // max(1, a.responses)} ms",
            ),
            ("人格", spec["persona"] + " " + (spec["prompt"] if spec["persona"] != "原生" else "")),
            ("参数", f"温度 {spec['temperature']}   上下文 {spec['context']}   间隔 {spec['period']} s"),
            ("视野与冷却", f"视野 {w.rules['vision']}   紧急按钮 {p.buttons}   冷却 {p.cooldown:.1f}s"),
            ("输出与超时", f"最多 {spec['output']} tokens   超时 {spec['timeout']}s"),
            ("历史摘要", "  ".join(a.past) or "暂无"),
        ]
        rows.extend(
            ("私有记忆" if i == 0 else "", line) for i, (_, line) in enumerate(reversed(a.memory))
        )
        area = pg.Rect(1038, 250, 373, 521)
        s.set_clip(area)
        y = 251 - self.scroll
        for title, content in rows:
            if title:
                txt(s, title, 1043, y + 12, 14, ICE, True)
                y += 25
            for line in lines(content, 348, 16):
                if 224 <= y <= 780:
                    txt(s, line, 1043, y + 11, 16, WHITE)
                y += 24
            y += 9
        s.set_clip(None)
        self.max_scroll = max(0, y + self.scroll - area.bottom)
        self.scrollbar(area)

    def feed(self):
        s = self.s
        box(s, (16, 745, 985, 50), NAVY, BORDER, 12)
        txt(s, "实时动态", 34, 769, 16, ICE, True)
        events = self.session.world.events
        if self.local and self.selected:
            events = [e for e in events if self.selected in e["audience"]]
        e = next((e for e in reversed(events) if e["type"] in SIGNALS), None)
        if e:
            txt(s, clock(e["time"]) + "   " + e["text"], 133, 770, 16, SIGNALS[e["type"]], maxw=573)
        txt(s, "滚轮缩放   /   拖动地图   /   点击成员", 983, 770, 14, DIM, anchor="midright")

    def council(self):
        s = self.s
        w = self.session.world
        area = pg.Rect(0, 73, 1014, 737)
        s.set_clip(area)
        image = wallpaper("council.png")
        s.blit(image, (-214, 0))
        s.blit(shade(1014, 737, BG, 82), (0, 73))
        box(s, (25, 90, 966, 95), BG, BORDER, 16)
        width = 963 / len(w.people)
        for i, p in enumerate(w.people.values()):
            x = int(26 + (i + 0.5) * width)
            if w.speaking == p.name:
                pg.draw.circle(s, ICE, (x, 125), 34)
            portrait(
                s, self.session.agents[p.name].spec["avatar"], x, 124, 61, dead=not p.alive, avatar=True
            )
            txt(
                s,
                p.name if p.alive else p.name + " ×",
                x,
                166,
                14,
                WHITE if p.alive else RED,
                True,
                "center",
                width - 6,
            )
            self.hit((x - 32, 94, 64, 90), lambda name=p.name: self.select(name))
        box(s, (30, 200, 951, 54), NAVY, BORDER)
        txt(s, w.report, 50, 227, 20, YELLOW, True, maxw=600)
        txt(s, f"第 {w.meeting} 次会议     /     第 {w.round} 轮", 956, 227, 17, WHITE, True, "midright")
        if w.phase == "EJECTION":
            box(s, (81, 298, 851, 441), BG, BORDER, 24)
            txt(s, w.outcome, 505, 354, 32, YELLOW, True, "center", 798)
            for i, (name, target) in enumerate(w.ballots.items()):
                x, y = 126 + (i % 2) * 403, 428 + i // 2 * 51
                portrait(s, self.session.agents[name].spec["avatar"], x, y, 42, avatar=True)
                txt(s, name + "   →   " + target, x + 38, y, 18, WHITE, True, maxw=340)
        else:
            latest = next(
                (e for e in reversed(w.events) if e["type"] in ("PlayerSpoke", "MeetingStarted")), None
            )
            talking = w.delay and w.last_speaker and latest and latest["type"] == "PlayerSpoke"
            name = w.speaking
            if name:
                portrait(s, self.session.agents[name].spec["skin"], 229, 756, 455)
            panel = shade(541, 292, BG, 218)
            s.blit(panel, (440, 283))
            txt(s, "公开频道", 463, 310, 16, ICE, True)
            previous = w.transcript[:-1] if talking else w.transcript
            yy = 548
            for line in reversed(previous[-4:]):
                chunks = lines(line, 480, 16)
                yy -= len(chunks) * 23 + 12
                if yy < 315:
                    break
                for i, line in enumerate(chunks):
                    txt(s, line, 463, yy + 14 + i * 23, 16, WHITE)
            box(s, (29, 591, 952, 193), BG, BORDER, 20)
            if name:
                txt(s, name, 55, 624, 24, ICE, True)
                msg = latest["text"].split("  ", 1)[-1] if talking else "正在组织发言…"
            else:
                txt(s, "密封投票", 55, 625, 24, ICE, True)
                msg = f"已收到 {len(w.ballots)} / {len(w.alive())} 张选票。全部封票后统一公开。"
            for i, line in enumerate(lines(msg, 885, 21)[:4]):
                txt(s, line, 55, 662 + i * 30, 21, WHITE)
        s.set_clip(None)
