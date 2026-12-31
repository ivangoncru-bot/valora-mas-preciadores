# Cómo publicar una actualización

El programa ya trae el actualizador. Solo falta que cada versión nueva se
publique así (una sola vez por versión):

## 1. Sube la versión en el código

En `src/version.py` cambia `APP_VERSION` (ej. `"2.5.6"`), compila con
`py compilar.py` y comprime **toda** la carpeta
`dist\ValoraMas_Preciadores` en un zip. El zip debe traer
`ValoraMas_Preciadores.exe` en la raíz o dentro de una sola carpeta.

## 2. Sube el zip a GitHub Releases

En el repo **ivangoncru-bot/valora-mas-preciadores**: **Releases → Draft a new release**, etiqueta
`v2.5.6`, adjunta el zip y publica. Copia la URL de descarga del zip
(queda como `https://github.com/ivangoncru-bot/valora-mas-preciadores/releases/download/v2.5.6/ValoraMas_Preciadores.zip`).

> Si el repo es privado, la descarga sin sesión no funcionará; debe ser
> público o usar otro host HTTPS y agregarlo a
> `allowed_download_hosts` en `update_config.json`.

## 3. Genera y sube el manifiesto

```bat
py generar_manifiesto.py ValoraMas_Preciadores.zip https://github.com/ivangoncru-bot/valora-mas-preciadores/releases/download/v2.5.6/ValoraMas_Preciadores.zip "Qué cambió en esta versión"
```

Eso crea `version.json` con versión, URL y **SHA-256** del zip.
Sube ese `version.json` a la raíz de la rama `main` del repo
**ivangoncru-bot/valora-mas-preciadores**; el programa lo lee de:
`https://raw.githubusercontent.com/ivangoncru-bot/valora-mas-preciadores/main/version.json`

Ejemplo de manifiesto válido:

```json
{
  "version": "2.5.6",
  "url": "https://github.com/ivangoncru-bot/valora-mas-preciadores/releases/download/v2.5.6/ValoraMas_Preciadores.zip",
  "sha256": "<64 caracteres hex que genera generar_manifiesto.py>",
  "notes": "Correcciones de etiquetas"
}
```

## Qué hace el programa al abrir

1. Lee `update_config.json` y baja el manifiesto por HTTPS **con
   verificación SSL activa**. Sin internet o con manifiesto inválido,
   abre normal y solo deja nota en `update_log.txt`.
2. Si hay versión mayor, pregunta si actualizar.
3. Descarga solo de hosts permitidos (`github.com` y su CDN de releases),
   verifica el **SHA-256** y que el zip no traiga rutas peligrosas.
4. Respalda los archivos a reemplazar en `_respaldo_<versión>_<fecha>`
   junto al .exe, sin tocar `dropdown_options.json` ni
   `update_config.json`.
5. Cierra, copia, reinicia. Si la copia falla, restaura el respaldo y
   deja el detalle en `update_log.txt`.

## Importante

- El manifiesto viejo (solo `version` y `url`, sin `sha256`) ya **no**
  se acepta: hay que agregarle el `sha256` una vez con el paso 3.
- El `version.json` entregado con v2.5.6 apunta al asset
  `v2.5.6/ValoraMas_Preciadores.zip` y su `sha256` es el del zip fuente
  entregado en `your_files` (`ValoraMas_Preciadores-v2.5.6.zip`, idéntico
  a `ValoraMas_Preciadores.zip`): si se publica ese zip como asset hay
  que subirlo **exacto, sin recomprimir**, o el hash no coincidirá.
  Ojo: ese zip es de código fuente (no trae .exe), sirve para instalación
  manual/compilar. Para que la actualización automática desde v2.5.2
  funcione, el asset del release debe ser el zip **compilado** con el
  .exe (paso 1) y hay que regenerar `version.json` con el hash de ese
  zip compilado (paso 3) antes de subir el manifiesto a `main`.
- Para apagar el actualizador en una máquina: en su
  `update_config.json` pon `"enabled": false`.
- La primera instalación en cada sucursal es manual
  (instalar con el instalador Inno Setup o copiar la carpeta compilada); de ahí en adelante actualiza solo.


## Instalador vs actualización automática

El instalador (`dist\installer\ValoraMas_Preciadores-Setup-<versión>.exe`, generado por `py compilar.py` si Inno Setup 6 está instalado) es para primera instalación en sucursales, sin administrador, en `%LOCALAPPDATA%\Programs\ValoraMas_Preciadores` (carpeta escribible, compatible con el actualizador). El actualizador sigue descargando el zip compilado de la carpeta dist desde GitHub Releases y conserva la configuración.
