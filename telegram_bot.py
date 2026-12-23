import os, time, requests
from agent import call_llm, load_mem, get_connectors, GitHubConnector

API = "https://api.telegram.org/bot{token}/{method}"

KEYBOARD = {
    "inline_keyboard": [
        [
            {"text": "🧹 Gmail --dry-run", "callback_data": "act:gmail_dry"},
            {"text": "🔍 Revisar conectores", "callback_data": "act:status"}
        ],
        [
            {"text": "📦 Compilar APK", "callback_data": "act:build_apk"}
        ]
    ]
}

def api(token, method, **kw):
    return requests.post(API.format(token=token, method=method), json=kw, timeout=60).json()

def authorized(chat_id, mem):
    owner = (mem.get("owner") or {}).get("telegram_chat_id")
    acc = (mem.get("permissions", {}).get("telegram") or {}).get("account")
    allowed = {str(owner), str(acc)} - {"None"}
    return str(chat_id) in allowed

def send(token, chat_id, text, markup=None):
    payload = {"chat_id": chat_id, "text": text[:4000]}
    if markup: payload["reply_markup"] = markup
    api(token, "sendMessage", **payload)

def build_status(mem):
    lines = []
    for k, c in get_connectors().items():
        s = c.status()
        lines.append(f"{k}: granted={s['granted']} account={s['account']}")
    return "\n".join(lines)

def handle_callback(token, cb, mem):
    chat_id = cb["message"]["chat"]["id"]
    data = cb.get("data", "")
    api(token, "answerCallbackQuery", callback_query_id=cb["id"])
    if not authorized(chat_id, mem):
        return
    if data == "act:gmail_dry":
        reply = "Ejecuta en Termux:\npython gmail_cleaner.py --dry-run"
    elif data == "act:status":
        reply = build_status(mem)
    elif data == "act:build_apk":
        gh = GitHubConnector()
        if not gh.is_granted():
            reply = "Permiso github no concedido."
        else:
            res = gh.execute("trigger_workflow", workflow="build-apk.yml", ref="main")
            reply = f"Build APK: {res}"
    else:
        reply = "Accion desconocida."
    send(token, chat_id, reply, markup=KEYBOARD)

def handle(token, msg, mem):
    chat_id = msg["chat"]["id"]
    text = (msg.get("text") or "").strip()
    if not text: return
    if text.startswith("/start") or text.startswith("/help"):
        reply = "Usa los botones o escribe /status, /limpiar, /build. Cualquier texto chatea con Duet."
    elif text.startswith("/status"):
        reply = build_status(mem)
    elif text.startswith("/limpiar"):
        reply = "Ejecuta en Termux:\npython gmail_cleaner.py --dry-run"
    elif text.startswith("/build"):
        gh = GitHubConnector()
        if not gh.is_granted():
            reply = "Permiso github no concedido."
        else:
            res = gh.execute("trigger_workflow", workflow="build-apk.yml", ref="main")
            reply = f"Build APK: {res}"
    else:
        reply = call_llm(text, mem)
    send(token, chat_id, reply, markup=KEYBOARD)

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
            cb = upd.get("callback_query")
            if cb:
                handle_callback(token, cb, mem)
                continue
            msg = upd.get("message") or {}
            if not msg: continue
            chat_id = msg["chat"]["id"]
            if not authorized(chat_id, mem): continue
            handle(token, msg, mem)
        time.sleep(1)

if __name__ == "__main__":
    run()
