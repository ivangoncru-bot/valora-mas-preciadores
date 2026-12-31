# ValoraMás Preciadores v2.5.4

Generador de etiquetas de precio (preciadores) para Valora Más y Gigantes.
Importa inventario Excel/CSV, busca por ID/código, arma la lista y genera
PDF carta listo para imprimir y recortar.

## Tamaños de etiqueta

| Opción | Etiqueta | Por hoja carta |
|---|---|---|
| 1/8 | 90 × 60 mm | 8 (2×4) |
| 1/4 | 120 × 70 mm | 4 (2×2, horizontal) |
| 1/2 | 190 × 120 mm | 2 (1×2) |
| 1 | hoja completa (horizontal) | 1 |
| Joyería y Relojes | 30 × 50 mm colgante | 30 (6×5) |
| Colgante | 70 × 110 mm | 4 (2×2) |
| Celulares | 60 × 86 mm vertical | 9 (3×3) |
| Cómputo | 130 × 80 mm horizontal | 2 (1×2) |

La rejilla se centra en la hoja. Imprime al **100% / tamaño real**
(sin "ajustar a página") para que las medidas salgan exactas.

## Correr desde código (Windows)

```bat
py -m pip install -r requirements.txt
py main.py
```

## Compilar el .exe

```bat
py -m pip install -r requirements-dev.txt
py compilar.py
```

Queda en `dist\ValoraMas_Preciadores\ValoraMas_Preciadores.exe`.
Para distribuir/actualizar se comprime **toda** esa carpeta.

## Pruebas

```bat
py -m unittest discover -s tests -v
```

## Actualizaciones automáticas

Ver `ACTUALIZACIONES.md`. La configuración está en `update_config.json`
(manifiesto `version.json` en la rama main del repo
ivangoncru-bot/valora-mas-preciadores, leído desde raw.githubusercontent.com;
descarga desde GitHub Releases de ese repo con
SHA-256 obligatorio, respaldo y restauración si algo falla).

## Notas

- Un ID no encontrado **no** se agrega ni se imprime.
- **Sin certificado** (también `NORMAL`, `NO`, `NO TRAE` en tabla o en la
  columna Certificado del Excel/CSV) no suma certificado: el precio es el
  base y la etiqueta no dice que ya lo lleva (sin "con certificado", sin
  sello y sin "PROTEGE TU PATRIMONIO"). La caja izquierda que quedaba
  vacía ahora **ofrece agregarlo**: "AGREGA CERTIFICADO" con el precio
  total BÁSICO (+5%) y PREMIUM (+10%) y la aclaración "NO INCLUIDO ·
  PÍDELO EN CAJA", en todos los tamaños (en Cómputo va como franja bajo
  el precio). Valores válidos: `SIN CERTIFICADO`, `BASICO`, `PREMIUM`.
- **IDs duplicados metal/varios**: si el mismo ID viene en dos rubros se
  conservan ambos artículos. El rubro se lee de la columna `RUBRO`,
  `CATEGORÍA`, `TIPO` o `DEPARTAMENTO` (o del nombre de la hoja en Excel,
  p. ej. hojas Metal y Varios); si no viene, se infiere joyería/metal
  contra varios por el artículo. Solo se sobrescribe un ID repetido en
  el **mismo** rubro. Al buscar un ID duplicado el programa pregunta
  cuál etiquetar (la tabla muestra la columna Rubro); en pegado masivo
  los ambiguos no se agregan y se reportan al final, o se puede pegar
  `ID` y rubro separados por tabulador (ej. `83<TAB>METAL`).
- Precios en cero o con texto se rechazan antes de generar el PDF.
- El PDF se guarda en Documentos con fecha/hora, sin sobrescribir el anterior.
- `dropdown_options.json` y `update_config.json` junto al .exe se conservan
  al actualizar.

## Acceso directo

Al compilar con `py compilar.py` y en la primera ejecución del `.exe` se crea/actualiza `ValoraMas_Preciadores.lnk` en el escritorio real de Windows (incluido OneDrive/Escritorio), con el icono del programa y sin duplicar. Si lo borras, no se recrea en cada arranque; si copias la carpeta a otra compu, ahí sí se crea.
