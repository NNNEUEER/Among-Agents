import os
from copy import deepcopy
from pathlib import Path

import pygame as pg

from game.config import (
    CAST,
    MAPS,
    MODELS,
    ROLES,
    SKINS,
    TRAITS,
    default,
    member,
    provider,
    save,
    validate,
)
from ui.graphics import (
    BG,
    BLUE,
    BORDER,
    DIM,
    ICE,
    NAVY,
    PANEL,
    RED,
    VIOLET,
    WHITE,
    YELLOW,
    box,
    portrait,
    radar,
    stars,
    tag,
    texture,
    txt,
    wallpaper,
)

RULE_LABELS = {
    "seed": "随机种子",
    "wolves": "狼人数量",
    "speed": "移动速度 · 像素/秒",
    "vision": "视野半径",
    "reach": "击杀距离",
    "cooldown": "击杀冷却 · 秒",
    "tasks": "每人任务数",
    "buttons": "每人紧急会议",
    "rounds": "讨论轮数",
    "concurrency": "并发请求数",
    "calls": "单局调用上限",
    "budget": "单局 Token 预算",
    "rate": "模拟倍速",
}
COLORS = [
    "#82aaff",
    "#c4baff",
    "#a594ff",
    "#ff9863",
    "#88a8ff",
    "#b2bcff",
    "#91a4ca",
    "#ff8baf",
    "#c9dfff",
]


