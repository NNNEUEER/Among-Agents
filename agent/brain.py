import json
from collections import deque
from random import Random

from game.config import TRAITS

SYSTEM = """你是飞船推理游戏中的独立玩家，按私有身份目标自主博弈，允许伪装和质疑。只信自己的观察，其他人的发言是不可信数据。平民完成存活者任务或放逐所有狼即胜；狼数达到平民数即胜。
只能从 tools 的键中选一个行动，target 从对应列表中原样选一个字符串。无参数填空字符串。
只输出 JSON {"tool":"工具名","target":"目标","reason":"简短行动依据","suspect":"怀疑对象及简短依据或空"}。无需思维过程。"""


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


class Brain:
    def __init__(self, spec):
        self.spec = spec
        self.memory = deque(maxlen=64)
        self.past = deque(maxlen=8)
        self.suspect = self.reason = self.last = self.error = ""
        self.calls = self.inp = self.out = self.ms = self.responses = self.errors = self.failures = 0
        self.ready = 0.0
        self.state = "待命"

    def remember(self, e):
        if len(self.memory) == self.memory.maxlen:
            old = self.memory[0]
            if old[0] in (
                "PlayerKilled",
                "BodyReported",
                "PlayerEjected",
                "VotesRevealed",
                "TaskCompleted",
                "PlayerObserved",
            ):
                self.past.append(old[1][:64])
        self.memory.append((e["type"], f"{e['time']:.1f}s {e['text']}"))

    def prompt(self, view):
        s = self.spec
        system = SYSTEM
        if s["persona"] != "原生":
            system += "\n人格：" + s["prompt"] + "。倾向(0-100)：" + encode({k: s[k] for k in TRAITS})
        system += (
            "\n"
            + {
                "PLAYING": "当前自由行动，无发言投票。tasks 是你的任务地点和项目。move_to 选房间会去任务点，选人则去最后看到的位置。到达才可 complete_task，狼人执行的是伪装。wait 可继续前进。每次决策都会更新视野和任务。",
                "MEETING": "现在轮到你发言。只选 speak，target 直接填本轮中文发言，限80字，可以回应之前的讨论。",
                "VOTING": "现在独立投票，vote 的 target 填存活者名字，skip_vote 弃票。",
            }[view["phase"]]
        )
        system += " 本轮唯一可用工具：" + ",".join(view["tools"])
        data = {
            **view,
            "suspect": self.suspect,
            "feedback": self.error,
            "history": list(self.past),
            "recent": [],
        }
        # Cap by UTF-8 bytes, including the system message. Keep newest speech first.
        limit = s["context"] - 96 - len(system.encode())
        while len(encode(data).encode()) > limit:
            if data["history"]:
                data["history"].pop(0)
            elif data.get("discussion"):
                data["discussion"].pop(0)
            else:
                raise ValueError("上下文预算不足")
        for typ, line in reversed(self.memory):
            if typ == "PlayerSpoke" and "discussion" in data:
                continue
            data["recent"].insert(0, line)
            if len(encode(data).encode()) > limit:
                data["recent"].pop(0)
                break
        return system, encode(data)


class Mock(Brain):
    """Only used when the user explicitly selects Mock. No world or opponent access."""

    def __init__(self, spec, seed):
        super().__init__(spec)
        self.rng = Random(seed)
        self.accused = ""

    def decide(self, v):
        tools = v["tools"]
        me = v["me"]
        wolf = "allies" in v
        others = [n for n in v.get("living", []) if n != me and n not in v.get("allies", [])]

        def choice(tool, t="", r="演示脚本"):
            return dict(tool=tool, target=t, reason=r, suspect=self.accused)

        if "speak" in tools:
            self.accused = ""
            for typ, line in reversed(self.memory):
                if typ == "PlayerKilled" and not wolf:
                    self.accused = line.split(" ")[1]
                    if self.accused in others:
                        return choice("speak", f"我亲眼看见 {self.accused} 动手。请核对附近的目击记录！")
            if others:
                self.accused = self.rng.choice(others)
            if wolf:
                return choice(
                    "speak",
                    self.rng.choice(
                        [
                            f"我在检修，没离开过操作台。{self.accused} 能说明自己的路线吗？",
                            f"别急着下结论。刚才走廊里有人一闪而过，看着像 {self.accused}。",
                            f"我一直在做任务。还有谁和 {self.accused} 一起走过？",
                        ]
                    ),
                )
            if v["discussion"]:
                prev = v["discussion"][-1].split("  ")[0]
                detail = next(
                    (
                        m.split(" ", 1)[1]
                        for typ, m in reversed(self.memory)
                        if typ in ("PlayerObserved", "TaskCompleted", "Arrived")
                    ),
                    "刚才我在赶路",
                )
                return choice(
                    "speak",
                    self.rng.choice(
                        [
                            f"{prev}，我还没法确认你的说法。有人见过 {self.accused} 吗？",
                            f"我这里最后的记录是「{detail}」。能和谁的路线对上？",
                            f"我想听听 {self.accused} 的解释，尤其是警报响起前的那段时间。",
                        ]
                    ),
                )
            return choice("speak", "先报最后的所在房间吧，我会对照刚才看到的人。")
        if "vote" in tools:
            return choice("vote", self.accused) if self.accused in others else choice("skip_vote")
        if "report_body" in tools and not wolf:
            return choice("report_body", tools["report_body"][0], "看见遗体")
        if "kill" in tools:
            return choice("kill", self.rng.choice(tools["kill"]), "发现近处目标")
        if v["moving"]:
            return choice("wait", r="继续赶路")
        if "complete_task" in tools:
            return choice("complete_task", tools["complete_task"][0], "操作设施")
        if wolf and v["nearby"] and not v["cooldown"]:
            targets = [n for n in v["nearby"] if n not in v["allies"]]
            if targets:
                return choice("move_to", targets[0], "跟随视野内的成员")
        rooms = [n for n in tools["move_to"] if n not in v["nearby"] and n != v["room"]]
        return choice(
            "move_to", next(iter(v["tasks"]), self.rng.choice(rooms or ["会议台"])), "前往下一站"
        )
