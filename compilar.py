"""Compila ValoraMas_Preciadores en modo --onedir usando el .spec."""
import os
import shutil
import subprocess
import sys
import time


def _remove(path):
    for attempt in range(3):
        try:
            if os.path.isdir(path):
                shutil.rmtree(path)
            elif os.path.exists(path):
                os.remove(path)
            return True
        except PermissionError:
            time.sleep(2)
    print(f"[ERROR] Windows no deja borrar '{path}'. Cierra el programa/OneDrive y reintenta.")
    return False


def compilar_app():
    root = os.path.dirname(os.path.abspath(__file__))
    os.chdir(root)
    for name in ("build", "dist"):
        if not _remove(name):
            return 1
    cmd = [sys.executable, "-m", "PyInstaller", "--clean", "--noconfirm",
           "ValoraMas_Preciadores.spec"]
    print("Compilando (onedir)...", " ".join(cmd))
    try:
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError as exc:
        print(f"[ERROR] La compilación falló: {exc}")
        return 1
    except FileNotFoundError:
        print("[ERROR] Instala PyInstaller: py -m pip install -r requirements-dev.txt")
        return 1
    print("\nListo: dist/ValoraMas_Preciadores/ValoraMas_Preciadores.exe")
    print("Para distribuir, comprime TODA la carpeta dist/ValoraMas_Preciadores.")
    return 0


if __name__ == "__main__":
    code = compilar_app()
    if "--no-pause" not in sys.argv and sys.stdin.isatty():
        input("\nPresiona Enter para salir...")
    raise SystemExit(code)
