import os
from hashlib import sha256

from game.config import MODELS


class Vault:
    """DPAPI current-user data. Never associate a secret with a changed endpoint."""

    def __init__(self, folder):
        self.folder = folder

    def location(self, p):
        scope = "\n".join((p["provider"], p["url"].rstrip("/"), p["name"])).encode()
        return self.folder / (sha256(scope).hexdigest() + ".secret")

    def store(self, p, key):
        from win32crypt import CryptProtectData

        path = self.location(p)
        if not key:
            path.unlink(missing_ok=True)
            return
        self.folder.mkdir(parents=True, exist_ok=True)
        path.write_bytes(CryptProtectData(key.encode(), "Among Agents", None, None, None, 1))

    def get(self, p):
        path = self.location(p)
        if path.exists():
            from win32crypt import CryptUnprotectData

            try:
                return CryptUnprotectData(path.read_bytes(), None, None, None, 1)[1].decode()
            except Exception:
                return ""
        base, _, env = MODELS[p["provider"]]
        if env and p["url"].rstrip("/") == base:
            return os.environ.get(env, "")
        return ""
