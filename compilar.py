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
    exe = os.path.join(root, "dist", "ValoraMas_Preciadores", "ValoraMas_Preciadores.exe")
    required = [exe,
                os.path.join(root, "dist", "ValoraMas_Preciadores", "_internal", "assets", "images", "logos", "logo.png"),
                os.path.join(root, "dist", "ValoraMas_Preciadores", "_internal", "update_config.json")]
    missing = [path for path in required if not os.path.exists(path)]
    if missing:
        print("[ERROR] Faltan recursos en dist:\n" + "\n".join(missing))
        return 1
    import tempfile
    test_pdf = os.path.join(tempfile.gettempdir(), "preciadores_autoprueba.pdf")
    if os.path.exists(test_pdf):
        os.remove(test_pdf)
    result = subprocess.run([exe, "--self-test-pdf", test_pdf])
    if result.returncode != 0 or not os.path.isfile(test_pdf) or os.path.getsize(test_pdf) == 0:
        print("[ERROR] El .exe compilado no generó el PDF de autoprueba. Revisa pdf_error.log junto al .exe")
        return 1
    print(f"Autoprueba PDF del .exe: OK ({test_pdf})")
    print("\nListo: dist/ValoraMas_Preciadores/ValoraMas_Preciadores.exe")
    print("Para distribuir, comprime TODA la carpeta dist/ValoraMas_Preciadores.")
    return 0


if __name__ == "__main__":
    code = compilar_app()
    if "--no-pause" not in sys.argv and sys.stdin.isatty():
        input("\nPresiona Enter para salir...")
    raise SystemExit(code)
