"""Compila ValoraMas_Preciadores en modo --onedir usando el .spec."""
import os
import shutil
import subprocess
import sys
import time


def _find_iscc():
    candidates=[os.environ.get("ISCC"), shutil.which("ISCC"), shutil.which("iscc")]
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        if base:
            candidates += [os.path.join(base,"Inno Setup 6","ISCC.exe"), os.path.join(base,"Programs","Inno Setup 6","ISCC.exe")]
    return next((c for c in candidates if c and os.path.isfile(c)), None)


def _build_installer(root):
    iscc=_find_iscc()
    if not iscc:
        print("[AVISO] Inno Setup 6 no encontrado: se generó la carpeta dist, pero no el instalador.")
        print("Instálalo desde https://jrsoftware.org/isinfo.php y vuelve a correr py compilar.py")
        return None
    sys.path.insert(0,root)
    from src.version import APP_VERSION
    cmd=[iscc, f"/DAppVersion={APP_VERSION}", os.path.join(root,"installer.iss")]
    print("Generando instalador...", " ".join(cmd))
    subprocess.run(cmd, check=True, cwd=root)
    out=os.path.join(root,"dist","installer",f"ValoraMas_Preciadores-Setup-{APP_VERSION}.exe")
    if not os.path.isfile(out) or os.path.getsize(out)==0:
        raise RuntimeError(f"No se generó {out}")
    return out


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
    if "--no-shortcut" not in sys.argv:
        try:
            sys.path.insert(0, root)
            from src.logic.desktop_shortcut import ensure_shortcut_on_first_run
            shortcut = ensure_shortcut_on_first_run(
                exe, icon_path=os.path.join(root, "assets", "icon.ico"),
                marker_dir=os.path.dirname(exe))
            if shortcut:
                print(f"Acceso directo en el escritorio: {shortcut}")
        except Exception as exc:
            print(f"[AVISO] No se creó el acceso directo: {exc}")
            print("Se intentará de nuevo en la primera ejecución del .exe.")
    installer=None
    if "--no-installer" not in sys.argv:
        try:
            installer=_build_installer(root)
        except Exception as exc:
            print(f"[ERROR] No se generó el instalador: {exc}")
            return 1
    print("\nListo: dist/ValoraMas_Preciadores/ValoraMas_Preciadores.exe")
    if installer:
        print(f"Instalador para compartir: {installer}")
    print("Para actualización automática, comprime TODA la carpeta dist/ValoraMas_Preciadores.")
    return 0


if __name__ == "__main__":
    code = compilar_app()
    if "--no-pause" not in sys.argv and sys.stdin.isatty():
        input("\nPresiona Enter para salir...")
    raise SystemExit(code)
