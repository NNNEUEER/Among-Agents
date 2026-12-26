"""Exercise the same frame loop and controls in a temporary, offline profile."""
import json
import pygame as pg


def exercise(a,folder):
    folder.mkdir(parents=True,exist_ok=True)
    seen=set()

    def capture(label):
        a.render()
        a.present()
        pg.event.pump()
        pg.image.save(a.s,folder/(label+".png"))
        seen.add(label)

    def click(x,y):
        for event in (pg.MOUSEBUTTONDOWN,pg.MOUSEBUTTONUP):
            a.event(pg.event.Event(event,button=1,pos=(x*a.scale+a.offset[0],y*a.scale+a.offset[1])))
        a.render()

    capture("menu")
    click(230,455)
    capture("lobby")
    click(210,298)
    capture("member")
    click(1290,57)
    click(1011,55)
    capture("rules")
    click(1290,55)
    capture("watch")
    click(1182,180)
    capture("detail")
    click(1225,209)
    capture("local")
    click(1383,122)
    click(935,31)
    assert a.session.world.paused
    t=a.session.world.time
    a.update(.15)
    assert a.session.world.time==t
    click(935,31)
    click(1065,30)
    assert a.rate==1.5
    w=a.session.world
    for i in range(3600):
        a.update(.08)
        pg.event.pump()
        if i==35:
            capture("walking")
        if w.bodies and "body" not in seen:
            capture("body")
        if w.phase not in seen and w.phase in ("MEETING","VOTING","EJECTION") and (w.phase!="MEETING" or len(w.transcript)>1) and (w.phase!="VOTING" or not w.speaking):
            capture(w.phase)
        if a.session.finished:
            break
    assert a.page=="settlement" and w.winner in ("平民","狼人")
    capture("result")
    click(256,153)
    capture("ballots")
    click(1299,50)
    click(335,516)
    capture("history")
    click(720,173)
    capture("historic")
    assert a.result["winner"]==w.winner
    assert {"MEETING","VOTING","EJECTION","walking","history"}<=seen
    (folder/"passed.json").write_text(json.dumps(dict(steps=i,events=len(w.events),screens=sorted(seen),
                                                       result=a.session.summary()),ensure_ascii=False,indent=2),"utf8")
