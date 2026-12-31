# ValoraMás Preciadores v2.5.2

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
  columna Certificado del Excel/CSV) no suma certificado y la etiqueta no
  dice "con certificado", ni muestra sello, "PROTEGE TU PATRIMONIO" ni
  precios BÁSICO/PREMIUM. Valores válidos: `SIN CERTIFICADO`, `BASICO`,
  `PREMIUM`.
- Precios en cero o con texto se rechazan antes de generar el PDF.
- El PDF se guarda en Documentos con fecha/hora, sin sobrescribir el anterior.
- `dropdown_options.json` y `update_config.json` junto al .exe se conservan
  al actualizar.
