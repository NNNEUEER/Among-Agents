import pytest

from game.config import MAPS, default, validate
from game.deck import Deck
from game.world import World


@pytest.fixture(scope="module")
def deck():
    return Deck(MAPS["orbit"])


@pytest.fixture
def world(deck):
    cfg = default()
    for p in cfg["players"][:2]:
        p["role"] = "狼人"
    validate(cfg, deck)
    return World(deck, **{k: cfg[k] for k in ("rules", "players")})


def test_routes(deck):
    points = deck.spawns + [tuple(t["at"]) for t in deck.tasks.values()]
    for a in points:
        for b in points:
            route = deck.route(a, b)
            assert route and route[-1] == b
            assert all(deck.clear(i, j) for i, j in zip([a] + route, route))
    assert not deck.clear((400, 182), (650, 182))


def test_permissions(world):
    w = world
    wolf, ally, crew, q, far, *_ = w.alive()
    wolf.pos = crew.pos = q.pos = (280, 204)
    far.pos = (280, 514)
    w.rules["vision"] = 600
    assert not w.visible(wolf, (445, 500))
    assert "kill" not in w.tools(crew)
    assert "allies" not in w.snapshot(crew)
    assert w.snapshot(wolf)["allies"] == [ally.name]
    assert w.apply(crew, "kill", wolf.name) != "成功"
    assert w.apply(wolf, "kill", crew.name) != "成功"
    wolf.cooldown = 0
    far.pos = (148, 514)
    assert w.apply(wolf, "kill", far.name) != "成功"
    assert w.apply(wolf, "kill", crew.name) == "成功"
    assert not w.tools(crew)
    event = next(e for e in w.events if e["type"] == "PlayerKilled")
    assert q.name in event["audience"] and far.name not in event["audience"]
    assert not w.snapshot(far)["bodies"]
    assert w.apply(q, "report_body", crew.name) == "成功"
    assert w.phase == "MEETING" and w.tools(crew) == {}
    assert w.apply(wolf, "move_to", "仓库") != "成功"
    assert w.apply(crew, "vote", wolf.name) != "成功"


@pytest.mark.parametrize("votes,ejected", [([0, 1] * 4, False), ([-1] * 8, False), ([0] * 8, True)])
def test_meeting(world, votes, ejected):
    w = world
    players = w.alive()
    players[0].pos = w.deck.console
    assert w.apply(players[0], "call_meeting") == "成功"
    assert w.apply(players[1], "speak", "抢话") != "成功"
    for i, p in enumerate(players):
        assert len(w.snapshot(p)["discussion"]) == i
        assert w.apply(p, "speak", "我没看到") == "成功"
    assert w.phase == "VOTING"
    assert w.apply(p, "vote", "隐藏目标") != "成功"
    for i, p in zip(votes, players):
        assert "ballots" not in w.snapshot(p)
        assert w.apply(p, "vote" if i >= 0 else "skip_vote", players[i].name if i >= 0 else "") == "成功"
        assert w.apply(p, "skip_vote") != "成功"
    assert w.phase == "EJECTION" and players[0].alive != ejected
    w.step(6)
    assert w.phase == "PLAYING"


@pytest.mark.parametrize("case,win", [("tasks", "平民"), ("parity", "狼人"), ("eject", "平民")])
def test_wins(world, case, win):
    for i, p in enumerate(world.alive()):
        if case == "tasks":
            p.tasks.clear()
        if (case == "parity" and i >= 4) or (case == "eject" and i < 2):
            p.die()
    world.check_win()
    assert world.winner == win
