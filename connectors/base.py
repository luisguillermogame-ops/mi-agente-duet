import json
from abc import ABC, abstractmethod
from pathlib import Path

class BaseConnector(ABC):
    name = "base"
    def __init__(self, path="memory.json"):
        self.path = Path(path)
        self.mem = json.loads(self.path.read_text()) if self.path.exists() else {}

    def _save(self):
        self.path.write_text(json.dumps(self.mem, indent=2, ensure_ascii=False))

    def _perm(self):
        return self.mem.setdefault("permissions", {}).setdefault(self.name, {})

    def is_granted(self):
        return bool(self._perm().get("granted", False))

    def grant(self, account=None, **extra):
        p = self._perm()
        p["granted"] = True
        if account: p["account"] = account
        p.update(extra)
        self._save()
        return p

    def disable(self):
        p = self._perm()
        p["granted"] = False
        self._save()
        return p

    def status(self):
        p = self._perm()
        return {"name": self.name, "granted": bool(p.get("granted")), "account": p.get("account")}

    @abstractmethod
    def test(self): ...

    @abstractmethod
    def execute(self, action, **kwargs): ...
