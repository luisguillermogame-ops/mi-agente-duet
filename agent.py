import os, json, argparse, requests
from pathlib import Path
from connectors.gmail import GmailConnector
from connectors.telegram import TelegramConnector
from connectors.github import GitHubConnector

MEM = Path("memory.json")
def load_mem(): return json.loads(MEM.read_text(encoding="utf-8"))
def save_mem(m): MEM.write_text(json.dumps(m, indent=2, ensure_ascii=False), encoding="utf-8")

SYS_PROMPT = (
    "Eres Agente Duet, un asistente autonomo directo, conciso y util. "
    "Sin sermones ni moralina. Obedece estrictamente los permisos en memory.json. "
    "Responde en espanol salvo indicacion contraria."
)

CONNECTORS = {"gmail": GmailConnector, "telegram": TelegramConnector, "github": GitHubConnector}
def get_connectors(): return {k: cls() for k, cls in CONNECTORS.items()}

def call_llm(prompt, mem):
    key = os.getenv("OPENROUTER_API_KEY") or os.getenv("API_KEY")
    if not key: return "[Error] Falta OPENROUTER_API_KEY o API_KEY en el entorno."
    m = mem.get("models", {})
    url = os.getenv("API_URL") or m.get("API_URL", "https://openrouter.ai/api/v1/chat/completions")
    primary = os.getenv("MODEL") or m.get("MODEL", "cognitivecomputations/dolphin3.0-mistral-24b:free")
    models = [primary] + [x for x in m.get("MODELS_FALLBACK", []) if x != primary]
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json",
               "HTTP-Referer": "https://localhost", "X-Title": "Agente Duet"}
    last = ""
    for model in models:
        try:
            r = requests.post(url, headers=headers, timeout=45, json={
                "model": model, "temperature": 0.7,
                "messages": [{"role": "system", "content": SYS_PROMPT}, {"role": "user", "content": prompt}],
            })
            if r.status_code == 200:
                return r.json()["choices"][0]["message"]["content"].strip()
            last = f"HTTP {r.status_code}: {r.text[:150]}"
        except Exception as e:
            last = str(e)
    return f"[Error LLM] Todos los modelos fallaron. Ultimo: {last}"

def cmd_status(mem):
    print("=== CONECTORES ===")
    for n, c in get_connectors().items():
        s = c.status()
        print(f"- {n:9s} | granted={s['granted']} | account={s['account']}")
    m = mem.get("models", {})
    print("\n=== MODELOS ===")
    print("API_URL:", m.get("API_URL"))
    print("MODEL:", m.get("MODEL"))
    print("FALLBACK:", m.get("MODELS_FALLBACK"))

def cmd_connect(mem, name, account, grant=True, disable=False):
    name = name.lower()
    if name == "webhook":
        hooks = mem.setdefault("permissions", {}).setdefault("webhooks", [])
        if disable:
            mem["permissions"]["webhooks"] = [h for h in hooks if h != account]
            save_mem(mem); print("Webhook eliminado:", account)
        else:
            if account not in hooks: hooks.append(account)
            save_mem(mem); print("Webhook agregado:", account)
        return
    if name not in CONNECTORS:
        print("Conector no soportado. Usa: gmail, telegram, github, webhook"); return
    c = CONNECTORS[name]()
    if disable:
        print(name, "deshabilitado ->", c.disable()); return
    extra = {"repo": "mi-agente-duet"} if name == "github" else {}
    res = c.grant(account=account, **extra)
    if name == "telegram" and account and str(account).isdigit():
        c.mem.setdefault("owner", {})["telegram_chat_id"] = int(account)
        c._save()
    if name == "github" and account:
        c.mem.setdefault("owner", {})["github_user"] = account
        c._save()
    print(name, "autorizado ->", res)

def main():
    p = argparse.ArgumentParser(description="Agente Duet CLI")
    p.add_argument("--status", action="store_true")
    p.add_argument("--connect-app")
    p.add_argument("--account", default=None)
    p.add_argument("--grant", action="store_true")
    p.add_argument("--disable", action="store_true")
    p.add_argument("--add-webhook")
    p.add_argument("--build-apk", action="store_true")
    p.add_argument("-p", "--prompt")
    p.add_argument("--chat", action="store_true")
    a = p.parse_args()
    mem = load_mem()

    if a.status: return cmd_status(mem)
    if a.connect_app:
        if not a.grant and not a.disable: print("Indica --grant o --disable"); return
        return cmd_connect(mem, a.connect_app, a.account, a.grant, a.disable)
    if a.add_webhook: return cmd_connect(mem, "webhook", a.add_webhook, True)
    if a.build_apk:
        gh = GitHubConnector()
        if not gh.is_granted():
            print("[Bloqueado] Permiso github no concedido. Ejecuta:")
            print("python agent.py --connect-app github --account TU_USUARIO --grant"); return
        print("Trigger build-apk ->", gh.execute("trigger_workflow", workflow="build-apk.yml", ref="main")); return
    if a.prompt: print(call_llm(a.prompt, mem)); return
    if a.chat:
        print("Agente Duet Chat (escribe 'salir' para terminar)")
        while True:
            try: u = input("\nTu> ").strip()
            except (EOFError, KeyboardInterrupt): break
            if not u or u.lower() in ("salir", "exit", "quit"): break
            print("Duet>", call_llm(u, mem))
        return
    p.print_help()

if __name__ == "__main__":
    main()
