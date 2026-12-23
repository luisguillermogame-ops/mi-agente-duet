import os, requests
from connectors.base import BaseConnector

class TelegramConnector(BaseConnector):
    name = "telegram"
    API = "https://api.telegram.org/bot{token}/{method}"

    def _token(self):
        t = os.getenv("TELEGRAM_BOT_TOKEN")
        if not t: raise RuntimeError("Falta TELEGRAM_BOT_TOKEN")
        return t

    def _call(self, method, **params):
        url = self.API.format(token=self._token(), method=method)
        r = requests.post(url, json=params, timeout=15)
        return r.json()

    def _allowed_chat(self):
        return (self.mem.get("owner") or {}).get("telegram_chat_id") or self._perm().get("account")

    def test(self):
        try:
            res = self._call("getMe")
            return bool(res.get("ok"))
        except Exception:
            return False

    def execute(self, action="send_message", **kw):
        if action == "test":
            return {"ok": self.test()}
        if not self.is_granted():
            return {"ok": False, "error": "Permiso telegram no concedido"}
        if action == "send_message":
            chat_id = kw.get("chat_id") or self._allowed_chat()
            text = kw.get("text", "")
            allowed = self._allowed_chat()
            if not chat_id or (allowed and str(chat_id) != str(allowed)):
                return {"ok": False, "error": "chat_id no autorizado"}
            return self._call("sendMessage", chat_id=chat_id, text=text)
        raise ValueError(f"Accion no soportada: {action}")
