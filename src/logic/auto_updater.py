"""Actualizador seguro de ValoraMas Preciadores.

Flujo:
1. Lee update_config.json (junto al .exe o empaquetado).
2. Descarga el manifiesto version.json por HTTPS con verificación SSL activa.
3. Solo acepta descargas HTTPS de hosts permitidos y exige SHA-256.
4. Valida el ZIP (sin rutas peligrosas ni enlaces) y que traiga el .exe.
5. Respalda los archivos que se van a reemplazar y deja un instalador
   PowerShell que espera a que la app cierre, copia, y si algo falla
   restaura el respaldo. Nunca borra la configuración del usuario.

Manifiesto esperado (ver ACTUALIZACIONES.md):
{
  "version": "2.5.5",
  "url": "https://github.com/ivangoncru-bot/valora-mas-preciadores/releases/download/v2.5.5/ValoraMas_Preciadores.zip",
  "sha256": "<64 caracteres hex del zip>",
  "notes": "Qué cambió"
}
"""
import hashlib
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime

from src.paths import app_dir, resource_path, user_config_path
from src.version import APP_NAME, APP_VERSION

DEFAULT_CONFIG = {
    "enabled": True,
    # Manifiesto en el repo GitHub ivangoncru-bot/valora-mas-preciadores (rama main).
    "manifest_url": "https://raw.githubusercontent.com/ivangoncru-bot/valora-mas-preciadores/main/version.json",
    "allowed_manifest_hosts": ["raw.githubusercontent.com"],
    "allowed_download_hosts": [
        "github.com",
        "objects.githubusercontent.com",
        "release-assets.githubusercontent.com",
    ],
    "require_sha256": True,
    "timeout_seconds": 10,
}
PRESERVE_FILES = {"dropdown_options.json", "update_config.json", "crash_report.log", "update_log.txt"}
MAX_MANIFEST_BYTES = 64 * 1024
MAX_ZIP_BYTES = 500 * 1024 * 1024
MAX_EXTRACTED_BYTES = 1024 * 1024 * 1024
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")


class UpdateError(Exception):
    pass


def load_config():
    config = dict(DEFAULT_CONFIG)
    for path in (user_config_path("update_config.json"), resource_path("update_config.json")):
        try:
            if os.path.exists(path):
                with open(path, encoding="utf-8") as fh:
                    loaded = json.load(fh)
                if isinstance(loaded, dict):
                    config.update(loaded)
                break
        except Exception:
            break
    return config


def parse_version(value):
    text = str(value or "").strip().lstrip("vV")
    parts = text.split(".")
    if not parts or any(not p.isdigit() for p in parts):
        raise UpdateError(f"Versión no válida en el manifiesto: {value!r}")
    return tuple(int(p) for p in parts)


def is_newer(remote, current=APP_VERSION):
    r, c = parse_version(remote), parse_version(current)
    size = max(len(r), len(c))
    return r + (0,) * (size - len(r)) > c + (0,) * (size - len(c))


def validate_https_url(url, allowed_hosts, what="descarga"):
    parsed = urllib.parse.urlparse(str(url or ""))
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not host:
        raise UpdateError(f"La URL de {what} debe ser HTTPS.")
    if parsed.username or parsed.password:
        raise UpdateError(f"La URL de {what} no debe traer credenciales.")
    allowed = {str(h).lower() for h in allowed_hosts or []}
    if allowed and host not in allowed:
        raise UpdateError(f"Host no permitido para {what}: {host}")
    return parsed.geturl()


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def __init__(self, allowed_hosts):
        self.allowed_hosts = allowed_hosts

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_https_url(newurl, self.allowed_hosts)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open(url, allowed_hosts, timeout):
    validate_https_url(url, allowed_hosts)
    context = ssl.create_default_context()  # verificación SSL ACTIVA
    opener = urllib.request.build_opener(
        urllib.request.HTTPSHandler(context=context),
        _SafeRedirectHandler(allowed_hosts),
    )
    req = urllib.request.Request(url, headers={"User-Agent": f"{APP_NAME}/{APP_VERSION}"})
    return opener.open(req, timeout=timeout)


def fetch_manifest(config=None):
    config = config or load_config()
    url = validate_https_url(config.get("manifest_url"), config.get("allowed_manifest_hosts"), "manifiesto")
    # Cache-busting sin romper URLs que ya traen query.
    sep = "&" if "?" in url else "?"
    with _open(f"{url}{sep}nocache={int(time.time())}", config.get("allowed_manifest_hosts"),
               int(config.get("timeout_seconds", 10))) as response:
        raw = response.read(MAX_MANIFEST_BYTES + 1)
    if len(raw) > MAX_MANIFEST_BYTES:
        raise UpdateError("El manifiesto de actualización es demasiado grande.")
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict):
        raise UpdateError("El manifiesto de actualización no es válido.")
    return validate_manifest(data, config)


