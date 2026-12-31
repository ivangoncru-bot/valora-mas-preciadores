import csv
import re
import unicodedata
from io import StringIO

try:
    import pandas as pd
except ImportError:
    pd = None

from src.logic.financial_calculator import normalize_certificate, parse_price

EMPTY_VALUES = {"", "NAN", "NONE", "NULL", "N/A", "NA"}

# Columnas que dicen a qué rubro pertenece la prenda. El mismo ID puede
# existir en metal (joyería) y en varios: son artículos distintos y la
# importación debe conservar ambos, no sobrescribir uno con el otro.
RUBRO_COLUMNS = ("RUBRO", "DEPARTAMENTO", "CATEGORÍA", "CATEGORIA",
                 "TIPO DE ARTÍCULO", "TIPO DE ARTICULO", "TIPO DE PRENDA",
                 "CLASIFICACIÓN", "CLASIFICACION", "SECCIÓN", "SECCION",
                 "ÁREA", "AREA", "LÍNEA", "LINEA", "TIPO")
ID_COLUMNS = ("ID PRENDA", "CÓDIGO", "CODIGO", "ID", "NO. CONTRATO",
              "NO CONTRATO", "CONTRATO")
PRICE_COLUMNS = ("PRECIO V.", "PRECIO VENTA", "PRECIO DE VENTA", "PRECIO")
ARTICLE_COLUMNS = ("DESCRIPCIÓN", "DESCRIPCION", "PRENDA", "ARTÍCULO",
                   "ARTICULO")

_METAL_WORDS = ("METAL", "JOYERIA", "JOYA", "ALHAJA", "ORO", "PLATA",
                "KILAT", "10K", "14K", "18K", "22K", "24K", "ANILLO",
                "ARGOLLA", "CHURUMBELA", "CADENA", "PULSERA", "ESCLAVA",
                "ARETE", "DIJE", "MEDALLA", "COLLAR", "GARGANTILLA",
                "TOBILLERA", "BROCHE", "LINGOTE")
_VARIOS_WORDS = ("VARIOS", "GENERAL", "ELECTRONICA", "ELECTRODOMESTICO",
                 "CELULAR", "TELEFONO", "COMPUTO", "LAPTOP", "PANTALLA",
                 "TELEVISION", "HERRAMIENTA", "MUEBLE", "LINEA BLANCA",
                 "VIDEOJUEGO", "CONSOLA", "BICICLETA", "MOTOCICLETA",
                 "RELOJ", "DEPORTE", "JUGUETE", "INSTRUMENTO")


def clean_text(value, default=""):
    text = "" if value is None else str(value).strip()
    return default if text.upper() in EMPTY_VALUES else text


def normalize_id(value):
    text = clean_text(value)
    if re.fullmatch(r"\d+\.0+", text):
        text = text.split(".")[0]
    return text


def _fold(value):
    """Mayúsculas sin acentos, para comparar rubros/categorías."""
    text = unicodedata.normalize("NFKD", clean_text(value))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", text.upper()).strip()


def classify_rubro(raw_rubro="", article="", brand="", model="",
                   kilataje="", category=""):
    """Devuelve (clave, etiqueta) del rubro de una prenda.

    Con columna rubro/categoría/tipo/departamento manda ese valor:
    sinónimos de metal/joyería se agrupan en METAL, los de mercancía
    general en VARIOS y cualquier otra categoría conserva su nombre
    (DEPORTES y JUGUETES con el mismo ID también son dos artículos).
    Sin columna se infiere: kilataje o artículo de joyería -> METAL,
    todo lo demás -> VARIOS.
    """
    raw = _fold(raw_rubro) or _fold(category)
    if raw in ("NORMAL", "BASICO", "PREMIUM", "SIN CERTIFICADO",
               "CON CERTIFICADO", "CERTIFICADO BASICO",
               "CERTIFICADO PREMIUM"):
        # Una columna TIPO de venta/certificado no es un rubro.
        raw = ""
    if raw:
        if any(word in raw for word in _METAL_WORDS):
            return "METAL", "METAL"
        if any(word in raw for word in _VARIOS_WORDS):
            return "VARIOS", "VARIOS"
        return raw, clean_text(raw_rubro or category).upper()
    if clean_text(kilataje):
        return "METAL", "METAL"
    classifier = _fold(f"{article} {brand} {model}")
    strong_metal = ("ORO", "PLATA", "KILAT", "JOYA", "ALHAJA",
                    "10K", "14K", "18K", "22K", "24K")
    if any(word in classifier for word in strong_metal):
        return "METAL", "METAL"
    if any(word in classifier for word in _VARIOS_WORDS + ("DEPORTIV",)):
        # "CADENA DE BICICLETA" es varios aunque diga cadena.
        return "VARIOS", "VARIOS"
    if any(word in classifier for word in _METAL_WORDS):
        return "METAL", "METAL"
    return "VARIOS", "VARIOS"


