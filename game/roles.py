"""Roles are compositions, independent from avatars and model providers."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Faction:
    id: str
    goal: str


CREW = Faction("平民", "完成有效任务或放逐全部狼人")
WOLF = Faction("狼人", "隐藏身份，与队友合作，令存活狼人数不小于平民数")


class Ability:
    name = ""
    phase = "PLAYING"

    def targets(self, world, p):
        return [""]

    def execute(self, world, p, target):
        raise NotImplementedError


class Move(Ability):
    name = "move_to"

    def targets(self, w, p):
        return list(w.deck.rooms) + ["会议台"] + [q.name for q in w.nearby(p)]

    def execute(self, w, p, target):
        if target == "会议台":
            dest = w.deck.console
        elif target in w.deck.rooms:
            dest = w.deck.tasks.get(target, {}).get("at", w.deck.rooms[target]["center"])
        else:
            dest = w.people[target].pos
        path = w.deck.route(p.pos, dest)
        if not path:
            raise ValueError("无可行路径")
        p.path, p.goal = path, target
        w.emit("PlayerMoved", f"{p.name} 前往 {target}", p, data={"path": path})


class Task(Ability):
    name = "complete_task"

    def targets(self, w, p):
        return [n for n in p.tasks if w.reaches(p, w.deck.tasks[n]["at"], w.deck.radius)]

    def execute(self, w, p, target):
        spec = w.deck.tasks[target]
        p.busy, p.goal, p.remaining = target, spec["name"], spec["seconds"]
        p.path.clear()
        w.emit("TaskStarted", f"{p.name} 操作 {spec['name']}", p, "local")


class Kill(Ability):
    name = "kill"

    def targets(self, w, p):
        if p.cooldown > 0:
            return []
        return [
            q.name
            for q in w.nearby(p)
            if q.role.faction != p.role.faction and w.reaches(p, q.pos, w.rules["reach"])
        ]

    def execute(self, w, p, target):
        victim = w.people[target]
        victim.die()
        w.bodies[target] = victim.pos
        p.cooldown = w.rules["cooldown"]
        p.kills += 1
        w.emit("PlayerKilled", f"{p.name} 在{w.deck.room(victim.pos)}击倒了 {target}", p, "local", victim)
        w.check_win()


class Report(Ability):
    name = "report_body"

    def targets(self, w, p):
        return [n for n, pos in w.bodies.items() if w.visible(p, pos)]

    def execute(self, w, p, target):
        w.emit(
            "BodyReported",
            f"{p.name} 在{w.deck.room(w.bodies[target])}报告了 {target} 的遗体",
            p,
            "public",
            w.people[target],
        )
        w.meet(p, target)


class Emergency(Ability):
    name = "call_meeting"

    def targets(self, w, p):
        return [""] if p.buttons and w.reaches(p, w.deck.console, w.deck.radius) else []

    def execute(self, w, p, target):
        p.buttons -= 1
        w.meet(p, "")


class Speak(Ability):
    name, phase = "speak", "MEETING"

    def targets(self, w, p):
        return ["<发言>"] if w.speaker == p.name else []

    def execute(self, w, p, target):
        w.speech(p, target)


class Vote(Ability):
    name, phase = "vote", "VOTING"

    def targets(self, w, p):
        return [q.name for q in w.alive()] if p.name not in w.ballots else []

    def execute(self, w, p, target):
        w.ballot(p, target)


class Skip(Vote):
    name = "skip_vote"

    def targets(self, w, p):
        return [""] if p.name not in w.ballots else []


class Wait(Ability):
    name = "wait"

    def execute(self, w, p, target):
        if not p.path:
            p.goal = "留意周围"


class Observe(Wait):
    name = "observe_surroundings"


class Tasks(Wait):
    name = "get_available_tasks"


class Role:
    name = ""
    faction = None
    components = (Move, Observe, Tasks, Task, Report, Emergency, Speak, Vote, Skip, Wait)

    def __init__(self):
        self.abilities = {kind.name: kind() for kind in self.components}


class Crewmate(Role):
    name, faction = "平民", CREW


class Impostor(Role):
    name, faction = "狼人", WOLF
    components = Role.components + (Kill,)


ROLES = {r.name: r for r in (Crewmate, Impostor)}


class WinCondition:
    def evaluate(self, w):
        raise NotImplementedError


class Population(WinCondition):
    def evaluate(self, w):
        counts = [p.role.faction for p in w.alive()]
        if WOLF not in counts:
            return CREW.id, "全部狼人出局"
        if counts.count(WOLF) >= counts.count(CREW):
            return WOLF.id, "存活狼人达到或超过平民人数"


class Duties(WinCondition):
    def evaluate(self, w):
        if all(not p.tasks for p in w.alive() if p.role.faction == CREW):
            return CREW.id, "存活平民完成全部任务"


CONDITIONS = (Population(), Duties())