def validate_manifest(data, config=None):
    config = config or load_config()
    version = str(data.get("version", "")).strip()
    parse_version(version)
    url = validate_https_url(data.get("url"), config.get("allowed_download_hosts"))
    sha = str(data.get("sha256", "")).strip().lower()
    if config.get("require_sha256", True) and not SHA256_RE.match(sha):
        raise UpdateError(
            "El manifiesto no trae un SHA-256 válido. Actualiza version.json "
            "con el campo \"sha256\" del zip (ver ACTUALIZACIONES.md)."
        )
    return {"version": version, "url": url, "sha256": sha,
            "notes": str(data.get("notes", ""))[:2000]}


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 256), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_package(manifest, config=None, progress=None):
    config = config or load_config()
    fd, zip_path = tempfile.mkstemp(prefix="valora_update_", suffix=".zip")
    os.close(fd)
    try:
        downloaded = 0
        with _open(manifest["url"], config.get("allowed_download_hosts"),
                   int(config.get("timeout_seconds", 30))) as response, \
                open(zip_path, "wb") as out:
            total = int(response.headers.get("Content-Length") or 0)
            while True:
                chunk = response.read(1024 * 128)
                if not chunk:
                    break
                downloaded += len(chunk)
                if downloaded > MAX_ZIP_BYTES:
                    raise UpdateError("El paquete de actualización es demasiado grande.")
                out.write(chunk)
                if progress:
                    progress(downloaded, total)
        if manifest.get("sha256") and sha256_file(zip_path) != manifest["sha256"]:
            raise UpdateError("El SHA-256 del paquete no coincide. No se instaló nada.")
        return zip_path
    except Exception:
        try:
            os.remove(zip_path)
        except OSError:
            pass
        raise


def _safe_member_name(name):
    normalized = name.replace("\\", "/")
    if normalized.startswith("/") or re.match(r"^[a-zA-Z]:", normalized):
        return None
    parts = [p for p in normalized.split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts):
        return None
    return "/".join(parts)


def extract_package(zip_path, dest_dir):
    """Extrae validando rutas/enlaces y devuelve la carpeta raíz del programa."""
    os.makedirs(dest_dir, exist_ok=True)
    total = 0
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            safe = _safe_member_name(info.filename)
            if safe is None:
                raise UpdateError(f"Ruta peligrosa dentro del zip: {info.filename}")
            mode = (info.external_attr >> 16) & 0o170000
            if mode == 0o120000:
                raise UpdateError("El zip de actualización contiene enlaces simbólicos.")
            total += info.file_size
            if total > MAX_EXTRACTED_BYTES:
                raise UpdateError("El paquete descomprimido es demasiado grande.")
            if not safe:
                continue
            target = os.path.join(dest_dir, *safe.split("/"))
            if info.is_dir():
                os.makedirs(target, exist_ok=True)
            else:
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with zf.open(info) as src, open(target, "wb") as out:
                    shutil.copyfileobj(src, out)
    # Raíz: carpeta única que contiene el .exe, o dest_dir si viene suelto.
    exe = f"{APP_NAME}.exe"
    if os.path.exists(os.path.join(dest_dir, exe)):
        return dest_dir
    for entry in sorted(os.listdir(dest_dir)):
        candidate = os.path.join(dest_dir, entry)
        if os.path.isdir(candidate) and os.path.exists(os.path.join(candidate, exe)):
            return candidate
    raise UpdateError(f"El paquete no contiene {exe}; no se instaló nada.")


def list_package_files(source_dir):
    files = []
    for root, _dirs, names in os.walk(source_dir):
        for name in names:
            full = os.path.join(root, name)
            rel = os.path.relpath(full, source_dir)
            if os.path.basename(rel) in PRESERVE_FILES and os.path.dirname(rel) == "":
                continue
            files.append(rel)
    return sorted(files)


def make_backup(source_dir, target_dir, backup_dir):
    """Respalda solo los archivos existentes que la actualización va a tocar."""
    os.makedirs(backup_dir, exist_ok=True)
    backed = []
    for rel in list_package_files(source_dir):
        current = os.path.join(target_dir, rel)
        if os.path.isfile(current):
            dest = os.path.join(backup_dir, rel)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copy2(current, dest)
            backed.append(rel)
    with open(os.path.join(backup_dir, "_respaldo.json"), "w", encoding="utf-8") as fh:
        json.dump({"fecha": datetime.now().isoformat(timespec="seconds"),
                   "version_anterior": APP_VERSION, "archivos": backed}, fh, indent=2)
    return backed


