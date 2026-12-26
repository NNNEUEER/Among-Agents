import pygame as pg

from ui.graphics import (
    BLUE,
    BORDER,
    DIM,
    ICE,
    NAVY,
    PANEL,
    RED,
    WHITE,
    box,
    clock,
    lines,
    portrait,
    tag,
    txt,
)


class Archive:
    def scrollbar(self, area):
        if self.max_scroll:
            h = max(20, int(area.h**2 / (area.h + self.max_scroll)))
            y = area.y + int((area.h - h) * self.scroll / self.max_scroll)
            box(self.s, (area.right - 4, y, 4, h), BLUE, None, 2)

    def event_list(self, events, area, all_events=False, newest=False):
        from ui.watch import SIGNALS

        s = self.s
        s.set_clip(area)
        y = area.y - self.scroll
        for event in reversed(events) if newest else events:
            kind = event["type"]
            if not all_events and kind not in SIGNALS:
                continue
            col = SIGNALS.get(kind, DIM)
            text = event["text"]
            if all_events:
                text = kind + "    " + text
            parts = lines(text, area.w - 112, 16)
            if y + len(parts) * 26 > area.y:
                txt(s, clock(event["time"]), area.x + 8, y + 14, 17, DIM, latin=True)
                pg.draw.circle(s, col, (area.x + 71, y + 14), 4)
                for i, line in enumerate(parts):
                    txt(s, line, area.x + 88, y + 14 + i * 26, 16, col)
            y += len(parts) * 26 + 14
        s.set_clip(None)
        self.max_scroll = max(0, y + self.scroll - area.bottom)
        self.scrollbar(area)

    def records_page(self):
        s = self.s
        self.nav("航行记录", "对局存于本机   /   选择一场查看结算和事件")
        area = pg.Rect(48, 145, 1345, 620)
        if not self.records:
            txt(s, "尚未记录航行", 720, 400, 28, DIM, True, "center")
        s.set_clip(area)
        for i, (key, date, record) in enumerate(self.records):
            y = area.y + i * 94 - self.scroll
            if y > area.bottom or y + 86 < area.top:
                continue
            r = (49, y, 1323, 82)
            active = self.hit(r, lambda k=key, rec=record: self.show_result(k, rec, "records_page"))
            box(s, r, PANEL if active else NAVY, ICE if active else BORDER)
            txt(s, date, 80, y + 40, 21, WHITE, latin=True)
            txt(s, key[:8], 342, y + 40, 17, DIM, latin=True)
            if record:
                winner = record["winner"]
                tag(s, winner, 486, y + 40, RED if winner == "狼人" else ICE, 17)
                txt(s, record["reason"], 625, y + 40, 18, WHITE)
                txt(s, clock(record["duration"]), 955, y + 40, 18, DIM)
                txt(s, f"{len(record['rows'])} 人  /  {record['calls']} 次请求", 1080, y + 40, 17, DIM)
            else:
                txt(s, "未完成    /    查看保存的事件", 482, y + 40, 18, DIM)
            txt(s, "›", 1320, y + 40, 27, ICE)
        s.set_clip(None)
        self.max_scroll = max(0, len(self.records) * 94 - area.h)
        self.scrollbar(area)

    def show_tab(self, k):
        self.tab = k
        self.scroll = 0

    def settlement(self):
        s = self.s
        rec = self.result
        title = rec["winner"] + "胜利" if rec and rec["winner"] != "中止" else "航行中止"
        sub = (
            f"{rec['deck']}   /   {clock(rec['duration'])}   /   {rec['reason']}   /   模型请求 {rec['calls']} 次"
            if rec
            else "未完成对局"
        )
        self.nav(title, sub, self.source)
        self.button((1227, 31, 165, 53), "回到主菜单", lambda: self.go("home"), "hot")
        if self.source == "lobby":
            self.button((1041, 31, 164, 53), "再来一局", self.launch)
        for i, t in enumerate(["统计", "投票", "关键事件", "所有事件"]):
            self.button(
                (48 + i * 166, 132, 152, 43),
                t,
                lambda k=t: self.show_tab(k),
                "on" if self.tab == t else "",
            )
        area = pg.Rect(50, 201, 1343, 576)
        if self.tab.endswith("事件") or not rec:
            return self.event_list(self.timeline, area, not rec or self.tab == "所有事件")
        if self.tab == "投票":
            if not rec["votes"]:
                txt(s, "本局没有公开票型", 720, 421, 23, DIM, anchor="center")
            s.set_clip(area)
            y = area.y - self.scroll
            for i, votes in enumerate(rec["votes"]):
                txt(s, f"第 {i + 1} 次会议", 64, y + 18, 21, ICE, True)
                y += 54
                for j, (name, target) in enumerate(votes.items()):
                    x = 65 + j % 3 * 438
                    box(s, (x, y + j // 3 * 61, 404, 53), NAVY, BORDER)
                    txt(s, name + "    →    " + target, x + 16, y + j // 3 * 61 + 26, 17, WHITE, maxw=376)
                y += ((len(votes) + 2) // 3) * 61 + 24
            s.set_clip(None)
        else:
            headings = [
                "成员",
                "职业",
                "模型",
                "状态",
                "击杀",
                "任务",
                "调用",
                "输入",
                "输出",
                "平均 ms",
                "错误",
            ]
            anchors = [115, 276, 365, 604, 703, 784, 865, 961, 1076, 1194, 1320]
            for x, label in zip(anchors, headings):
                txt(s, label, x, 219, 16, DIM, True)
            area.y += 42
            area.h -= 42
            s.set_clip(area)
            y = area.y - self.scroll
            for row in rec["rows"]:
                box(s, (50, y, 1327, 59), NAVY, BORDER, 11)
                portrait(s, row["avatar"], 83, y + 29, 48, avatar=True)
                values = [
                    row["name"],
                    row["role"],
                    row["model"],
                    "生还" if row["alive"] else "出局",
                    *[row[k] for k in ("kills", "done", "calls", "inp", "out", "ms", "errors")],
                ]
                for i, (x, value) in enumerate(zip(anchors, values)):
                    color = RED if value in ("狼人", "出局") else ICE if value == "平民" else WHITE
                    txt(s, value, x, y + 29, 17, color, i < 2, maxw=(anchors + [1385])[i + 1] - x - 8)
                y += 65
            s.set_clip(None)
        self.max_scroll = max(0, y + self.scroll - area.bottom)
        self.scrollbar(area)
