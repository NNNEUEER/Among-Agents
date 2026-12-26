"""Agent scheduler. Pending work holds only a copied projection and a generation stamp."""

from dataclasses import dataclass
from time import monotonic

from agent.brain import Brain, Mock
from agent.models import Answer, parse
from game.config import validate
from game.world import World


@dataclass
class Pending:
    job: object
    epoch: int
    revision: int
    tools: dict
    allowance: int


class Session:
    def __init__(self, cfg, deck, worker=None, vault=None, sink=None):
        validate(cfg, deck)
        self.world = w = World(deck, cfg["rules"], cfg["players"])
        self.worker, self.sink = worker, sink
        self.agents = {}
        self.keys = {}
        for i, s in enumerate(cfg["players"]):
            if s["provider"] == "Mock":
                brain = Mock(s, w.rules["seed"] * 20 + i)
            else:
                brain = Brain(s)
                key = vault.get(s)
                if not key and s["provider"] != "兼容 API":
                    raise ValueError(f"{s['name']} 尚未配置 API Key")
                self.keys[s["name"]] = key
            self.agents[s["name"]] = brain
        self.pending = {}
        self.spent = self.calls = self.cursor = 0
        self.alert = ""
        self.finished = False
        if sink:
            sink.begin(w, cfg)
        self.sync()

    def sync(self):
        w = self.world
        for name, req in list(self.pending.items()):
            p = w.people[name]
            if req.epoch != w.epoch or req.revision != p.revision or not p.alive:
                req.job.cancel()
                self.pending.pop(name)
                self.agents[name].state = "已取消"
                w.emit("RequestCancelled", f"{name} 请求已失效", p)
        new = w.events[self.cursor :]
        for e in new:
            for name in e["audience"]:
                self.agents[name].remember(e)
        self.cursor = len(w.events)
        if self.sink and new:
            self.sink.append(w, new)
        if w.phase == "GAME_OVER" and not self.finished:
            self.finished = True
            self.keys.clear()
            if self.sink:
                self.sink.end(w, self.summary())

    def summary(self):
        w = self.world
        rows = []
        for p in w.people.values():
            a = self.agents[p.name]
            rows.append(
                dict(
                    name=p.name,
                    avatar=a.spec["avatar"],
                    role=p.role.name,
                    alive=p.alive,
                    kills=p.kills,
                    done=p.done,
                    model=a.spec["model"],
                    calls=a.calls,
                    inp=a.inp,
                    out=a.out,
                    ms=round(a.ms / max(1, a.responses)),
                    errors=a.errors,
                )
            )
        return dict(
            winner=w.winner,
            reason=w.reason,
            duration=w.time,
            rows=rows,
            votes=w.results,
            calls=self.calls,
            budget=self.spent,
            deck=w.deck.name,
        )

    def pause(self, value):
        self.world.pause(value)
        self.sync()

    def end(self, reason="导演终止"):
        self.world.finish("中止", reason)
        self.sync()

    def fail(self, p, error, retry=True):
        w = self.world
        a = self.agents[p.name]
        a.state = a.error = error
        a.errors += 1
        a.failures += 1
        w.emit("AgentError", f"{p.name} · {error}", p, "private")
        if not retry or a.failures >= 3:
            self.alert = f"{p.name} · {error}，已暂停。可继续重试或终止对局"
            self.pause(True)
            a.failures = 0
        else:
            a.ready = monotonic() + a.failures * 1.5

    def accept(self, p, obj):
        w = self.world
        a = self.agents[p.name]
        a.reason, a.suspect = obj["reason"], obj["suspect"]
        w.emit("AgentDecision", f"{p.name} · {a.reason}", p, "private")
        result = w.apply(p, obj["tool"], obj["target"])
        a.last = f"{obj['tool']} {obj['target']} · {result}"
        if result != "成功":
            self.fail(p, result)
        else:
            a.failures = 0
            a.error = ""
            a.state = "就绪"
            p.due = w.time + a.spec["period"]
            if obj["tool"] == "kill":
                p.due = w.time + 1.0
        self.sync()

    def collect(self):
        for name in list(self.pending):
            req = self.pending.get(name)
            if not req or not req.job.done():
                continue
            del self.pending[name]
            a = self.agents[name]
            p = self.world.people[name]
            try:
                ans = req.job.result()
            except Exception:
                ans = Answer(error="请求执行异常")
            a.responses += 1
            a.ms += ans.latency
            a.inp += ans.inp
            a.out += ans.out
            if ans.inp + ans.out:
                self.spent += ans.inp + ans.out - req.allowance
            self.world.emit(
                "ModelUsage",
                f"{name} · {ans.latency} ms",
                p,
                data=dict(inp=ans.inp, out=ans.out, ms=ans.latency),
            )
            if ans.error:
                self.fail(p, ans.error, ans.retry)
                continue
            try:
                obj = parse(ans.text, req.tools)
            except (ValueError, TypeError, RecursionError) as exc:
                message = (
                    str(exc)
                    if type(exc) is ValueError and "本轮 tools" in str(exc)
                    else "请按工具列表返回单个合法 JSON 行动"
                )
                self.fail(p, message)
                continue
            self.accept(p, obj)

    def dispatch(self, p, a, view):
        w = self.world
        try:
            system, prompt = a.prompt(view)
        except ValueError:
            self.fail(p, "上下文预算不足", False)
            return
        allowance = len(system.encode()) + len(prompt.encode()) + 96 + a.spec["output"]
        if self.calls >= w.rules["calls"] or self.spent + allowance > w.rules["budget"]:
            if not self.pending:
                self.alert = "本局调用或 Token 预算不足，已停止请求"
                self.end("模型预算已用尽")
            return
        a.calls += 1
        self.calls += 1
        self.spent += allowance
        a.state = "请求中"
        job = self.worker.submit(a.spec, self.keys[p.name], system, prompt)
        self.pending[p.name] = Pending(job, w.epoch, p.revision, view["tools"], allowance)

    def step(self, dt):
        w = self.world
        if w.paused or self.finished:
            return
        w.step(dt)
        self.sync()
        self.collect()
        self.sync()
        if w.paused or w.delay or w.phase not in ("PLAYING", "MEETING", "VOTING"):
            return
        if w.phase == "VOTING" and w.last_speaker:
            w.last_speaker = ""
            w.delay = 1.6
            return
        for p in sorted(w.alive(), key=lambda p: p.due):
            a = self.agents[p.name]
            if p.name in self.pending or p.busy or a.ready > monotonic():
                continue
            if w.phase == "PLAYING" and p.due > w.time:
                continue
            if w.phase == "MEETING" and w.speaker != p.name:
                continue
            if w.phase == "VOTING" and p.name in w.ballots:
                continue
            if not isinstance(a, Mock) and len(self.pending) >= w.rules["concurrency"]:
                continue
            view = w.snapshot(p)
            if not view.get("tools"):
                continue
            if isinstance(a, Mock):
                self.accept(p, a.decide(view))
            else:
                self.dispatch(p, a, view)
            if w.delay or w.paused or w.phase not in ("PLAYING", "VOTING"):
                break
        self.sync()
