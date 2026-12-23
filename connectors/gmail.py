import os, json, imaplib, email
from pathlib import Path
from email.header import decode_header
from connectors.base import BaseConnector

class GmailConnector(BaseConnector):
    name = "gmail"
    HOST = "imap.gmail.com"

    def _load_secrets(self):
        p = Path("secrets.json")
        if p.exists():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                for k, v in data.items():
                    if v: os.environ.setdefault(k, str(v))
            except Exception:
                pass

    def _creds(self):
        self._load_secrets()
        return os.getenv("GMAIL_USER"), os.getenv("GMAIL_APP_PASSWORD")

    def _connect(self):
        user, pwd = self._creds()
        if not user or not pwd:
            raise RuntimeError("Faltan GMAIL_USER o GMAIL_APP_PASSWORD")
        m = imaplib.IMAP4_SSL(self.HOST)
        m.login(user, pwd)
        return m

    def test(self):
        try:
            m = self._connect()
            m.select("INBOX", readonly=True)
            m.logout()
            return True
        except Exception:
            return False

    def _decode(self, val):
        if not val: return ""
        return "".join(
            t.decode(e or "utf-8", errors="ignore") if isinstance(t, bytes) else t
            for t, e in decode_header(val)
        )

    def execute(self, action="clean", dry_run=True, **kw):
        if action == "test":
            return {"ok": self.test()}
        if action != "clean":
            raise ValueError(f"Accion no soportada: {action}")
        if not self.is_granted():
            return {"ok": False, "error": "Permiso gmail no concedido"}

        perm = self._perm()
        senders = perm.get("delete_senders") or []
        protect = [k.lower() for k in (perm.get("protect_keywords") or [])]
        m = self._connect()
        m.select("INBOX")
        candidates, skipped, deleted = [], [], []

        for sender in senders:
            typ, data = m.search(None, f'FROM "{sender}"')
            if typ != "OK": continue
            for uid in data[0].split():
                t2, d2 = m.fetch(uid, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT)])")
                if t2 != "OK" or not d2 or not d2[0]: continue
                msg = email.message_from_bytes(d2[0][1])
                subj = self._decode(msg.get("Subject", ""))
                frm = self._decode(msg.get("From", ""))
                if any(k in subj.lower() for k in protect):
                    skipped.append({"uid": uid.decode(), "from": frm, "subject": subj, "reason": "protegido"})
                    continue
                item = {"uid": uid.decode(), "from": frm, "subject": subj}
                candidates.append(item)
                if not dry_run:
                    m.store(uid, "+FLAGS", "\\Deleted")
                    deleted.append(item)
        if not dry_run and deleted:
            m.expunge()
        m.logout()
        return {"ok": True, "dry_run": dry_run, "candidates": candidates, "skipped": skipped, "deleted_count": len(deleted)}
