"""Genera version.json para el repo ivangoncru-bot/valora-mas-preciadores a partir del zip de la nueva versión.

Uso:
    py generar_manifiesto.py ValoraMas_Preciadores_v2.5.4.zip ^
        https://github.com/ivangoncru-bot/valora-mas-preciadores/releases/download/v2.5.4/ValoraMas_Preciadores.zip ^
        "Notas de la versión"

La versión se lee de src/version.py. Sube el zip a GitHub Releases del repo
ivangoncru-bot/valora-mas-preciadores y el version.json resultante a la raíz
de la rama main de ese mismo repo (el programa lo lee de
https://raw.githubusercontent.com/ivangoncru-bot/valora-mas-preciadores/main/version.json).
"""
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from src.version import APP_VERSION


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    zip_path, url = sys.argv[1], sys.argv[2]
    notes = sys.argv[3] if len(sys.argv) > 3 else ""
    digest = hashlib.sha256()
    with open(zip_path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 256), b""):
            digest.update(chunk)
    manifest = {
        "version": APP_VERSION,
        "url": url,
        "sha256": digest.hexdigest(),
        "notes": notes,
    }
    out = os.path.join(os.path.dirname(os.path.abspath(zip_path)), "version.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2, ensure_ascii=False)
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    print(f"\nGuardado en {out}. Súbelo a la raíz de la rama main del repo ivangoncru-bot/valora-mas-preciadores.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
