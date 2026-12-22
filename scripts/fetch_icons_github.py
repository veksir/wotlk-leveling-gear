"""Descarga los iconos de equipo de nivel 80 desde el repositorio Gethe/wow-ui-textures (texturas de la interfaz
de Blizzard) y los reduce a 36 px JPEG en assets/icons/, para incrustarlos con `build_page.py --icons assets/icons`.
Alternativa a fetch_icons.py cuando no hay acceso a wotlk.evowow.com. Necesita git y Pillow.

Uso: python3 scripts/fetch_icons_github.py [--min-ilvl 200]"""
import argparse
import io
import json
import subprocess
import tempfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from sources import repository_entry

ROOT = Path(__file__).resolve().parent.parent
PIN = repository_entry("wow-ui-textures")
RAW = f"https://raw.githubusercontent.com/{PIN['repo']}/{PIN['commit']}/"
ap = argparse.ArgumentParser()
ap.add_argument("--min-ilvl", type=int, default=200)
ARGS = ap.parse_args()


def repo_paths():
    with tempfile.TemporaryDirectory() as tmp:
        repo = PIN["url"] + ".git"
        subprocess.run(["git", "init", tmp], check=True, capture_output=True)
        subprocess.run(["git", "-C", tmp, "remote", "add", "origin", repo], check=True, capture_output=True)
        subprocess.run(["git", "-C", tmp, "fetch", "--depth", "1", "--filter=blob:none", "origin", PIN["commit"]], check=True, capture_output=True)
        out = subprocess.run(["git", "-C", tmp, "ls-tree", "-r", "--name-only", "FETCH_HEAD"], check=True, capture_output=True, text=True).stdout
    return {p.split("/")[-1][:-4].lower(): p for p in out.splitlines() if p.startswith("ICONS/") and p.lower().endswith(".png")}


def fetch(name, path, dest):
    from PIL import Image
    try:
        raw = urllib.request.urlopen(RAW + urllib.request.quote(path), timeout=30).read()
        im = Image.open(io.BytesIO(raw)).convert("RGB").resize((36, 36), Image.LANCZOS)
        im.save(dest / (name + ".jpg"), "JPEG", quality=82, optimize=True)
        return True
    except Exception:
        return False


def main():
    items = json.loads((ROOT / "data" / "gear_data.json").read_text(encoding="utf-8"))["items"]
    need = sorted({v["i"].lower() for v in items.values() if v.get("i") and v["req"] >= 80 and v["ilvl"] >= ARGS.min_ilvl})
    dest = ROOT / "assets" / "icons"
    dest.mkdir(parents=True, exist_ok=True)
    paths = repo_paths()
    todo = [(n, paths[n]) for n in need if n in paths and not (dest / (n + ".jpg")).exists()]
    print("necesarios:", len(need), "· en el repositorio:", sum(1 for n in need if n in paths), "· por descargar:", len(todo))
    with ThreadPoolExecutor(16) as ex:
        ok = sum(ex.map(lambda t: fetch(t[0], t[1], dest), todo))
    print("descargados:", ok, "de", len(todo))


if __name__ == "__main__":
    main()
