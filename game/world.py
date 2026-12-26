from collections import Counter
from dataclasses import dataclass, field
from math import dist
from random import Random
from uuid import uuid4

from game.roles import CONDITIONS, ROLES, WOLF, Speak


@dataclass
class Player:
    name: str
    role: object
    pos: tuple
    tasks: list
    buttons: int
    alive: bool = True
    path: list = field(default_factory=list)
    goal: str = "待命"
    busy: str = ""
    remaining: float = 0
    cooldown: float = 0
    kills: int = 0
    done: int = 0
    facing: str = "front"
    due: float = 0
    seen: set = field(default_factory=set)
    revision: int = 0

    def stop(self):
        self.busy, self.goal, self.remaining = "", "待命", 0.0
        self.path.clear()
        self.facing = "front"
        self.revision += 1

    def die(self):
        self.stop()
        self.alive, self.goal = False, "已出局"


class World:
    """Single writer. Model code only receives copies prepared by snapshot()."""

    def __init__(self, deck, rules, players, conditions=CONDITIONS):
        self.id, self.deck, self.rules = uuid4().hex, deck, rules.copy()
        self.conditions = conditions
        self.phase, self.paused, self.epoch = "LOBBY", False, 0
        self.time = self.travel = self.delay = self.next_scan = 0.0
        self.events, self.people, self.bodies = [], {}, {}
        self.report, self.outcome, self.winner, self.reason = "", "", "", ""
        self.ballots, self.round, self.turn, self.meeting = {}, 0, 0, 0
        self.transcript, self.results = [], []
        self.last_speaker = ""
        self.set_phase("INITIALIZING")
        rng = Random(rules["seed"])
        fixed = [p["role"] for p in players]
        unknown = [i for i, n in enumerate(fixed) if n == "随机"]
        wolves = set(
            rng.sample(
                unknown, rules["wolves"] - sum(ROLES[n].faction == WOLF for n in fixed if n in ROLES)
            )
        )
        for i, spec in enumerate(players):
            name = spec["name"]
            role = ROLES[fixed[i] if i not in unknown else ("狼人" if i in wolves else "平民")]()
            p = Player(
                name, role, deck.spawns[i], rng.sample(list(deck.tasks), rules["tasks"]), rules["buttons"]
            )
            if role.faction == WOLF:
                p.cooldown = min(5.0, rules["cooldown"])
            self.people[name] = p
        self.set_phase("PLAYING")
        self.emit(
            "GameStarted",
            f"{deck.name} 已启航 · {len(players)} 名成员",
            scope="public",
            data={"seed": rules["seed"], "positions": {p.name: p.pos for p in self.alive()}},
        )

    def alive(self):
        return [p for p in self.people.values() if p.alive]

    def reaches(self, p, point, radius):
        return dist(p.pos, point) <= radius and self.deck.clear(p.pos, point)

    def visible(self, p, point):
        return p.alive and self.reaches(p, point, self.rules["vision"])

    def nearby(self, p):
        return [q for q in self.alive() if q != p and self.visible(p, q.pos)]

    def emit(self, kind, text, actor=None, scope="global", other=None, data=None):
        recipients = []
        if scope == "private":
            recipients = [actor.name]
        if scope == "public":
            recipients = [q.name for q in self.alive()]
        if scope == "local":
            for q in self.alive():
                if self.visible(q, actor.pos) and (not other or self.visible(q, other.pos)):
                    recipients.append(q.name)
                    if kind == "PlayerKilled" and q != actor:
                        q.due = self.time
                        q.revision += 1
        self.events.append(
            dict(
                game=self.id,
                seq=len(self.events) + 1,
                time=round(self.time, 3),
                type=kind,
                actor=actor.name if actor else "",
                other=other.name if other else "",
                scope=scope,
                audience=recipients,
                text=text,
                data=data or {},
            )
        )

    def set_phase(self, phase):
        self.phase = phase
        self.epoch += 1
        self.emit("PhaseChanged", phase)

    def pause(self, value):
        if self.phase != "GAME_OVER" and self.paused != value:
            self.paused = value
            self.epoch += 1
            self.emit("Paused", "已暂停" if value else "继续运行")

    def tools(self, p):
        if self.paused or not p.alive or p.busy:
            return {}
        return {
            name: opts
            for name, a in p.role.abilities.items()
            if a.phase == self.phase and (opts := a.targets(self, p))
        }

    def snapshot(self, p):
        if not p.alive:
            return {}
        view = dict(
            me=p.name,
            role=p.role.name,
            goal=p.role.faction.goal,
            phase=self.phase,
            time=round(self.time, 1),
            tools=self.tools(p),
        )
        if p.role.faction == WOLF:
            view["allies"] = [q.name for q in self.people.values() if q.role.faction == WOLF and q != p]
        if self.phase == "PLAYING":
            view.update(
                room=self.deck.room(p.pos),
                nearby=[q.name for q in self.nearby(p)],
                bodies=[k for k, v in self.bodies.items() if self.visible(p, v)],
                tasks={n: self.deck.tasks[n]["name"] for n in p.tasks},
                moving=p.goal if p.path else "",
                buttons=p.buttons,
            )
            if p.role.faction == WOLF:
                view["cooldown"] = round(p.cooldown, 1)
        else:
            view.update(
                living=[q.name for q in self.alive()],
                report=self.report,
                round=self.round,
                discussion=list(self.transcript),
            )
        return view

    def apply(self, p, tool, target=""):
        if not isinstance(tool, str) or not isinstance(target, str):
            return "参数应为字符串"
        self.emit("AgentToolCalled", f"{p.name} › {tool} {target}", p)
        options = self.tools(p).get(tool, [])
        if not options:
            result = "职业、阶段、存活、冷却或距离条件不满足"
        elif isinstance(p.role.abilities[tool], Speak) and not 0 < len(target.strip()) <= 320:
            result = "发言必须为 1–320 个字符"
        elif not isinstance(p.role.abilities[tool], Speak) and target not in options:
            result = "目标不合法或已离开视野"
        else:
            try:
                p.role.abilities[tool].execute(self, p, target)
                result = "成功"
            except ValueError as exc:
                result = str(exc)
        self.emit("AgentToolResult", f"{tool} {target} · {result}", p, "private")
        return result

    def meet(self, p, body):
        self.report = f"{p.name} 报告了 {body} 的遗体" if body else f"{p.name} 召开紧急会议"
        self.meeting += 1
        self.turn, self.round, self.delay = 0, 1, 0.75
        self.ballots, self.transcript, self.bodies = {}, [], {}
        for q in self.alive():
            q.stop()
        self.last_speaker = ""
        self.set_phase("MEETING")
        self.emit("MeetingStarted", self.report, p, "public")

    @property
    def speaker(self):
        return self.alive()[self.turn].name if self.phase == "MEETING" else ""

    @property
    def speaking(self):
        if self.phase in ("MEETING", "VOTING") and self.delay and self.last_speaker:
            return self.last_speaker
        return self.speaker

    def speech(self, p, text):
        line = f"{p.name}  {text}"
        self.last_speaker = p.name
        self.transcript.append(line)
        self.emit("PlayerSpoke", line, p, "public")
        self.delay = min(7.0, 1.6 + len(text) * 0.065)
        self.turn += 1
        if self.turn == len(self.alive()):
            self.turn = 0
            if self.round == self.rules["rounds"]:
                self.set_phase("VOTING")
            else:
                self.round += 1

    def ballot(self, p, target):
        self.ballots[p.name] = target or "弃票"
        self.emit("VoteCast", f"{p.name} 已封票", p)
        if len(self.ballots) != len(self.alive()):
            return
        counts = Counter(self.ballots.values()).most_common()
        winner, votes = counts[0]
        tie = len(counts) > 1 and votes == counts[1][1]
        majority = self.rules["vote"] == "过半" and votes * 2 <= len(self.ballots)
        self.set_phase("EJECTION")
        self.results.append(dict(self.ballots))
        self.emit(
            "VotesRevealed",
            "  ".join(f"{a}→{b}" for a, b in self.ballots.items()),
            scope="public",
            data=dict(self.ballots),
        )
        if tie or majority or winner == "弃票":
            self.outcome = (
                "平票" if tie else "弃票领先" if winner == "弃票" else "未过半"
            ) + " · 无人出局"
            self.emit("NoEjection", self.outcome, scope="public")
        else:
            q = self.people[winner]
            q.die()
            self.outcome = f"{winner} 被放逐 · {votes} 票"
            self.emit("PlayerEjected", self.outcome, q, "public")
        self.delay = 5.0

    def finish(self, winner, reason):
        if self.phase != "GAME_OVER":
            self.winner, self.reason = winner, reason
            self.set_phase("GAME_OVER")
            self.emit("GameEnded", f"{winner} · {reason}", scope="public")

    def check_win(self):
        for rule in self.conditions:
            if result := rule.evaluate(self):
                self.finish(*result)
                break

    def step(self, dt):
        if self.paused or self.phase == "GAME_OVER":
            return
        self.time += dt
        self.delay = max(0.0, self.delay - dt)
        if self.phase == "EJECTION" and not self.delay:
            self.check_win()
            if self.phase != "GAME_OVER":
                for i, p in enumerate(self.alive()):
                    p.pos, p.seen, p.due = self.deck.spawns[i], set(), self.time
                    if p.role.faction == WOLF:
                        p.cooldown = max(4.0, p.cooldown)
                self.emit(
                    "ReturnToDeck", "返回甲板", scope="public", data={p.name: p.pos for p in self.alive()}
                )
                self.set_phase("PLAYING")
            return
        if self.phase != "PLAYING":
            return
        self.travel += dt
        for p in self.alive():
            p.cooldown = max(0.0, p.cooldown - dt)
            if p.busy:
                p.remaining -= dt
                if p.remaining <= 0:
                    p.tasks.remove(p.busy)
                    p.done += 1
                    self.emit(
                        "TaskCompleted",
                        f"{p.name} 完成 {p.goal}",
                        p,
                        "private",
                        data={"simulated": p.role.faction == WOLF},
                    )
                    p.stop()
                    p.due = self.time
                    self.check_win()
                    if self.phase == "GAME_OVER":
                        return
            elif p.path:
                self.move(p, dt)
        if self.time >= self.next_scan:
            self.next_scan = self.time + 0.25
            for p in self.alive():
                current = {q.name for q in self.nearby(p)}
                current.update(n + " 的遗体" for n, pos in self.bodies.items() if self.visible(p, pos))
                if new := current - p.seen:
                    self.emit(
                        "PlayerObserved",
                        self.deck.room(p.pos) + " 遇见 " + "、".join(sorted(new)),
                        p,
                        "private",
                    )
                    p.due = min(p.due, self.time + 0.35)
                p.seen = current

    def move(self, p, dt):
        left = self.rules["speed"] * dt
        while left > 0 and p.path:
            a, b = p.pos, p.path[0]
            d = dist(a, b)
            dx, dy = b[0] - a[0], b[1] - a[1]
            p.facing = (
                ("right" if dx > 0 else "left") if abs(dx) > abs(dy) else ("front" if dy > 0 else "back")
            )
            if left >= d:
                p.pos = p.path.pop(0)
                left -= d
            else:
                p.pos = (a[0] + dx * left / d, a[1] + dy * left / d)
                left = 0
        if not p.path:
            self.emit(
                "Arrived", f"{p.name} 抵达{self.deck.room(p.pos)}", p, "private", data={"pos": p.pos}
            )
            p.stop()
            p.due = self.time
