import os, time, requests
from agent import call_llm, load_mem, get_connectors, GitHubConnector

API = "https://api.telegram.org/bot{token}/{method}"

def api(token, method, **kw):
    return requests.post(API.format(token=token, method=method), json=kw, timeout=60).json()

def authorized(chat_id, mem):
    owner = (mem.get("owner") or {}).get("telegram_chat_id")
    acc = (mem.get("permissions", {}).get("telegram") or {}).get("account")
    allowed = {str(owner), str(acc)} - {"None"}
    return str(chat_id) in allowed

def send(token, chat_id, text):
    api(token, "sendMessage", chat_id=chat_id, text=text[:4000])

def handle(token, msg, mem):
    chat_id = msg["chat"]["id"]
    text = (msg.get("text") or "").strip()
    if not text: return
    if text.startswith("/start") or text.startswith("/help"):
        reply = "Comandos: /status, /limpiar, /build. O escribe cualquier mensaje para chatear."
    elif text.startswith("/status"):
        lines = [f"{k}: granted={c.is_granted()} account={c.status()['account']}" for k, c in get_connectors().items()]
        reply = "\n".join(lines)
    elif text.startswith("/limpiar"):
        reply = "Ejecuta en Termux: python gmail_cleaner.py --dry-run"
    elif text.startswith("/build"):
        gh = GitHubConnector()
        if not gh.is_granted():
            reply = "Permiso github no concedido."
        else:
            res = gh.execute("trigger_workflow", workflow="build-apk.yml", ref="main")
            reply = f"Build APK: {res}"
    else:
        reply = call_llm(text, mem)
    send(token, chat_id, reply)

def run():
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token: raise RuntimeError("Falta TELEGRAM_BOT_TOKEN")
    print("Bot iniciado (Ctrl+C para salir)...")
    offset = None
    while True:
        mem = load_mem()
        res = api(token, "getUpdates", offset=offset, timeout=25)
        for upd in res.get("result", []):
            offset = upd["update_id"] + 1
            msg = upd.get("message") or {}
            if not msg: continue
            chat_id = msg["chat"]["id"]
            if not authorized(chat_id, mem): continue
            handle(token, msg, mem)
        time.sleep(1)

if __name__ == "__main__":
    run()
