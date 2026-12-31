import csv
import hashlib
import json
import os
import re
import sys
import tempfile
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.data.database_manager import DatabaseManager
from src.logic import auto_updater as up
from src.logic.financial_calculator import (
    FinancialCalculator, normalize_certificate, parse_price)

ITEM = {"item_id": "12345", "article": "LAPTOP", "brand": "HP",
        "model": "PAVILION 15", "price": 8500, "ram": "16 GB",
        "rom": "512 GB", "processor": "CORE I5", "company": "LIBERADO",
        "certificate": "PREMIUM", "kilataje": "", "peso": ""}


class TestPrecios(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(str(parse_price("$1,234.50")), "1234.50")
        for bad in (0, -5, "", "abc", None):
            with self.assertRaises(ValueError):
                parse_price(bad)

    def test_calculo_suma_exacta(self):
        for price in (999.99, 3000, 3000.01, 6000, 12345.67):
            for cert in ("NORMAL", "BASICO", "PREMIUM", "SIN CERTIFICADO"):
                d = FinancialCalculator.calculate_tag_data(price, cert)
                total = d["downpayment"] + d["weekly_payment"] * (d["weeks"] - 1) + d["last_payment"]
                self.assertAlmostEqual(total, d["final_price"], places=2)

    def test_cert_invalido(self):
        with self.assertRaises(ValueError):
            FinancialCalculator.calculate_tag_data(1000, "ORO")
        # Ambiguo: no debe imprimirse como si llevara certificado.
        with self.assertRaises(ValueError):
            normalize_certificate("CON CERTIFICADO")

    def test_sin_certificado_aliases_no_suma(self):
        for cert in ("SIN CERTIFICADO", "NORMAL", "No trae", "NO", "SIN",
                     "Normal (SIN Certificado)", "", None, False):
            self.assertEqual(normalize_certificate(cert), "SIN CERTIFICADO")
            d = FinancialCalculator.calculate_tag_data(1000, cert)
            self.assertEqual(d["final_price"], 1000.0)
            self.assertFalse(d["has_certificate"])
        self.assertEqual(normalize_certificate("BÁSICO"), "BASICO")
        self.assertEqual(normalize_certificate("Con Certificado PREMIUM"), "PREMIUM")


class TestActualizador(unittest.TestCase):
    def test_versiones(self):
        self.assertTrue(up.is_newer("2.5.1", "2.5.0"))
        self.assertTrue(up.is_newer("2.10.0", "2.9.9"))
        self.assertFalse(up.is_newer("2.5.0", "2.5.0"))
        with self.assertRaises(up.UpdateError):
            up.parse_version("2.x")

    def test_manifiesto_exige_sha256_y_host(self):
        cfg = dict(up.DEFAULT_CONFIG)
        with self.assertRaises(up.UpdateError):
            up.validate_manifest({"version": "9.9.9", "url": "https://github.com/a/b.zip"}, cfg)
        with self.assertRaises(up.UpdateError):
            up.validate_manifest({"version": "9.9.9", "url": "http://github.com/a.zip",
                                  "sha256": "a" * 64}, cfg)
        with self.assertRaises(up.UpdateError):
            up.validate_manifest({"version": "9.9.9", "url": "https://evil.example/a.zip",
                                  "sha256": "a" * 64}, cfg)
        ok = up.validate_manifest({"version": "9.9.9", "url": "https://github.com/a/b.zip",
                                   "sha256": "A" * 64}, cfg)
        self.assertEqual(ok["sha256"], "a" * 64)

    def test_config_repo_github(self):
        self.assertEqual(up.DEFAULT_CONFIG["manifest_url"],
            "https://raw.githubusercontent.com/ivangoncru-bot/valora-mas-preciadores/main/version.json")
        self.assertEqual(up.DEFAULT_CONFIG["allowed_manifest_hosts"], ["raw.githubusercontent.com"])
        with open(os.path.join(ROOT, "update_config.json"), encoding="utf-8") as fh:
            cfg = json.load(fh)
        self.assertEqual(cfg["manifest_url"], up.DEFAULT_CONFIG["manifest_url"])
        self.assertEqual(cfg["allowed_manifest_hosts"], ["raw.githubusercontent.com"])
        manifest_path = os.path.join(ROOT, "version.json")
        if os.path.exists(manifest_path):
            with open(manifest_path, encoding="utf-8") as fh:
                manifest = json.load(fh)
            ok = up.validate_manifest(manifest, cfg)
            self.assertEqual(ok["version"], "2.5.2")
            self.assertEqual(ok["url"],
                "https://github.com/ivangoncru-bot/valora-mas-preciadores/releases/download/v2.5.2/ValoraMas_Preciadores.zip")
            self.assertTrue(up.is_newer(ok["version"], "2.5.1"))

    def _zip(self, members):
        fd, path = tempfile.mkstemp(suffix=".zip"); os.close(fd)
        with zipfile.ZipFile(path, "w") as zf:
            for name, data in members.items():
                zf.writestr(name, data)
        return path

    def test_zip_seguro_y_respaldo(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = self._zip({"ValoraMas_Preciadores/ValoraMas_Preciadores.exe": "exe",
                              "ValoraMas_Preciadores/dropdown_options.json": "{}"})
            src = up.extract_package(good, os.path.join(tmp, "x"))
            self.assertTrue(os.path.exists(os.path.join(src, "ValoraMas_Preciadores.exe")))
            # la config del usuario no se sobrescribe
            self.assertNotIn("dropdown_options.json", up.list_package_files(src))
            target = os.path.join(tmp, "app"); os.makedirs(target)
            with open(os.path.join(target, "ValoraMas_Preciadores.exe"), "w") as fh:
                fh.write("viejo")
            backup = os.path.join(tmp, "backup")
            backed = up.make_backup(src, target, backup)
            self.assertEqual(backed, ["ValoraMas_Preciadores.exe"])
            with open(os.path.join(backup, "ValoraMas_Preciadores.exe")) as fh:
                self.assertEqual(fh.read(), "viejo")

    def test_zip_peligroso_rechazado(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = self._zip({"../evil.exe": "x", "ValoraMas_Preciadores.exe": "x"})
            with self.assertRaises(up.UpdateError):
                up.extract_package(bad, os.path.join(tmp, "x"))
            noexe = self._zip({"readme.txt": "x"})
            with self.assertRaises(up.UpdateError):
                up.extract_package(noexe, os.path.join(tmp, "y"))


class TestInventario(unittest.TestCase):
    def _csv(self, rows, delimiter=","):
        fd, path = tempfile.mkstemp(suffix=".csv"); os.close(fd)
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, delimiter=delimiter)
            w.writerow(["ID PRENDA", "DESCRIPCIÓN", "MARCA", "MODELO", "PRECIO"])
            w.writerows(rows)
        return path

    def test_csv_duplicados_y_sin_precio(self):
        path = self._csv([["101", "CELULAR", "SAMSUNG", "A54", "$4,500"],
                          ["101", "CELULAR", "SAMSUNG", "A54", "4600"],
                          ["102", "RELOJ", "CASIO", "G", "0"],
                          ["ABC-1", "ANILLO ORO 14K", "S/M", "S/M", "2500"]], delimiter=";")
        db = DatabaseManager()
        self.assertEqual(db.load_file(path), 2)
        self.assertEqual(db.last_summary["duplicados"], 1)
        self.assertEqual(db.last_summary["sin_precio"], 1)
        self.assertEqual(db.get_item_data("101")["price"], 4600.0)
        self.assertIsNotNone(db.get_item_data("ABC-1"))

    def test_csv_certificado_no_trae(self):
        fd, path = tempfile.mkstemp(suffix=".csv"); os.close(fd)
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["ID PRENDA", "DESCRIPCIÓN", "MARCA", "MODELO", "PRECIO", "CERTIFICADO"])
            w.writerow(["201", "CELULAR", "SAMSUNG", "A54", "4500", "No trae"])
            w.writerow(["202", "CELULAR", "SAMSUNG", "A55", "4600", "BÁSICO"])
        db = DatabaseManager()
        self.assertEqual(db.load_file(path), 2)
        self.assertEqual(db.get_item_data("201")["certificate"], "SIN CERTIFICADO")
        self.assertEqual(db.get_item_data("202")["certificate"], "BASICO")

    def test_archivo_malo_conserva_base(self):
        db = DatabaseManager()
        self.assertEqual(db.load_file(self._csv([["1", "TV", "LG", "X", "3000"]])), 1)
        self.assertEqual(db.load_file(self._csv([["2", "TV", "LG", "X", "0"]])), 0)
        self.assertIsNotNone(db.get_item_data("1"))


class TestPDF(unittest.TestCase):
    def test_todos_los_tamanos(self):
        from src.pdf_engine.core.canvas_renderer import CanvasRenderer
        sizes = ["1/8", "1/4", "1/2", "1", "JOYERIA", "COLGANTE", "CELULARES", "COMPUTO"]
        with tempfile.TemporaryDirectory() as tmp:
            for size in sizes:
                for branch in ("VALORA_MAS", "GIGANTES"):
                    out = os.path.join(tmp, f"{size.replace('/', '_')}_{branch}.pdf")
                    r = CanvasRenderer(out, {"size": size, "branch": branch,
                                             "certificate": "PREMIUM", "style": "HIBRIDO"})
                    cfg = r.grid_config
                    # la rejilla cabe y está centrada
                    self.assertLessEqual(cfg["total_width"], r.page_width)
                    self.assertLessEqual(cfg["total_height"], r.page_height)
                    self.assertAlmostEqual(cfg["margin_x"] * 2 + cfg["total_width"],
                                           r.page_width, delta=2)
                    r.generate_pdf([dict(ITEM) for _ in range(cfg["cols"] * cfg["rows"] + 1)])
                    self.assertGreater(os.path.getsize(out), 5000)

    def test_sin_certificado_no_dice_que_lleva(self):
        from pypdf import PdfReader
        from src.pdf_engine.core.canvas_renderer import CanvasRenderer
        sizes = ["1/8", "1/4", "1/2", "1", "JOYERIA", "COLGANTE",
                 "CELULARES", "COMPUTO"]
        with tempfile.TemporaryDirectory() as tmp:
            for size in sizes:
                for cert, debe in (("SIN CERTIFICADO", False),
                                   ("No trae", False), ("BASICO", True)):
                    out = os.path.join(tmp, "x.pdf")
                    r = CanvasRenderer(out, {"size": size, "certificate": cert})
                    r.generate_pdf([dict(ITEM, certificate=cert)])
                    text = "\n".join((pg.extract_text() or "")
                                     for pg in PdfReader(out).pages)
                    if debe:
                        self.assertTrue("CON CERTIFICADO" in text or "PREM:" in text, (size, cert, text))
                    else:
                        for bad in ("CON CERTIFICADO", "PREMIUM", "BÁSICO",
                                    "BASICO", "PREM:", "BÁS:", "PROTEGE"):
                            self.assertNotIn(bad, text, (size, cert, bad))


    def test_sin_certificado_precio_visible_id83(self):
        # Regresión v2.5.2: en 1/8, 1/4, 1/2 y hoja completa el precio,
        # apartado y ARTICULO USADO salían en blanco sobre blanco.
        from pypdf import PdfReader
        from src.pdf_engine.core.canvas_renderer import CanvasRenderer
        item = {"item_id": "83", "article": "ANILLO", "brand": "NORMAL",
                "model": "S/M", "price": 3400,
                "certificate": "SIN CERTIFICADO"}
        sizes = ["1/8", "1/4", "1/2", "1", "JOYERIA", "COLGANTE",
                 "CELULARES", "COMPUTO"]
        with tempfile.TemporaryDirectory() as tmp:
            for size in sizes:
                out = os.path.join(tmp, "x.pdf")
                r = CanvasRenderer(out, {"size": size, "branch": "VALORA_MAS",
                                         "style": "CLASICO",
                                         "certificate": "SIN CERTIFICADO"})
                r.generate_pdf([dict(item)])
                reader = PdfReader(out)
                text = "\n".join((pg.extract_text() or "") for pg in reader.pages)
                for expected in (("$3,400", "$680") if size == "JOYERIA" else ("$3,400", "$680", "$340")):
                    self.assertIn(expected, text, (size, expected, text))
                if size not in ("CELULARES", "COMPUTO"):
                    self.assertIn("8 Sem", text, (size, text))
                for bad in ("CON CERTIFICADO", "PREMIUM", "BASICO",
                            "PROTEGE TU PATRIMONIO"):
                    self.assertNotIn(bad, text, (size, bad, text))
                if size in ("1/8", "1/4", "1/2", "1"):
                    stream = reader.pages[0].get_contents().get_data().decode("latin1")
                    before_price = stream[:stream.index("(PRECIO")]
                    colors = re.findall(r"([\d.]+ [\d.]+ [\d.]+ rg)", before_price)
                    self.assertTrue(colors, size)
                    self.assertEqual(colors[-1], "0 0 0 rg", size)

    def test_no_encontrado_no_imprime(self):
        from src.pdf_engine.core.canvas_renderer import CanvasRenderer
        with tempfile.TemporaryDirectory() as tmp:
            r = CanvasRenderer(os.path.join(tmp, "x.pdf"), {"size": "1/8"})
            with self.assertRaises(ValueError):
                r.generate_pdf([dict(ITEM, article="NO ENCONTRADO", price=10)])
            with self.assertRaises(ValueError):
                r.generate_pdf([dict(ITEM, price=0)])


if __name__ == "__main__":
    unittest.main()
