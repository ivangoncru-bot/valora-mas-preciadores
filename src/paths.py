import os
import sys


def project_root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def app_dir():
    """Carpeta editable de la instalación (junto al .exe en modo frozen)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return project_root()


def resource_path(relative_path):
    """Recurso empaquetado: _MEIPASS en PyInstaller, raíz del proyecto en código."""
    if getattr(sys, "frozen", False):
        # En --onedir los datos quedan junto al ejecutable/_internal según versión.
        candidates = [
            getattr(sys, "_MEIPASS", ""),
            app_dir(),
            os.path.join(app_dir(), "_internal"),
        ]
        for base in candidates:
            if base:
                candidate = os.path.join(base, relative_path)
                if os.path.exists(candidate):
                    return candidate
        return os.path.join(candidates[0] or app_dir(), relative_path)
    return os.path.join(project_root(), relative_path)


def user_config_path(filename):
    """Configuración editable junto al .exe; copia la empaquetada la primera vez."""
    local = os.path.join(app_dir(), filename)
    if os.path.exists(local) or not getattr(sys, "frozen", False):
        return local
    packaged = resource_path(filename)
    try:
        import shutil
        shutil.copyfile(packaged, local)
        return local
    except OSError:
        return packaged


def _windows_documents_dir():
    """Documentos real de Windows, incluso redirigido a OneDrive."""
    try:
        import ctypes
        from ctypes import wintypes
        class GUID(ctypes.Structure):
            _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                        ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]
        # FOLDERID_Documents {FDD39AD0-238F-46AF-ADB4-6C85480369C7}
        guid = GUID(0xFDD39AD0, 0x238F, 0x46AF,
                    (ctypes.c_ubyte * 8)(0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7))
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


def documents_dir():
    """Primera carpeta de salida escribible: Documentos, junto al exe, temporal."""
    candidates = []
    if sys.platform.startswith("win"):
        candidates.append(_windows_documents_dir())
        onedrive = os.environ.get("OneDrive") or os.environ.get("OneDriveConsumer")
        if onedrive:
            candidates += [os.path.join(onedrive, "Documents"),
                           os.path.join(onedrive, "Documentos")]
    home = os.path.expanduser("~")
    candidates += [os.path.join(home, "Documents"), os.path.join(home, "Documentos"),
                   os.path.join(app_dir(), "PDFs")]
    import tempfile
    candidates.append(os.path.join(tempfile.gettempdir(), "ValoraMas_Preciadores"))
    for candidate in candidates:
        if not candidate:
            continue
        try:
            os.makedirs(candidate, exist_ok=True)
            probe = os.path.join(candidate, ".preciadores_write_test")
            with open(probe, "w", encoding="utf-8") as f:
                f.write("ok")
            os.remove(probe)
            return candidate
        except OSError:
            continue
    return app_dir()