def rubro_matches(item, rubro_hint):
    """True si el artículo es del rubro pedido (acepta sinónimos)."""
    hint = _fold(rubro_hint)
    if not hint:
        return False
    if hint in (_fold(item.get("rubro_key")), _fold(item.get("rubro")),
                _fold(item.get("category"))):
        return True
    # Sinónimos solo para los dos rubros grandes: pedir "DEPORTES" no
    # debe devolver cualquier artículo de VARIOS.
    if item.get("rubro_key") == "METAL" and any(
            word in hint for word in ("METAL", "JOYERIA", "JOYA", "ALHAJA")):
        return True
    if item.get("rubro_key") == "VARIOS" and hint in (
            "VARIOS", "GENERAL", "MERCANCIA GENERAL"):
        return True
    return False


class DatabaseManager:
    """Importa inventario CSV/Excel sin perder la base anterior si falla.

    Un mismo ID puede venir dos veces en rubros distintos (metal y
    varios): se conservan ambos artículos. Solo se sobrescribe cuando
    se repite el ID *en el mismo rubro* (la fila más reciente manda,
    como antes).
    """

    def __init__(self):
        # Compatibilidad: id -> primer artículo con ese ID. Para IDs
        # duplicados hay que usar get_item_candidates()/get_item_data()
        # con rubro; inventory solo no alcanza a representarlos.
        self.inventory = {}
        self.inventory_by_id = {}   # id -> [artículos, uno por rubro]
        self.inventory_items = []   # todos los artículos conservados
        self._positions = {}        # (id, rubro_key) -> índice en items
        self.is_loaded = False
        self.last_summary = {}

    # -- carga ---------------------------------------------------------
    def load_file(self, filepath):
        previous = (self.inventory, self.inventory_by_id,
                    self.inventory_items, self._positions, self.is_loaded)
        self.inventory, self.inventory_by_id = {}, {}
        self.inventory_items, self._positions = [], {}
        self.last_summary = {"leidos": 0, "cargados": 0, "duplicados": 0,
                             "duplicados_conservados": 0,
                             "duplicados_mismo_rubro": 0,
                             "ids_duplicados": 0,
                             "sin_precio": 0, "omitidos": 0}
        try:
            if str(filepath).lower().endswith((".xls", ".xlsx")):
                if pd is None:
                    raise ImportError("La librería pandas no está instalada.")
                count = self._load_smart_excel(filepath)
            else:
                count = self._load_valora_csv(filepath)
        except Exception as exc:
            print(f"Error general al leer el archivo: {exc}")
            count = -1
        if count <= 0:
            # Un archivo malo/vacío no destruye la base que ya estaba cargada.
            (self.inventory, self.inventory_by_id, self.inventory_items,
             self._positions, self.is_loaded) = previous
            return count
        self.is_loaded = True
        self.last_summary["cargados"] = len(self.inventory_items)
        self.last_summary["ids_duplicados"] = sum(
            1 for items in self.inventory_by_id.values() if len(items) > 1)
        return len(self.inventory_items)

    def _add_row(self, item_id, fields):
        self.last_summary["leidos"] += 1
        item_id = normalize_id(item_id)
        if not item_id:
            self.last_summary["omitidos"] += 1
            return
        try:
            price = float(parse_price(fields.get("price", 0)))
        except ValueError:
            self.last_summary["sin_precio"] += 1
            return
        raw_cert = fields.get("certificate")
        try:
            # Vacío = no venía en el archivo; manda el panel al agregar.
            certificate = normalize_certificate(raw_cert) if clean_text(raw_cert) else ""
        except ValueError:
            self.last_summary["omitidos"] += 1
            return
        article = clean_text(fields.get("article"), "ARTÍCULO")
        brand = clean_text(fields.get("brand"), "SIN MARCA")
        model = clean_text(fields.get("model"), "S/M")
        category = clean_text(fields.get("category"))
        rubro_key, rubro_label = classify_rubro(
            fields.get("rubro") or fields.get("sheet_rubro"),
            article=article, brand=brand, model=model,
            kilataje=fields.get("kilataje"), category=category)
        is_jewelry = rubro_key == "METAL"
        item = {
            "item_id": item_id,
            "article": article,
            "brand": brand,
            "model": model[:25],
            "price": price,
            "kilataje": clean_text(fields.get("kilataje")) if is_jewelry else "",
            "peso": clean_text(fields.get("peso")) if is_jewelry else "",
            "ram": clean_text(fields.get("ram")),
            "rom": clean_text(fields.get("rom")),
            "processor": clean_text(fields.get("processor")),
            "company": clean_text(fields.get("company")),
            "certificate": certificate,
            "rubro": rubro_label,
            "rubro_key": rubro_key,
            "category": category,
        }
        candidates = self.inventory_by_id.setdefault(item_id, [])
        if candidates:
            self.last_summary["duplicados"] += 1
        for index, existing in enumerate(candidates):
            if existing["rubro_key"] == rubro_key:
                # Mismo ID y mismo rubro: es el mismo artículo, la fila
                # más reciente actualiza precio/datos (como antes).
                candidates[index] = item
                self.inventory_items[self._positions[(item_id, rubro_key)]] = item
                self.last_summary["duplicados_mismo_rubro"] += 1
                break
        else:
            if candidates:
                # Mismo ID, otro rubro (metal vs varios): se conserva.
                self.last_summary["duplicados_conservados"] += 1
            self._positions[(item_id, rubro_key)] = len(self.inventory_items)
            self.inventory_items.append(item)
            candidates.append(item)
        self.inventory[item_id] = candidates[0]

    @staticmethod
    def _pick(row, *names):
        for name in names:
            if name in row and clean_text(row.get(name)):
                return row.get(name)
        return ""

    def _row_fields(self, row, sheet_rubro=""):
        return {
            "price": self._pick(row, *PRICE_COLUMNS),
            "article": self._pick(row, *ARTICLE_COLUMNS),
            "brand": row.get("MARCA"), "model": row.get("MODELO"),
            "category": self._pick(row, "CATEGORÍA", "CATEGORIA"),
            "rubro": self._pick(row, *RUBRO_COLUMNS),
            "sheet_rubro": sheet_rubro,
            "kilataje": self._pick(row, "KT.", "KT", "KILATAJE"),
            "peso": row.get("PESO"),
            "ram": row.get("RAM"),
            "rom": self._pick(row, "ROM", "ALMACENAMIENTO"),
            "processor": row.get("PROCESADOR"),
            "company": self._pick(row, "COMPAÑÍA", "COMPANIA"),
            "certificate": self._pick(row, "CERTIFICADO", "TIPO DE CERTIFICADO",
                                      "TIPO CERTIFICADO", "CON CERTIFICADO"),
        }

    # -- Excel (una o varias hojas: p. ej. Metal y Varios) -------------
    def _load_smart_excel(self, filepath):
        book = pd.ExcelFile(filepath)
        sheets = []
        for sheet_name in book.sheet_names:
            preview = pd.read_excel(book, sheet_name=sheet_name, nrows=30, header=None, dtype=str)
            header_idx = self._find_header_row(preview)
            if header_idx is not None:
                sheets.append((sheet_name, header_idx))
        if not sheets:
            # Sin encabezado reconocible se intenta la primera hoja,
            # igual que antes; si no trae artículos válidos, load_file
            # conserva la base anterior.
            sheets = [(book.sheet_names[0], 0)]
        try:
            return self._read_excel_sheets(book, sheets)
        finally:
            book.close()

    def _read_excel_sheets(self, book, sheets):
        for sheet_name, header_idx in sheets:
            df = pd.read_excel(book, sheet_name=sheet_name, header=header_idx, dtype=str)
            df.columns = [clean_text(c).upper() for c in df.columns]
            # El nombre de la hoja solo sirve de rubro si dice algo
            # (Metal/Joyería/Varios); "Hoja1" no clasifica nada y
            # entonces manda la columna o la inferencia por artículo.
            folded_sheet = _fold(sheet_name)
            known_rubro_sheet = any(
                word in folded_sheet for word in _METAL_WORDS + _VARIOS_WORDS)
            sheet_rubro = sheet_name if (
                (len(sheets) > 1 or known_rubro_sheet)
                and folded_sheet not in ("", "DATOS", "INVENTARIO", "PRECIADORES")
                and not re.fullmatch(r"(HOJA|SHEET) ?\d+", folded_sheet)
            ) else ""
            for _, series in df.iterrows():
                row = series.to_dict()
                self._add_row(self._pick(row, *ID_COLUMNS),
                              self._row_fields(row, sheet_rubro))
        return len(self.inventory_items)

    @staticmethod
    def _find_header_row(preview):
        id_keys = set(ID_COLUMNS)
        price_keys = set(PRICE_COLUMNS)
        for i, row in preview.iterrows():
            vals = {clean_text(x).upper() for x in row.values}
            if vals & id_keys and vals & price_keys:
                return int(i)
        # Compatibilidad: encabezado solo con ID (precio se valida fila
        # a fila y las filas sin precio se cuentan, no se cargan).
        for i, row in preview.iterrows():
            vals = {clean_text(x).upper() for x in row.values}
            if vals & id_keys:
                return int(i)
        return None

    # -- CSV ------------------------------------------------------------
    def _load_valora_csv(self, filepath):
        raw = None
        for encoding in ("utf-8-sig", "cp1252"):
            try:
                with open(filepath, encoding=encoding) as fh:
                    raw = fh.read()
                break
            except UnicodeDecodeError:
                continue
        if raw is None:
            raise ValueError("No se pudo leer el CSV (codificación no reconocida).")
        lines = raw.splitlines()
        header_idx = next((i for i, line in enumerate(lines)
                           if any(k in line.upper() for k in
                                  ("ID PRENDA", "PRECIO", "MARCA", "RUBRO",
                                   "CÓDIGO", "CODIGO"))), 0)
        sample = "\n".join(lines[header_idx:header_idx + 5])
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(StringIO("\n".join(lines[header_idx:])), dialect=dialect)
        for raw_row in reader:
            row = {clean_text(k).upper().replace('"', ""): v
                   for k, v in raw_row.items() if k is not None}
            self._add_row(self._pick(row, *ID_COLUMNS), self._row_fields(row))
        return len(self.inventory_items)

    # -- búsqueda ---------------------------------------------------------
    def get_item_candidates(self, item_id):
        """Todos los artículos con ese ID (uno por rubro), en orden de carga."""
        return list(self.inventory_by_id.get(normalize_id(item_id), []))

    # Alias descriptivo para quien busque por nombre evidente.
    get_items_by_id = get_item_candidates

    def has_duplicate_id(self, item_id):
        return len(self.get_item_candidates(item_id)) > 1

    def get_item_data(self, item_id, rubro=None, category=None):
        """Artículo de un ID, compatible con el uso anterior.

        - ID único: devuelve su artículo (como siempre).
        - ID duplicado con rubro/categoría: devuelve el de ese rubro.
        - ID duplicado sin rubro: devuelve None a propósito, para que
          nadie imprima el artículo equivocado; hay que preguntar cuál
          con get_item_candidates() (la UI ya lo hace).
        - ID inexistente: None.
        """
        candidates = self.get_item_candidates(item_id)
        if not candidates:
            return None
        hint = rubro or category
        if hint:
            for item in candidates:
                if rubro_matches(item, hint):
                    return item
            return None
        if len(candidates) == 1:
            return candidates[0]
        return None
