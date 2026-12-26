from concurrent.futures import Future
import json

from game.session import Session
from game.config import default,provider,MAPS
from game.deck import Deck
from agent.models import Answer


def test_full():
    deck=Deck(MAPS["orbit"])
    for seed in range(12):
        cfg=default()
        cfg['rules']['seed']=seed
        s=Session(cfg,deck)
        for _ in range(5000):
            s.step(.1)
            if s.finished or s.world.paused:
                break
        assert s.world.winner in ("狼人","平民"), (seed,s.alert)
        assert s.calls==0


class Stub:
    def get(self,p):
        return 'test-key'

    def submit(self,*args):
        return Future()


def test_pending():
    cfg=default()
    for p in cfg['players']:
        provider(p,'DeepSeek')
    stub=Stub()
    s=Session(cfg,Deck(MAPS["orbit"]),stub,stub)
    s.step(.1)
    assert len(s.pending)==4
    pending=list(s.pending.values())
    s.pause(True)
    assert all(r.job.cancelled() for r in pending)
    s.step(5)
    assert s.world.time==.1
    s.pause(False)
    s.step(.1)
    for req in list(s.pending.values()):
        req.job.set_result(Answer(json.dumps({"tool":"wait"}),inp=100,out=5))
    s.step(.1)
    assert sum(a.out for a in s.agents.values())==20
    s.end()
    assert not s.pending
