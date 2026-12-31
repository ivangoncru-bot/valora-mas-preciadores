import csv
import os
import re
from io import StringIO

try:
    import pandas as pd
except ImportError:
    pd = None

from src.logic.financial_calculator import normalize_certificate, parse_price

EMPTY_VALUES = {"", "NAN", "NONE", "NULL", "N/A", "NA"}


def clean_text(value, default=""):
    text = "" if value is None else str(value).strip()
    return default if text.upper() in EMPTY_VALUES else text


def normalize_id(value):
    text = clean_text(value)
    if re.fullmatch(r"\d+\.0+", text):
        text = text.split(".")[0]
    return text


class DatabaseManager:
    """Importa inventario CSV/Excel sin perder la base anterior si falla."""

    def __init__(self):
        self.inventory = {}
        self.is_loaded = False
        self.last_summary = {}

    def load_file(self, filepath):
        previous, previous_loaded = self.inventory, self.is_loaded
        self.inventory = {}
        self.last_summary = {"leidos": 0, "cargados": 0, "duplicados": 0,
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
            self.inventory, self.is_loaded = previous, previous_loaded
            return count
        self.is_loaded = True
        self.last_summary["cargados"] = len(self.inventory)
        return len(self.inventory)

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
        if item_id in self.inventory:
            self.last_summary["duplicados"] += 1
        article = clean_text(fields.get("article"), "ARTÍCULO")
        model = clean_text(fields.get("model"), "S/M")
        classifier = f"{article} {fields.get('category','')} {model}".upper()
        is_jewelry = any(k in classifier for k in
                         ("ORO", "KILAT", "ALHAJA", "JOYA", "PLATA",
                          "10K", "14K", "18K", "22K", "24K"))
        self.inventory[item_id] = {
            "article": article,
            "brand": clean_text(fields.get("brand"), "SIN MARCA"),
            "model": model[:25],
            "price": price,
            "kilataje": clean_text(fields.get("kilataje")) if is_jewelry else "",
            "peso": clean_text(fields.get("peso")) if is_jewelry else "",
            "ram": clean_text(fields.get("ram")),
            "rom": clean_text(fields.get("rom")),
            "processor": clean_text(fields.get("processor")),
            "company": clean_text(fields.get("company")),
            "certificate": certificate,
        }

    @staticmethod
    def _pick(row, *names):
        for name in names:
            if name in row and clean_text(row.get(name)):
                return row.get(name)
        return ""

    def _load_smart_excel(self, filepath):
        preview = pd.read_excel(filepath, nrows=30, header=None, dtype=str)
        header_idx = 0
        keys = {"CÓDIGO", "CODIGO", "NO. CONTRATO", "ID PRENDA", "ID"}
        for i, row in preview.iterrows():
            vals = {clean_text(x).upper() for x in row.values}
            if vals & keys:
                header_idx = int(i)
                break
        df = pd.read_excel(filepath, header=header_idx, dtype=str)
        df.columns = [clean_text(c).upper() for c in df.columns]
        for _, series in df.iterrows():
            row = series.to_dict()
            self._add_row(self._pick(row, "ID PRENDA", "CÓDIGO", "CODIGO", "ID", "NO. CONTRATO"), {
                "price": self._pick(row, "PRECIO V.", "PRECIO"),
                "article": self._pick(row, "DESCRIPCIÓN", "DESCRIPCION", "PRENDA"),
                "brand": row.get("MARCA"), "model": row.get("MODELO"),
                "category": row.get("CATEGORÍA", row.get("CATEGORIA", "")),
                "kilataje": self._pick(row, "KT.", "KILATAJE"), "peso": row.get("PESO"),
                "ram": row.get("RAM"), "rom": self._pick(row, "ROM", "ALMACENAMIENTO"),
                "processor": row.get("PROCESADOR"),
                "company": self._pick(row, "COMPAÑÍA", "COMPANIA"),
                "certificate": self._pick(row, "CERTIFICADO", "TIPO DE CERTIFICADO",
                                          "TIPO CERTIFICADO", "CON CERTIFICADO"),
            })
        return len(self.inventory)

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
                           if any(k in line.upper() for k in ("ID PRENDA", "PRECIO", "MARCA"))), 0)
        sample = "\n".join(lines[header_idx:header_idx + 5])
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(StringIO("\n".join(lines[header_idx:])), dialect=dialect)
        for raw_row in reader:
            row = {clean_text(k).upper().replace('"', ""): v
                   for k, v in raw_row.items() if k is not None}
            self._add_row(self._pick(row, "ID PRENDA", "ID"), {
                "price": row.get("PRECIO"),
                "article": self._pick(row, "DESCRIPCIÓN", "DESCRIPCION", "PRENDA"),
                "brand": row.get("MARCA"), "model": row.get("MODELO"),
                "category": row.get("CATEGORÍA", row.get("CATEGORIA", "")),
                "kilataje": row.get("KILATAJE"), "peso": row.get("PESO"),
                "ram": row.get("RAM"), "rom": self._pick(row, "ROM", "ALMACENAMIENTO"),
                "processor": row.get("PROCESADOR"),
                "company": self._pick(row, "COMPAÑÍA", "COMPANIA"),
                "certificate": self._pick(row, "CERTIFICADO", "TIPO DE CERTIFICADO",
                                          "TIPO CERTIFICADO", "CON CERTIFICADO"),
            })
        return len(self.inventory)

    def get_item_data(self, item_id):
        return self.inventory.get(normalize_id(item_id))
