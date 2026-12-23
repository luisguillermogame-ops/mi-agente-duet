import argparse, json
from connectors.gmail import GmailConnector

def main():
    p = argparse.ArgumentParser(description="Limpieza Gmail IMAP (Agente Duet)")
    p.add_argument("--dry-run", action="store_true", default=True,
                   help="Simula sin borrar (por defecto activado)")
    p.add_argument("--live", action="store_true",
                   help="Ejecuta borrado real (desactiva dry-run)")
    p.add_argument("--senders", default=None,
                   help="Lista separada por comas; sobrescribe delete_senders de memory.json")
    p.add_argument("--protect", default=None,
                   help="Lista separada por comas; sobrescribe protect_keywords")
    p.add_argument("--account", default=None, help="Cuenta Gmail a usar (opcional)")
    a = p.parse_args()

    dry_run = not a.live
    g = GmailConnector()

    if a.account:
        g.grant(account=a.account)

    perm = g._perm()
    if a.senders:
        perm["delete_senders"] = [s.strip() for s in a.senders.split(",") if s.strip()]
        g._save()
    if a.protect:
        perm["protect_keywords"] = [k.strip().lower() for k in a.protect.split(",") if k.strip()]
        g._save()

    if not g.is_granted():
        print("[Bloqueado] Permiso gmail no concedido.")
        print("Ejecuta: python agent.py --connect-app gmail --account TU_CORREO@gmail.com --grant")
        return

    print(f"Modo: {'DRY-RUN (no borra)' if dry_run else 'LIVE (borrado real)'}")
    print(f"Cuenta: {g.status()['account']}")
    print(f"delete_senders: {perm.get('delete_senders')}")
    print(f"protect_keywords: {perm.get('protect_keywords')}")
    print("----")

    res = g.execute("clean", dry_run=dry_run)
    print(json.dumps(res, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
