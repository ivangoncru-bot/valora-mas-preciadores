"""Acceso directo de Windows en el escritorio real (incluido OneDrive).

Se usa el mismo nombre de siempre, ``ValoraMas_Preciadores.lnk``, para
actualizar el acceso existente en vez de crear duplicados. La creación se
hace con WScript.Shell vía PowerShell, pasando las rutas por variables de
entorno para que espacios, acentos o comillas en la ruta no rompan nada.
"""
import json
import os
import subprocess
import sys

SHORTCUT_NAME = "ValoraMas_Preciadores.lnk"
MARKER_NAME = ".desktop_shortcut.json"

_POWERSHELL_SCRIPT = (
    "$ErrorActionPreference='Stop';"
    "$ws=New-Object -ComObject WScript.Shell;"
    "$s=$ws.CreateShortcut($env:PRECIADORES_SHORTCUT_PATH);"
    "$s.TargetPath=$env:PRECIADORES_SHORTCUT_TARGET;"
    "$s.WorkingDirectory=$env:PRECIADORES_SHORTCUT_WORKDIR;"
    "$s.IconLocation=$env:PRECIADORES_SHORTCUT_ICON;"
    "$s.Description='Valora Mas - Preciadores';"
    "$s.Save()"
)


def _known_desktop_dir():
    """Escritorio real de Windows (FOLDERID_Desktop), aunque esté en OneDrive."""
    try:
        import ctypes
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                        ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]

        # FOLDERID_Desktop {B4BFCC3A-DB2C-424C-B029-7FE99A87C641}
        guid = GUID(0xB4BFCC3A, 0xDB2C, 0x424C,
                    (ctypes.c_ubyte * 8)(0xB0, 0x29, 0x7F, 0xE9,
                                         0x9A, 0x87, 0xC6, 0x41))
        path_ptr = ctypes.c_wchar_p()
        result = ctypes.windll.shell32.SHGetKnownFolderPath(
            ctypes.byref(guid), 0, None, ctypes.byref(path_ptr))
        if result == 0 and path_ptr.value:
            value = path_ptr.value
            ctypes.windll.ole32.CoTaskMemFree(path_ptr)
            return value
    except Exception:
        pass
    return None


def _registry_desktop_dir():
    try:
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders")
        try:
            value, _ = winreg.QueryValueEx(key, "Desktop")
        finally:
            winreg.CloseKey(key)
        return os.path.expandvars(value)
    except Exception:
        return None


def desktop_dir(environ=None):
    """Primera carpeta de escritorio utilizable; None fuera de Windows."""
    environ = os.environ if environ is None else environ
    candidates = [_known_desktop_dir(), _registry_desktop_dir()]
    for var in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        base = environ.get(var)
        if base:
            candidates += [os.path.join(base, "Desktop"),
                           os.path.join(base, "Escritorio")]
    profile = environ.get("USERPROFILE") or os.path.expanduser("~")
    candidates += [os.path.join(profile, "Desktop"),
                   os.path.join(profile, "Escritorio")]
    for candidate in candidates:
        if candidate:
            return candidate
    return None


def ensure_desktop_shortcut(target_exe, icon_path=None, desktop=None,
                            runner=None, platform_name=None):
    """Crea o actualiza el único acceso directo; devuelve su ruta.

    Si ya existe con ese nombre se reescribe apuntando al .exe actual
    (repara accesos viejos tras mover/actualizar la instalación) y nunca
    se crea un segundo archivo. Lanza OSError si no se pudo crear.
    """
    platform_name = sys.platform if platform_name is None else platform_name
    if not platform_name.startswith("win"):
        return None
    target_exe = os.path.abspath(target_exe)
    desktop = desktop or desktop_dir()
    if not desktop:
        raise OSError("No se encontró la carpeta del escritorio")
    os.makedirs(desktop, exist_ok=True)
    shortcut_path = os.path.join(desktop, SHORTCUT_NAME)
    if icon_path and os.path.isfile(icon_path):
        icon_location = f"{os.path.abspath(icon_path)},0"
    else:
        icon_location = f"{target_exe},0"
    env = dict(os.environ)
    env.update({
        "PRECIADORES_SHORTCUT_PATH": shortcut_path,
        "PRECIADORES_SHORTCUT_TARGET": target_exe,
        "PRECIADORES_SHORTCUT_WORKDIR": os.path.dirname(target_exe),
        "PRECIADORES_SHORTCUT_ICON": icon_location,
    })
    runner = subprocess.run if runner is None else runner
    kwargs = {"env": env, "capture_output": True, "text": True, "timeout": 30}
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    result = runner(
        ["powershell.exe", "-NoProfile", "-NonInteractive",
         "-ExecutionPolicy", "Bypass", "-Command", _POWERSHELL_SCRIPT],
        **kwargs)
    if result.returncode != 0 or not os.path.isfile(shortcut_path):
        detail = (getattr(result, "stderr", "") or "").strip()
        raise OSError(
            f"No se creó el acceso directo en {shortcut_path}"
            + (f": {detail}" if detail else ""))
    return shortcut_path


def _read_marker(marker_path):
    try:
        with open(marker_path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def ensure_shortcut_on_first_run(target_exe, icon_path=None, marker_dir=None,
                                 desktop=None, runner=None, platform_name=None):
    """Primera ejecución de esta instalación: crea el acceso si falta.

    El marcador guarda a qué .exe apuntaba; si la carpeta se copia a otra
    compu o se mueve, la ruta cambia y se crea/actualiza en esa máquina.
    Si el usuario borra el acceso a propósito, no se le vuelve a crear en
    cada arranque. Si el acceso existe, se repara destino/icono.
    Devuelve la ruta creada/actualizada o None si no tocaba crearla.
    """
    platform_name = sys.platform if platform_name is None else platform_name
    if not platform_name.startswith("win"):
        return None
    target_exe = os.path.abspath(target_exe)
    marker_dir = marker_dir or os.path.dirname(target_exe)
    marker_path = os.path.join(marker_dir, MARKER_NAME)
    desktop = desktop or desktop_dir()
    if not desktop:
        raise OSError("No se encontró la carpeta del escritorio")
    shortcut_path = os.path.join(desktop, SHORTCUT_NAME)
    marker = _read_marker(marker_path)
    same_install = os.path.normcase(marker.get("target", "")) == \
        os.path.normcase(target_exe)
    if same_install and not os.path.isfile(shortcut_path):
        return None  # ya se creó una vez y el usuario lo borró
    created = ensure_desktop_shortcut(
        target_exe, icon_path=icon_path, desktop=desktop,
        runner=runner, platform_name=platform_name)
    try:
        with open(marker_path, "w", encoding="utf-8") as f:
            json.dump({"target": target_exe, "shortcut": created}, f)
    except OSError:
        pass  # sin marcador solo se reintentaría; el acceso ya quedó
    return created
