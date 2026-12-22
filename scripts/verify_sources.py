"""Verifica que los datos crudos y las fuentes fijadas coinciden con data/sources.lock.json.

Uso:
    python scripts/verify_sources.py --check          # compara data/raw_* local con el lock
    python scripts/verify_sources.py --remote         # descarga las URLs fijadas y compara
    python scripts/verify_sources.py --check --remote
"""
import argparse
import sys
from pathlib import Path

from sources import ROOT, load_lock, sha256_bytes

DATA = ROOT / "data"


def check_local(lock):
    ok = True
    for name, entry in lock["sources"].items():
        path = DATA / name
        if not path.exists():
            print(f"FALTA {name}")
            ok = False
            continue
        actual = sha256_bytes(path.read_bytes())
        if actual == entry["sha256"]:
            print(f"OK   {name}: {actual[:16]}…")
        else:
            print(f"FAIL {name}: esperado {entry['sha256'][:16]}…, obtenido {actual[:16]}…")
            ok = False
    for name, entry in lock.get("repositories", {}).items():
        commit = entry.get("commit", "")
        if len(commit) == 40 and all(c in "0123456789abcdef" for c in commit):
            print(f"OK   {name}@{commit[:12]} (pin de repositorio)")
        else:
            print(f"FAIL {name}: commit inválido {commit!r}")
            ok = False
    return ok


def check_remote(lock):
    from urllib.request import Request, urlopen

    ok = True
    for name, entry in lock["sources"].items():
        request = Request(entry["url"], headers={"User-Agent": "tolltip-guide/1.0"})
        try:
            data = urlopen(request, timeout=180).read()
        except OSError as exc:
            print(f"FAIL {name}: {exc}")
            ok = False
            continue
        actual = sha256_bytes(data)
        if actual == entry["sha256"]:
            print(f"OK   {name} remoto: {actual[:16]}…")
        else:
            print(f"FAIL {name} remoto: esperado {entry['sha256'][:16]}…, obtenido {actual[:16]}…")
            ok = False
    return ok


def main(argv=None):
    parser = argparse.ArgumentParser(description="Verifica las fuentes fijadas en data/sources.lock.json.")
    parser.add_argument("--check", action="store_true", help="compara los data/raw_* locales con el lock")
    parser.add_argument("--remote", action="store_true", help="descarga las URLs fijadas y compara")
    args = parser.parse_args(argv)
    if not (args.check or args.remote):
        parser.error("indica --check, --remote o ambos")
    lock = load_lock()
    ok = True
    if args.check:
        ok = check_local(lock) and ok
    if args.remote:
        ok = check_remote(lock) and ok
    if not ok:
        sys.exit(1)
    print("Fuentes verificadas contra el lock.")


if __name__ == "__main__":
    main()