INSTALLER_PS1 = r'''
$ErrorActionPreference = "Stop"
$Source = $env:VALORA_UPDATE_SOURCE
$Target = $env:VALORA_UPDATE_TARGET
$Backup = $env:VALORA_UPDATE_BACKUP
$Exe    = $env:VALORA_UPDATE_EXE
$PidToWait = [int]$env:VALORA_UPDATE_PID
$Log = Join-Path $Target "update_log.txt"
function Log($m) { "$(Get-Date -Format s) $m" | Out-File -FilePath $Log -Append -Encoding utf8 }
try {
    Log "Esperando a que cierre la aplicacion (PID $PidToWait)..."
    try { Wait-Process -Id $PidToWait -Timeout 60 -ErrorAction Stop } catch { Log "La app ya cerro o no respondio; continuo." }
    Start-Sleep -Seconds 1
    Log "Copiando archivos nuevos desde $Source"
    Get-ChildItem -LiteralPath $Source -Recurse -File | ForEach-Object {
        $rel = $_.FullName.Substring($Source.Length).TrimStart("\")
        if ($rel -in @("dropdown_options.json","update_config.json","crash_report.log","update_log.txt")) { return }
        $dest = Join-Path $Target $rel
        $dir = Split-Path $dest -Parent
        if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
        Copy-Item -LiteralPath $_.FullName -Destination $dest -Force
    }
    Log "Actualizacion completada. Respaldo en $Backup"
} catch {
    Log "ERROR: $($_.Exception.Message). Restaurando respaldo..."
    try {
        Get-ChildItem -LiteralPath $Backup -Recurse -File | Where-Object { $_.Name -ne "_respaldo.json" } | ForEach-Object {
            $rel = $_.FullName.Substring($Backup.Length).TrimStart("\")
            $dest = Join-Path $Target $rel
            $dir = Split-Path $dest -Parent
            if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
            Copy-Item -LiteralPath $_.FullName -Destination $dest -Force
        }
        Log "Respaldo restaurado."
    } catch { Log "ERROR al restaurar: $($_.Exception.Message)" }
}
Start-Process -FilePath $Exe -WorkingDirectory $Target
'''


def launch_installer(source_dir, target_dir, backup_dir, exe_path):
    fd, script = tempfile.mkstemp(prefix="valora_update_", suffix=".ps1")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(INSTALLER_PS1)
    env = dict(os.environ,
               VALORA_UPDATE_SOURCE=os.path.abspath(source_dir),
               VALORA_UPDATE_TARGET=os.path.abspath(target_dir),
               VALORA_UPDATE_BACKUP=os.path.abspath(backup_dir),
               VALORA_UPDATE_EXE=os.path.abspath(exe_path),
               VALORA_UPDATE_PID=str(os.getpid()))
    subprocess.Popen(
        ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script],
        env=env, creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
    )
    return script


def _log(message):
    try:
        with open(os.path.join(app_dir(), "update_log.txt"), "a", encoding="utf-8") as fh:
            fh.write(f"{datetime.now().isoformat(timespec='seconds')} {message}\n")
    except OSError:
        pass


def check_and_update(parent=None, interactive=True):
    """Revisa actualizaciones. Sin internet/manifiesto inválido: silencio + log.

    Devuelve: 'disabled' | 'up-to-date' | 'declined' | 'installing' | 'error'
    """
    config = load_config()
    if not config.get("enabled", True):
        return "disabled"
    if not getattr(sys, "frozen", False):
        return "disabled"  # en código fuente no se auto-reemplaza nada
    try:
        manifest = fetch_manifest(config)
    except Exception as exc:  # sin red, GitHub caído, manifiesto viejo sin sha256...
        _log(f"Revisión de actualización sin resultado: {exc}")
        return "error"
    if not is_newer(manifest["version"]):
        return "up-to-date"

    if interactive:
        from tkinter import messagebox
        notes = f"\n\n{manifest['notes']}" if manifest["notes"] else ""
        if not messagebox.askyesno(
                "Actualización disponible",
                f"Hay una nueva versión {manifest['version']} "
                f"(tienes {APP_VERSION}).{notes}\n\n¿Actualizar ahora?",
                parent=parent):
            return "declined"
    try:
        _perform_update(manifest, config, parent=parent)
        return "installing"
    except Exception as exc:
        _log(f"Actualización fallida: {exc}")
        if interactive:
            from tkinter import messagebox
            messagebox.showerror("Actualización",
                                 f"No se pudo actualizar y no se modificó el programa.\n\n{exc}",
                                 parent=parent)
        return "error"


def _perform_update(manifest, config, parent=None):
    zip_path = download_package(manifest, config)
    work_dir = tempfile.mkdtemp(prefix="valora_update_")
    try:
        source_dir = extract_package(zip_path, os.path.join(work_dir, "extracted"))
        target_dir = app_dir()
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_dir = os.path.join(target_dir, f"_respaldo_{APP_VERSION}_{stamp}")
        make_backup(source_dir, target_dir, backup_dir)
        launch_installer(source_dir, target_dir, backup_dir, sys.executable)
    finally:
        try:
            os.remove(zip_path)
        except OSError:
            pass
    # El instalador espera a que este proceso cierre y luego reinicia la app.
    if parent is not None:
        try:
            parent.destroy()
        except Exception:
            pass
    os._exit(0)
