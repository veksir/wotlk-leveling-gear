"""Orquestador único del pipeline de datos y de la página.

Ejecuta, en orden, la descarga de datos crudos (salvo `--offline`), la construcción del
botín y de los objetos, las recomendaciones, los `apply_*` y el build de la página con
los iconos incrustados. Antes de sobrescribir guarda una copia en `.build-backups/` y
restaura los artefactos si algo falla. Con `--check` genera en un área temporal, compara
los artefactos normalizados con los versionados y deja el árbol como estaba.

Uso:
    python scripts/build_all.py
    python scripts/build_all.py --offline
    python scripts/build_all.py --check --offline
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
DATA = ROOT / "data"
PAGE = ROOT / "tolltip.html"
STAGING_PAGE = ROOT / ".tolltip.html.tmp"
ICONS = ROOT / "assets" / "icons"
BACKUP_ROOT = ROOT / ".build-backups"

RAW_FILES = [
    DATA / "raw_items.json",
    DATA / "raw_zones.json",
    DATA / "raw_atlasloot_wrath.lua",
    DATA / "raw_atlasloot_pvp_wrath.lua",
    DATA / "raw_atlasloot_collections_wrath.lua",
    DATA / "raw_wowhead_gearplannerdb.txt",
]
MANAGED_FILES = [
    DATA / "loot_wrath.json",
    DATA / "items.json",
    DATA / "loot.json",
    DATA / "gear_data.json",
    PAGE,
]
JSON_OUTPUTS = [
    DATA / "loot_wrath.json",
    DATA / "items.json",
    DATA / "loot.json",
    DATA / "gear_data.json",
]
STEPS = [
    ("build_loot.py", []),
    ("build_item_db.py", []),
    ("build_recommendations.py", []),
    ("apply_emblem_vendors.py", [DATA / "raw_atlasloot_collections_wrath.lua"]),
    ("apply_crafted.py", [DATA / "raw_wowhead_gearplannerdb.txt"]),
    ("apply_wintergrasp.py", [DATA / "raw_atlasloot_pvp_wrath.lua"]),
    ("apply_sources_gp.py", [DATA / "raw_wowhead_gearplannerdb.txt"]),
    ("apply_race_masks.py", [DATA / "raw_wowhead_gearplannerdb.txt"]),
    ("apply_vendor_costs.py", []),
    ("validate_data.py", []),
]


def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def normalize_text(text):
    return text.replace("\r\n", "\n").replace("\r", "\n")


def json_digest(path):
    return hashlib.sha256(canonical_json(json.loads(path.read_text(encoding="utf-8"))).encode("utf-8")).hexdigest()


def text_digest(path):
    text = normalize_text(path.read_text(encoding="utf-8"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest(), len(text)


def run_step(script, args=()):
    args = [Path(a) for a in args]
    shown = " ".join(str(a.relative_to(ROOT)) if a.is_relative_to(ROOT) else str(a) for a in args)
    print(f"==> {script}" + (f" {shown}" if shown else ""), flush=True)
    subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], cwd=ROOT, check=True)


def run_pipeline(offline):
    if not offline:
        run_step("fetch_raw.py")
    run_step("verify_sources.py", ["--check"])
    for script, args in STEPS:
        run_step(script, args)
    if STAGING_PAGE.exists():
        STAGING_PAGE.unlink()
    run_step("build_page.py", ["--out", STAGING_PAGE, "--icons", ICONS])
    if not STAGING_PAGE.exists() or STAGING_PAGE.stat().st_size == 0:
        raise RuntimeError("build_page.py no generó la página temporal")


def require_raw():
    missing = [str(p.relative_to(ROOT)) for p in RAW_FILES if not p.exists()]
    if missing:
        raise SystemExit(
            "Modo offline: faltan datos crudos: " + ", ".join(missing)
            + ". Ejecuta `python scripts/fetch_raw.py` o el build sin `--offline`."
        )


def validate_outputs():
    for path in JSON_OUTPUTS:
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise RuntimeError(f"Artefacto JSON inválido: {path.relative_to(ROOT)}: {exc}") from exc


def snapshot(paths, dest):
    manifest = {}
    for path in paths:
        rel = path.relative_to(ROOT).as_posix()
        if path.exists():
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
            manifest[rel] = True
        else:
            manifest[rel] = False
    (dest / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def restore(dest, paths):
    manifest_path = dest / "manifest.json"
    if not manifest_path.exists():
        return
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for path in paths:
        rel = path.relative_to(ROOT).as_posix()
        if rel not in manifest:
            continue
        if manifest[rel]:
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dest / rel, path)
        elif path.exists():
            path.unlink()


def new_backup_dir():
    BACKUP_ROOT.mkdir(exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    dest = BACKUP_ROOT / stamp
    suffix = 1
    while dest.exists():
        dest = BACKUP_ROOT / f"{stamp}-{suffix}"
        suffix += 1
    dest.mkdir()
    return dest


def describe_json_diff(expected, actual):
    if not isinstance(expected, dict) or not isinstance(actual, dict):
        return "el tipo o la estructura de la raíz cambió"
    changed = [key for key in sorted(set(expected) | set(actual)) if expected.get(key) != actual.get(key)]
    details = []
    for key in changed[:8]:
        left, right = expected.get(key), actual.get(key)
        if isinstance(left, dict) and isinstance(right, dict):
            left_keys, right_keys = set(left), set(right)
            same = left_keys & right_keys
            different = sum(1 for k in same if left[k] != right[k])
            details.append(f"{key}: solo_versionado={len(left_keys - right_keys)}, solo_generado={len(right_keys - left_keys)}, cambiados={different}")
            if key == "items" and different:
                sample = sorted(k for k in same if left[k] != right[k])[:5]
                details.append("  ejemplos: " + ", ".join(sample))
        else:
            details.append(str(key))
    return "; ".join(details) if details else "contenido distinto"


def compare_json(expected_path, actual_path, label):
    if not expected_path.exists():
        print(f"FALTA {label} versionado en {expected_path}")
        return False
    expected = json.loads(expected_path.read_text(encoding="utf-8"))
    actual = json.loads(actual_path.read_text(encoding="utf-8"))
    left = hashlib.sha256(canonical_json(expected).encode("utf-8")).hexdigest()
    right = hashlib.sha256(canonical_json(actual).encode("utf-8")).hexdigest()
    if left == right:
        print(f"OK   {label}: {left[:16]}…")
        return True
    print(f"DIFF {label}: versionado {left[:16]}…, generado {right[:16]}…")
    print("     " + describe_json_diff(expected, actual))
    return False


def compare_page(expected_path, actual_path):
    if not expected_path.exists():
        print("FALTA tolltip.html versionado")
        return False
    expected_hash, expected_size = text_digest(expected_path)
    actual_hash, actual_size = text_digest(actual_path)
    if expected_hash == actual_hash:
        print(f"OK   tolltip.html: {expected_hash[:16]}…")
        return True
    print(f"DIFF tolltip.html: versionado {expected_hash[:16]}… ({expected_size} B), generado {actual_hash[:16]}… ({actual_size} B)")
    return False


def check_build(offline):
    with tempfile.TemporaryDirectory(prefix="tolltip-check-") as tmp:
        backup = Path(tmp)
        snapshot(MANAGED_FILES, backup)
        try:
            run_pipeline(offline)
            validate_outputs()
            print("Comparando artefactos versionados:", flush=True)
            ok = compare_json(backup / "data" / "gear_data.json", DATA / "gear_data.json", "data/gear_data.json")
            ok = compare_page(backup / "tolltip.html", STAGING_PAGE) and ok
            return ok
        finally:
            restore(backup, MANAGED_FILES)
            if STAGING_PAGE.exists():
                STAGING_PAGE.unlink()


def full_build(offline):
    backup = new_backup_dir()
    snapshot(MANAGED_FILES, backup)
    print(f"Backup: {backup.relative_to(ROOT)}", flush=True)
    try:
        run_pipeline(offline)
        validate_outputs()
        os.replace(STAGING_PAGE, PAGE)
    except BaseException:
        restore(backup, MANAGED_FILES)
        print(f"Build fallido; artefactos restaurados desde {backup.relative_to(ROOT)}", file=sys.stderr)
        raise
    finally:
        if STAGING_PAGE.exists():
            STAGING_PAGE.unlink()
    print("Build completo: datos, recomendaciones, apply_* y tolltip.html actualizados.")


def main():
    parser = argparse.ArgumentParser(description="Construye todos los datos y tolltip.html en el orden canónico.")
    parser.add_argument("--check", action="store_true", help="compara los artefactos normalizados con los versionados sin dejar cambios")
    parser.add_argument("--offline", action="store_true", help="omite las descargas y exige los data/raw_* locales")
    args = parser.parse_args()
    if args.offline:
        require_raw()
    if args.check:
        ok = check_build(args.offline)
        if not ok:
            raise SystemExit(1)
        print("Check correcto: los artefactos reproducen los versionados.")
    else:
        full_build(args.offline)


if __name__ == "__main__":
    main()
