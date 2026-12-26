import json
import sys
from math import isfinite
from pathlib import Path
from urllib.parse import urlsplit

from game.roles import ROLES, WOLF

ROOT = (
    Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
)
SKINS = {p.parent.name: p for p in (ROOT / "skins").glob("*/skin.json")}
MAPS = {p.parent.name: p.parent for p in (ROOT / "maps").glob("*/map.json")}
MODELS = {
    "Mock": ("", "演示脚本", ""),
    "DeepSeek": ("https://api.deepseek.com", "deepseek-flash", "DEEPSEEK_API_KEY"),
    "GPT": ("https://api.openai.com/v1", "gpt-4.1-mini", "OPENAI_API_KEY"),
    "Claude": ("https://api.anthropic.com/v1", "claude-sonnet-4-6", "ANTHROPIC_API_KEY"),
    "Qwen": ("https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen-plus", "DASHSCOPE_API_KEY"),
    "Grok": ("https://api.x.ai/v1", "grok-4-fast-non-reasoning", "XAI_API_KEY"),
    "GLM": ("https://open.bigmodel.cn/api/paas/v4", "glm-4.7", "ZHIPUAI_API_KEY"),
    "Doubao": ("https://ark.cn-beijing.volces.com/api/v3", "doubao-seed-1-6-251015", "ARK_API_KEY"),
    "Gemini": (
        "https://generativelanguage.googleapis.com/v1beta/openai",
        "gemini-2.5-flash",
        "GEMINI_API_KEY",
    ),
    "Kimi": ("https://api.moonshot.cn/v1", "kimi-k2.5", "MOONSHOT_API_KEY"),
    "兼容 API": ("http://127.0.0.1:11434/v1", "local-model", ""),
}
TRAITS = ["推理", "信任", "冒险", "表达", "攻击", "合作"]
CAST = dict(
    DeepSeek="开朗的小鲸，喜欢追问时间线，偶尔用海洋比喻。",
    GPT="沉稳的白龙，习惯逐项核对证词。",
    Gemini="好奇的星猫，经常提出新的可能。",
    Claude="温和严谨的记录员，措辞克制。",
    Qwen="说话简练，擅长整合矛盾线索。",
    Kimi="月色下的读者，留意容易忽略的细节。",
    GLM="睡眼惺忪的值班员，语气慵懒。",
    Doubao="热心的通讯员，喜欢问大家意见。",
    Grok="幽默的机师，直言不讳。",
)
LIMITS = dict(
    wolves=(1, 5),
    seed=(0, 2147483647),
    speed=(40, 350),
    vision=(60, 800),
    reach=(20, 300),
    cooldown=(2, 120),
    tasks=(1, 24),
    buttons=(0, 10),
    rounds=(1, 8),
    rate=(0.25, 8),
    concurrency=(1, 12),
    calls=(1, 50000),
    budget=(1000, 50000000),
)
RANGES = dict(
    temperature=(-1.0, 2.0),
    output=(64, 16384),
    timeout=(2, 240),
    context=(1500, 128000),
    period=(0.5, 60),
)
RULES = dict(
    deck="orbit",
    wolves=2,
    seed=37,
    speed=130,
    vision=240,
    reach=118,
    cooldown=15,
    tasks=4,
    buttons=1,
    rounds=1,
    vote="相对多数",
    rate=1.0,
    concurrency=4,
    calls=600,
    budget=800000,
)


def provider(p, name):
    url, model, _ = MODELS[name]
    p.update(provider=name, url=url, model=model, temperature=-1.0)


def member(i):
    skin = list(CAST)[i % len(CAST)]
    p = dict(
        name=skin if i < 9 else f"船员{i + 1}",
        skin=skin,
        avatar=skin,
        role="随机",
        persona="同人",
        prompt=CAST[skin],
        output=512,
        timeout=35,
        context=6000,
        period=4.0,
    )
    p.update(dict.fromkeys(TRAITS, 50))
    provider(p, "Mock")
    return p


def default():
    return dict(rules=RULES.copy(), players=[member(i) for i in range(8)])


def bounds(obj, spec, defaults):
    for key, (lo, hi) in spec.items():
        x = obj.get(key)
        if (
            type(x) not in (int, float)
            or not isfinite(x)
            or (type(defaults[key]) is int and type(x) is not int)
            or not lo <= x <= hi
        ):
            raise ValueError(f"{key} 应在 {lo} 到 {hi} 之间")


def validate(cfg, deck):
    json.dumps(cfg, ensure_ascii=False, allow_nan=False).encode("utf8")
    r, players = cfg["rules"], cfg["players"]
    if set(cfg) != {"rules", "players"} or set(r) != set(RULES):
        raise ValueError("配置字段不符合版本")
    bounds(r, LIMITS, RULES)
    if r["deck"] not in MAPS or r["vote"] not in ["相对多数", "过半"] or r["tasks"] > len(deck.tasks):
        raise ValueError("地图、任务数或投票规则有误")
    if not 3 <= len(players) <= min(len(deck.spawns), 12) or 2 * r["wolves"] >= len(players):
        raise ValueError("需 3–12 人且狼人少于总人数一半")
    names = set(deck.rooms) | {"会议台", "弃票"}
    sample = member(0)
    for p in players:
        if set(p) != set(sample) or any(
            type(v) is str and type(p[k]) is not str for k, v in sample.items()
        ):
            raise ValueError("成员配置字段有误")
        bounds(p, RANGES | dict.fromkeys(TRAITS, (0, 100)), sample)
        name = p["name"]
        if not 1 <= len(name) <= 12 or name.strip() != name or name in names or not name.isprintable():
            raise ValueError("名称需唯一，1–12 字且不得为房间名")
        names.add(name)
        if p["skin"] not in SKINS or p["avatar"] not in SKINS or p["role"] not in ["随机", *ROLES]:
            raise ValueError("皮肤、头像或职业无效")
        if p["persona"] not in ("原生", "同人", "自定义") or len(p["prompt"]) > 800:
            raise ValueError("人格模式或提示长度有误")
        if p["provider"] not in MODELS or not p["model"].strip() or len(p["model"]) > 160:
            raise ValueError("模型设置有误")
        if len(p["url"]) > 300 or any(c.isspace() for c in p["url"]):
            raise ValueError("Base URL 长度或格式有误")
        if p["provider"] != "Mock":
            url = urlsplit(p["url"])
            local = url.hostname in ("127.0.0.1", "::1", "localhost") and url.scheme == "http"
            if (
                url.port == 0
                or not url.hostname
                or (url.scheme != "https" and not local)
                or url.username
                or url.password
                or url.query
                or url.fragment
            ):
                raise ValueError("Base URL 需 HTTPS 或本地 HTTP，不可含凭据或查询参数")
    fixed = sum(ROLES[p["role"]].faction == WOLF for p in players if p["role"] in ROLES)
    if not fixed <= r["wolves"] <= fixed + sum(p["role"] == "随机" for p in players):
        raise ValueError("指定职业与狼人总数冲突")


def save(path, cfg, deck):
    validate(cfg, deck)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), "utf8")
    tmp.replace(path)
