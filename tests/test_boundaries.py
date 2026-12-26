"""Information boundaries from world to transmitted prompt, including stale work."""

import json
from concurrent.futures import Future

import pytest

from agent.models import Answer
from game.config import MAPS, default, provider, validate
from game.deck import Deck
from game.session import Session


class Offline:
    def __init__(self):
        self.sent = []

    def get(self, s):
        return "separate-secret"

    def submit(self, s, key, system, prompt):
        self.sent.append((s["name"], system, prompt))
        return Future()


def real_fixture(**changes):
    cfg = default()
    cfg["rules"].update(changes)
    for i, p in enumerate(cfg["players"]):
        provider(p, "DeepSeek")
        p["role"] = "狼人" if i < 2 else "平民"
    transport = Offline()
    return Session(cfg, Deck(MAPS["orbit"]), transport, transport), transport


def test_projection_and_sealed_ballots():
    s, transport = real_fixture(concurrency=8)
    w = s.world
    wolf, ally, victim, near, far, *rest = w.alive()
    wolf.pos = victim.pos = near.pos = (280, 204)
    far.pos = (150, 514)
    wolf.cooldown = 0
    assert w.apply(wolf, "kill", victim.name) == "成功"
    s.step(0.05)
    views = {name: json.loads(text) for name, system, text in transport.sent}
    assert victim.name not in views
    assert "击倒了" in str(views[near.name]) and "击倒了" not in str(views[far.name])
    assert "allies" not in views[near.name] and "kill" not in views[near.name]["tools"]
    assert views[wolf.name]["allies"] == [ally.name]
    assert "separate-secret" not in str(transport.sent)
    assert "separate-secret" not in str(w.events)
    old = list(s.pending.values())
    assert w.apply(near, "report_body", victim.name) == "成功"
    s.sync()
    assert not s.pending and all(r.job.cancelled() for r in old)
    for p in w.alive():
        assert w.apply(p, "speak", "这里有线索") == "成功"
    assert w.apply(wolf, "vote", near.name) == "成功"
    s.sync()
    _, prompt = s.agents[far.name].prompt(w.snapshot(far))
    assert "vote " + near.name not in prompt and "ballots" not in prompt
    assert len(json.loads(prompt)["discussion"]) == 7
    assert not w.tools(wolf)
    s.end()


def test_late_result_discarded():
    s, _ = real_fixture(concurrency=1)
    s.step(0.1)
    req = next(iter(s.pending.values()))
    req.job.set_running_or_notify_cancel()
    s.pause(True)
    req.job.set_result(Answer('{"tool":"move_to","target":"电力室"}'))
    s.pause(False)
    s.step(0.1)
    assert not any(p.path for p in s.world.alive())
    s.end()


@pytest.mark.parametrize("limits", [dict(calls=1), dict(budget=1000)])
def test_budget(limits):
    s, transport = real_fixture(**limits)
    s.step(0.1)
    for r in list(s.pending.values()):
        r.job.set_result(Answer('{"tool":"wait"}', inp=2, out=1))
    s.step(0.1)
    assert s.finished and len(transport.sent) <= 1


def test_bad_output_never_plays_mock():
    s, _ = real_fixture(concurrency=8)
    for i in range(3):
        s.step(0.1)
        for r in list(s.pending.values()):
            r.job.set_result(Answer('{"tool":"set_winner","target":"狼人"}'))
        s.step(0.1)
        for agent in s.agents.values():
            agent.ready = 0
    assert s.world.paused and not s.world.winner
    assert not any(p.path for p in s.world.alive())
    assert not s.pending


def test_multi_round_and_majority():
    s, _ = real_fixture(rounds=2, vote="过半")
    w = s.world
    ps = w.alive()
    ps[0].pos = w.deck.console
    assert w.apply(ps[0], "call_meeting") == "成功"
    for i in range(2):
        for p in ps:
            assert w.round == i + 1
            assert w.apply(p, "speak", "证词") == "成功"
    for p, i in zip(ps, [0, 0, 0, 1, 1, 2, 2, 3]):
        assert w.apply(p, "vote", ps[i].name) == "成功"
    assert "未过半" in w.outcome and all(p.alive for p in ps)


def test_plaintext_fields_rejected():
    cfg = default()
    p = cfg["players"][0]
    p["api_key"] = "bad"
    with pytest.raises(ValueError):
        validate(cfg, Deck(MAPS["orbit"]))
    del p["api_key"]
    provider(p, "GPT")
    p["url"] = "https://example.org/?api_key=bad"
    with pytest.raises(ValueError):
        validate(cfg, Deck(MAPS["orbit"]))
