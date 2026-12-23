import os, requests
from connectors.base import BaseConnector

class GitHubConnector(BaseConnector):
    name = "github"
    API = "https://api.github.com"

    def _token(self):
        t = os.getenv("GITHUB_TOKEN")
        if not t: raise RuntimeError("Falta GITHUB_TOKEN")
        return t

    def _headers(self):
        return {
            "Authorization": f"Bearer {self._token()}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def _repo(self):
        owner = (self.mem.get("owner") or {}).get("github_user") or self._perm().get("account")
        repo = self._perm().get("repo") or "mi-agente-duet"
        return owner, repo

    def test(self):
        try:
            r = requests.get(f"{self.API}/user", headers=self._headers(), timeout=15)
            return r.status_code == 200
        except Exception:
            return False

    def execute(self, action="test", **kw):
        if action == "test":
            return {"ok": self.test()}
        if not self.is_granted():
            return {"ok": False, "error": "Permiso github no concedido"}
        owner, repo = self._repo()
        if action == "list_runs":
            r = requests.get(f"{self.API}/repos/{owner}/{repo}/actions/runs", headers=self._headers(), timeout=15)
            data = r.json()
            return {"ok": r.status_code == 200, "runs": [
                {"id": x.get("id"), "name": x.get("name"), "status": x.get("status"), "conclusion": x.get("conclusion")}
                for x in data.get("workflow_runs", [])[:5]
            ]}
        if action == "trigger_workflow":
            wf = kw.get("workflow", "build-apk.yml")
            ref = kw.get("ref", "main")
            r = requests.post(
                f"{self.API}/repos/{owner}/{repo}/actions/workflows/{wf}/dispatches",
                headers=self._headers(), json={"ref": ref}, timeout=15
            )
            return {"ok": r.status_code in (204, 201), "status": r.status_code}
        raise ValueError(f"Accion no soportada: {action}")
