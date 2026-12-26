import json
import sqlite3
from datetime import datetime


def dump(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


class History:
    def __init__(self, folder):
        folder.mkdir(exist_ok=True, parents=True)
        self.db = sqlite3.connect(folder / "voyages.db")
        self.db.executescript("""
        PRAGMA journal_mode=WAL;
        PRAGMA synchronous=NORMAL;
        CREATE TABLE IF NOT EXISTS games(
            id TEXT PRIMARY KEY, started TEXT, config TEXT, summary TEXT);
        CREATE TABLE IF NOT EXISTS events(
            game TEXT, seq INTEGER, stamp REAL, kind TEXT, payload TEXT,
            PRIMARY KEY(game,seq));
        """)

    def begin(self, w, cfg):
        with self.db:
            self.db.execute(
                "INSERT INTO games VALUES(?,?,?,NULL)",
                (w.id, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), dump(cfg)),
            )

    def append(self, w, events):
        with self.db:
            self.db.executemany(
                "INSERT INTO events VALUES(?,?,?,?,?)",
                [(w.id, e["seq"], e["time"], e["type"], dump(e)) for e in events],
            )

    def end(self, w, summary):
        with self.db:
            self.db.execute("UPDATE games SET summary=? WHERE id=?", (dump(summary), w.id))

    def recent(self):
        return [
            (key, date, json.loads(result) if result else None)
            for key, date, result in self.db.execute(
                "SELECT id,started,summary FROM games ORDER BY rowid DESC"
            )
        ]

    def events(self, key):
        return [
            json.loads(row[0])
            for row in self.db.execute("SELECT payload FROM events WHERE game=? ORDER BY seq", (key,))
        ]

    def close(self):
        self.db.close()
