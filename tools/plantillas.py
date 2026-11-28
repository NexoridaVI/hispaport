"""Regenera .github/ISSUE_TEMPLATE/*.yml desde hispaport/formularios.py.

Uso: python -I tools/plantillas.py   (los tests fallan si las plantillas están desfasadas)
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from hispaport import formularios as f  # noqa: E402

CARPETA = RAIZ / ".github" / "ISSUE_TEMPLATE"


def main() -> None:
    CARPETA.mkdir(parents=True, exist_ok=True)
    for clave in f.FORMULARIOS:
        (CARPETA / f"{clave}.yml").write_text(f.plantilla_yaml(clave), encoding="utf-8", newline="\n")
        print("escrito", clave)


if __name__ == "__main__":
    main()
