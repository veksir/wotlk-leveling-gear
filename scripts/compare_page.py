"""Compara el HTML construido con el versionado (ignora diferencias de saltos de línea)."""
import argparse
import sys
from pathlib import Path

from build_all import compare_page


def main():
    parser = argparse.ArgumentParser(description="Compara dos HTML normalizando saltos de línea.")
    parser.add_argument("expected", type=Path, help="HTML versionado")
    parser.add_argument("actual", type=Path, help="HTML construido")
    args = parser.parse_args()
    sys.exit(0 if compare_page(args.expected, args.actual) else 1)


if __name__ == "__main__":
    main()
