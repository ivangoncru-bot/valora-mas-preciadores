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
    """Configuración editable: junto al .exe; si no existe, la empaquetada."""
    local = os.path.join(app_dir(), filename)
    if os.path.exists(local) or not getattr(sys, "frozen", False):
        return local
    return resource_path(filename)
