import argparse, json, shutil, zipfile
from pathlib import Path

def load_dest():
    mem = Path("memory.json")
    if mem.exists():
        data = json.loads(mem.read_text(encoding="utf-8"))
        return Path(data.get("apk", {}).get("dest_folder", "/storage/emulated/0/Download/mi-agente-duet"))
    return Path("/storage/emulated/0/Download/mi-agente-duet")

def main():
    p = argparse.ArgumentParser(description="Mueve/organiza el APK descargado a la carpeta destino")
    p.add_argument("--src", default="~/storage/downloads", help="Carpeta origen (por defecto ~/storage/downloads)")
    p.add_argument("--dest", default=None, help="Carpeta destino (por defecto la de memory.json)")
    p.add_argument("--extract-zip", action="store_true", help="Extrae APK si viene dentro de un .zip (artifact de GitHub)")
    a = p.parse_args()

    src = Path(a.src).expanduser()
    dest = Path(a.dest).expanduser() if a.dest else load_dest()

    if not src.exists():
        print(f"[Error] Origen no existe: {src}")
        return

    dest.mkdir(parents=True, exist_ok=True)
    moved = 0

    for apk in src.glob("*.apk"):
        target = dest / apk.name
        shutil.move(str(apk), str(target))
        print(f"[OK] APK movido -> {target}")
        moved += 1

    if a.extract_zip:
        for z in src.glob("*.zip"):
            try:
                with zipfile.ZipFile(z) as zf:
                    for name in zf.namelist():
                        if name.lower().endswith(".apk"):
                            out = dest / Path(name).name
                            with zf.open(name) as fsrc, open(out, "wb") as fdst:
                                shutil.copyfileobj(fsrc, fdst)
                            print(f"[OK] APK extraido de {z.name} -> {out}")
                            moved += 1
            except Exception as e:
                print(f"[Warn] No se pudo leer {z}: {e}")

    if moved == 0:
        print("No se encontraron APKs para mover.")
    else:
        print(f"Total movidos/extraidos: {moved}")

if __name__ == "__main__":
    main()