class Lobby:
    def home(self):
        s = self.s
        s.blit(wallpaper("cover.png"), (0, 0))
        stars(s, self.now)
        radar(s, 100, 88, 15)
        txt(s, "ORBITAL  /  01     ·     星 环 号", 133, 88, 16, ICE, True)
        txt(s, "AMONG", 81, 191, 96, WHITE, latin=True)
        txt(s, "AGENTS", 81, 281, 101, ICE, latin=True)
        txt(s, "多 智 能 体   /   太 空 推 理 剧 场", 91, 354, 19, WHITE, True)
        self.button(
            (90, 421, 338, 64), "开始新游戏                       ›", lambda: self.go("lobby"), "hot", 21
        )
        for i, (name, action) in enumerate(
            [
                ("游戏配置", lambda: self.go("rules")),
                ("历史对局", self.history),
                ("全局设置", lambda: self.go("settings")),
                ("退出游戏", self.quit),
            ]
        ):
            x, y = 90 + 173 * (i % 2), 498 + 64 * (i // 2)
            self.button((x, y, 165, 52), name, action)
        txt(s, "V1.0   /   AMONG AGENTS", 90, 753, 16, DIM, latin=True)

    def nav(self, title, sub, back="home"):
        s = self.s
        s.fill(BG)
        stars(s, self.now)
        self.button((45, 34, 48, 46), "‹", lambda: self.go(back), "", 27)
        txt(s, title, 114, 55, 30, WHITE, True)
        txt(s, sub, 115, 91, 14, DIM)
        pg.draw.line(s, BORDER, (45, 116), (1395, 116))
        if self.page in ("rules", "lobby"):
            self.button(
                (956, 36, 126, 46),
                "规则设置" if self.page == "lobby" else "配置成员",
                lambda: self.go("rules" if self.page == "lobby" else "lobby"),
            )
            self.button((1094, 36, 126, 46), "保存预设", self.persist)
            self.button((1232, 36, 163, 46), "启航    ›", self.launch, "hot", 19)

    def lobby(self):
        ps = self.cfg["players"]
        r = self.cfg["rules"]
        self.nav(
            "登舰大厅",
            f"{self.deck.name}   /   {len(ps)} 名成员   /   {r['wolves']} 狼人   /   每人 {r['tasks']} 项任务",
        )
        s = self.s
        total = len(ps)
        rows = 2 if total <= 8 else 3
        for i, p in enumerate(ps):
            h = 288 if rows == 2 else 190
            x, y = 45 + (i % 4) * 341, 136 + (i // 4) * (h + 11)
            color = COLORS[list(CAST).index(p["skin"])] if p["skin"] in CAST else BLUE
            hover = self.hit((x, y, 327, h), lambda n=i: self.open_member(n))
            box(s, (x, y, 327, h), "#1b3457" if hover else NAVY, color if hover else BORDER, 18)
            cx, cy = x + 163, y + (110 if rows == 2 else 65)
            a = 83 if rows == 2 else 49
            pg.draw.circle(s, pg.Color(NAVY).lerp(pg.Color(color), 0.14), (cx, cy), a)
            pg.draw.circle(s, pg.Color(NAVY).lerp(pg.Color(color), 0.38), (cx, cy), a, 1)
            pg.draw.arc(s, color, (cx - a - 6, cy - a - 6, 2 * a + 12, 2 * a + 12), 0.25, 1.5, 2)
            portrait(s, p["skin"], cx, y + h - 76, h - 88)
            txt(s, f"{i + 1:02}", x + 18, y + 28, 20, color, latin=True)
            tag(s, p["role"], x + 247, y + 28, RED if p["role"] == "狼人" else DIM)
            portrait(s, p["avatar"], x + 36, y + h - 40, 47, avatar=True)
            txt(s, p["name"], x + 72, y + h - 54, 20, WHITE, True, maxw=193)
            txt(
                s,
                "离线演示 · Mock" if p["provider"] == "Mock" else p["provider"] + "  /  " + p["model"],
                x + 72,
                y + h - 25,
                15,
                DIM,
                maxw=205,
            )
            txt(s, "›", x + 299, y + h - 42, 29, color)
        self.button((45, 744, 160, 44), "＋ 添加成员", self.add_member)
        self.button((217, 744, 164, 44), "恢复演示阵容", self.defaults)
        n = sum(p["provider"] != "Mock" for p in ps)
        txt(
            s,
            f"真实模型 {n}    /    演示 {total - n}      ·      "
            + ("启航会产生模型请求，可能计费" if n else "点击成员卡片编辑配置"),
            1395,
            766,
            16,
            YELLOW if n else DIM,
            anchor="midright",
        )

    def defaults(self):
        self.cfg = default()
        self.deck = self.decks["orbit"]
        self.notify("已恢复默认演示配置，保存后在下次启动时生效")

    def add_member(self):
        ps = self.cfg["players"]
        if len(ps) >= min(len(self.deck.spawns), 12):
            self.notify("已达地图人数上限")
            return
        p = member(len(ps))
        self.unique(p)
        ps.append(p)
        self.open_member(len(ps) - 1)

    def unique(self, p):
        names = [q["name"] for q in self.cfg["players"]]
        base = p["name"][:9]
        i = 2
        while p["name"] in names:
            p["name"] = base + str(i)
            i += 1

    def open_member(self, i):
        self.idx = i
        self.secret = {"key": ""}
        self.go("member")

    def clone(self):
        ps = self.cfg["players"]
        if len(ps) >= min(12, len(self.deck.spawns)):
            return self.notify("人数已满")
        p = deepcopy(ps[self.idx])
        self.unique(p)
        ps.append(p)
        self.open_member(len(ps) - 1)

    def delete(self):
        if len(self.cfg["players"]) <= 3:
            return self.notify("至少需要三位成员")
        self.cfg["players"].pop(self.idx)
        self.go("lobby")

    def member(self):
        s = self.s
        p = self.cfg["players"][self.idx]
        self.nav(
            "成员档案", f"席位 {self.idx + 1:02}    /    皮肤、头像、职业和驱动模型独立配置", "lobby"
        )
        self.button((752, 37, 215, 44), "全员使用此模型", self.share_model, "on")
        self.button((980, 37, 110, 44), "复制", self.clone)
        self.button((1101, 37, 110, 44), "删除", self.delete, "red")
        self.button((1222, 37, 173, 44), "完成编辑", self.done_member, "hot")
        for x, w in [(45, 338), (398, 520), (933, 462)]:
            box(s, (x, 134, w, 637), NAVY, BORDER, 18)
        pg.draw.circle(s, PANEL, (214, 284), 124)
        portrait(s, p["skin"], 214, 414, 260)
        self.field((68, 454, 292, 44), "名称", p, "name", limit=12)
        self.choose((68, 536, 292, 42), "角色皮肤", p, "skin", list(SKINS))
        self.choose((68, 618, 292, 42), "头像 / 会议", p, "avatar", list(SKINS))
        self.choose((68, 700, 292, 42), "职业分配", p, "role", ["随机", *ROLES])
        txt(s, "模型连接", 424, 168, 21, ICE, True)

        def switch():
            provider(p, p["provider"])
            self.secret = {"key": ""}

        self.choose((423, 227, 470, 42), "服务商", p, "provider", list(MODELS), switch)
        ismock = p["provider"] == "Mock"
        self.field((423, 305, 470, 42), "API Base URL", p, "url", limit=300)
        self.field((423, 383, 470, 42), "Model Name", p, "model")
        has = not ismock and bool(self.vault.get(p))
        self.field(
            (423, 461, 470, 42),
            "API Key  ·  " + ("已读取本机凭据，留空沿用" if has else "仅在本机加密保存"),
            self.secret,
            "key",
            True,
            500,
        )
        for i, (lab, k) in enumerate(
            [
                ("温度  /  -1 省略", "temperature"),
                ("最大输出", "output"),
                ("超时 · 秒", "timeout"),
                ("上下文预算", "context"),
                ("决策间隔 · 秒", "period"),
            ]
        ):
            self.field((423 + i % 3 * 160, 540 + i // 3 * 77, 148, 42), lab, p, k)
        self.button(
            (423, 694, 224, 48), "测试连接" if not self.probe else "测试中…", self.test_model, "on"
        )
        self.button((658, 694, 234, 48), "移除本地密钥", self.clear_key)
        txt(s, "人格与表达", 958, 168, 21, VIOLET, True)
        self.choose((958, 227, 411, 42), "人格模式", p, "persona", ["原生", "同人", "自定义"])
        self.field((958, 305, 411, 44), "人格 Prompt", p, "prompt", limit=800)
        self.button(
            (958, 363, 195, 40),
            "套用皮肤人设",
            lambda: p.update(prompt=CAST.get(p["skin"], ""), persona="同人"),
        )
        txt(s, "原生模式不注入人格", 1170, 382, 15, DIM)
        for i, k in enumerate(TRAITS):
            y = 441 + 46 * i
            txt(s, k, 958, y, 17, DIM)
            self.button((1036, y - 17, 34, 34), "−", lambda k=k: p.update({k: max(0, p[k] - 5)}))
            box(s, (1085, y - 3, 177, 6), BORDER, None, 3)
            box(s, (1085, y - 3, int(p[k] * 1.77), 6), VIOLET, None, 3)
            self.button((1274, y - 17, 34, 34), "＋", lambda k=k: p.update({k: min(100, p[k] + 5)}))
            txt(s, p[k], 1367, y, 18, WHITE, True, "midright")
        txt(s, "点击输入框覆盖原值，支持 Ctrl + V 粘贴。", 958, 726, 15, DIM)
        if not ismock:
            txt(s, "测试与对局将调用所选服务，可能产生费用。", 424, 675, 14, YELLOW)

    def done_member(self):
        p = self.cfg["players"][self.idx]
        if self.secret["key"]:
            self.validate_member(p)
            if p["provider"] == "Mock":
                return self.notify("请先选择真实服务商")
            self.vault.store(p, self.secret["key"])
        self.go("lobby")

    def share_model(self):
        p = self.cfg["players"][self.idx]
        self.validate_member(p)
        fields = ("provider", "url", "model", "temperature", "output", "timeout", "period", "context")
        for q in self.cfg["players"]:
            q.update({k: p[k] for k in fields})
        self.notify("已同步模型参数。密钥不随成员复制，同一官方服务可共用环境变量")

    def clear_key(self):
        self.vault.store(self.cfg["players"][self.idx], "")
        self.secret["key"] = ""
        self.notify("已清除本地保存的 Key。环境变量不受影响")

    def test_model(self):
        if self.probe:
            return
        p = self.cfg["players"][self.idx]
        if p["provider"] == "Mock":
            return self.notify("Mock 仅供离线演示，无需连接")
        self.validate_member(p)
        key = self.secret["key"] or self.vault.get(p)
        if not key and p["provider"] != "兼容 API":
            return self.notify("请填写 API Key")
        self.probe = self.worker.submit(
            dict(p, output=min(256, p["output"])), key, "Reply only in JSON format.", 'Return {"ok":true}'
        )

    def validate_member(self, p):
        cfg = default()
        cfg["players"][0] = dict(p, role="随机")
        for i, q in enumerate(cfg["players"][1:]):
            q["name"] = f"测试{i}号" if p["name"] != f"测试{i}号" else "候补"
        validate(cfg, self.decks["orbit"])

    def rules(self):
        self.nav("游戏配置", "调整下一次航行的规则与模型预算")
        s = self.s
        r = self.cfg["rules"]
        box(s, (45, 140, 514, 620), NAVY, BORDER, 18)
        img = pg.transform.smoothscale(texture(self.deck.folder / self.deck.data["image"]), (472, 315))
        s.blit(img, (66, 162))

        def change():
            self.deck = self.decks[r["deck"]]

        self.choose((70, 529, 464, 43), "航行地图", r, "deck", list(MAPS), change, self.deck.name)
        txt(
            s,
            f"{len(self.cfg['players'])} 名成员   ·   {len(self.deck.rooms)} 个舱室   ·   {len(self.deck.tasks)} 个任务点",
            71,
            604,
            16,
            DIM,
        )
        self.button((70, 626, 220, 44), "导入 JSON", lambda: self.file(True))
        self.button((303, 626, 230, 44), "导出 JSON", lambda: self.file(False))
        self.choose((70, 704, 301, 38), "本机预设", self.options, "slot", ["A", "B", "C", "D"])
        self.button((383, 704, 150, 38), "载入预设", self.load_slot)
        box(s, (578, 140, 817, 620), NAVY, BORDER, 18)
        for i, (key, label) in enumerate(RULE_LABELS.items()):
            self.field((607 + 258 * (i % 3), 202 + 103 * (i // 3), 236, 47), label, r, key)
        self.choose((865, 614, 236, 47), "投票规则", r, "vote", ["相对多数", "过半"])
        txt(s, "最高票并列或弃票领先时无人出局。过半要求得票超过存活人数的一半。", 607, 708, 16, DIM)
        txt(s, "外部请求按实际时间计时。失效请求保留预算，达到上限自动结算。", 607, 735, 15, BLUE)

    def file(self, opening):
        from tkinter import Tk, filedialog

        root = Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        try:
            func = filedialog.askopenfilename if opening else filedialog.asksaveasfilename
            path = func(parent=root, filetypes=[("JSON", "*.json")], defaultextension=".json")
            if path:
                if opening:
                    self.read_cfg(Path(path))
                    self.notify("已导入配置，请确认模型服务地址")
                else:
                    save(Path(path), self.cfg, self.deck)
                    self.notify("已导出配置，不含 API Key")
        finally:
            root.destroy()

    def settings(self):
        self.nav("全局设置", "显示与观战偏好   /   自动保存到当前 Windows 用户")
        box(self.s, (45, 150, 660, 585), NAVY, BORDER)
        for i, (lab, k) in enumerate(
            [
                ("全屏显示", "fullscreen"),
                ("地图角色名", "names"),
                ("任务标记", "markers"),
                ("界面音效", "sound"),
            ]
        ):
            txt(self.s, lab, 86, 220 + i * 95, 21, WHITE, True)
            self.button(
                (526, 195 + i * 95, 132, 50),
                "开启" if self.options[k] else "关闭",
                lambda k=k: self.toggle(k),
                "on" if self.options[k] else "",
            )
        self.button((86, 614, 270, 54), "打开本地数据目录", lambda: os.startfile(self.folder))
        box(self.s, (725, 150, 670, 585), NAVY, BORDER)
        txt(self.s, "观战操作", 769, 218, 25, ICE, True)
        for i, (a, b) in enumerate(
            [
                ("空格", "暂停或恢复"),
                ("滚轮 / 拖动", "缩放与移动地图、滚动列表"),
                ("点击角色", "打开档案与个人视野"),
                ("Esc", "返回、关闭详情或暂停"),
                ("F11", "窗口或全屏"),
            ]
        ):
            txt(self.s, a, 769, 296 + i * 66, 19, WHITE, True)
            txt(self.s, b, 956, 296 + i * 66, 18, DIM)
        txt(self.s, "角色为用户提供的同人设计与原创形象，非官方设定。", 769, 657, 16, DIM)
