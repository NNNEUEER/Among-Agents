import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from agent.models import ADAPTERS, Worker, parse
from agent.vault import Vault
from game.config import MAPS, default, provider, save, validate
from game.deck import Deck
from game.history import History
from game.session import Session


class Endpoint(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if data["model"] == "slow":
            time.sleep(0.35)
        if data["model"] == "invalid":
            response = {}
        elif self.path == "/v1/messages":
            assert self.headers["x-api-key"] == "test-key" and data["system"] == "sys"
            response = dict(
                content=[dict(type="text", text="ok")], usage=dict(input_tokens=8, output_tokens=2)
            )
        else:
            assert self.path == "/v1/chat/completions"
            assert self.headers["Authorization"] == "Bearer test-key"
            assert data["messages"][0]["content"] == "sys"
            response = dict(
                choices=[dict(message=dict(content="ok"))],
                usage=dict(prompt_tokens=8, completion_tokens=2),
            )
        self.send_response(200)
        self.end_headers()
        try:
            self.wfile.write(json.dumps(response).encode())
        except OSError:
            pass


def test_model_http():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Endpoint)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    worker = Worker()
    spec = default()["players"][0]
    try:
        for name in ADAPTERS:
            provider(spec, name)
            spec["url"] = f"http://127.0.0.1:{server.server_port}/v1"
            res = worker.submit(spec, "test-key", "sys", "prompt").result(5)
            assert (res.text, res.inp, res.out) == ("ok", 8, 2)
        spec["model"] = "invalid"
        assert worker.submit(spec, "test-key", "sys", "prompt").result(5).error
        spec.update(model="slow", timeout=0.08)
        assert "超时" in worker.submit(spec, "test-key", "sys", "prompt").result(5).error
        server.shutdown()
        server.server_close()
        spec.update(timeout=4)
        assert worker.submit(spec, "test-key", "sys", "prompt").result(6).error
    finally:
        worker.close()
        server.server_close()
    assert not worker.thread.is_alive()


@pytest.mark.parametrize(
    "text", ["{}", "null", '{"tool":"kill","target":"me"}', '{"tool":"wait","target":[]}', "hello"]
)
def test_malformed(text):
    with pytest.raises(ValueError):
        parse(text, {"wait": [""]})


def test_storage(tmp_path):
    cfg = default()
    d = Deck(MAPS["orbit"])
    p = cfg["players"][0]
    v = Vault(tmp_path)
    v.store(p, "test-secret")
    assert v.get(p) == "test-secret"
    assert b"test-secret" not in v.location(p).read_bytes()
    assert v.get(dict(p, url="https://example.org")) == ""
    save(tmp_path / "settings.json", cfg, d)
    assert json.loads((tmp_path / "settings.json").read_text("utf8")) == cfg
    store = History(tmp_path)
    s = Session(cfg, d, sink=store)
    for _ in range(2000):
        s.step(0.1)
        if s.finished:
            break
    assert store.recent()[0][2]["winner"]
    assert store.events(s.world.id)[-1]["seq"] == len(s.world.events)
    store.close()
    assert b"test-secret" not in (tmp_path / "voyages.db").read_bytes()
    cfg["rules"]["wolves"] = 4
    with pytest.raises(ValueError):
        validate(cfg, d)


def test_bad_unicode_from_service():
    with pytest.raises(ValueError):
        parse(r'{"tool":"speak","target":"\ud800"}', {"speak": ["<发言>"]})
