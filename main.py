import os
import sys
import tkinter as tk
from tkinter import messagebox

os.environ.setdefault("NUMPY_EXPERIMENTAL_ARRAY_FUNCTION", "0")
os.environ.setdefault("MKL_NUM_THREADS", "1")
for _base in (getattr(sys, "_MEIPASS", ""), os.path.dirname(os.path.abspath(sys.executable)) if getattr(sys, "frozen", False) else "", os.path.dirname(os.path.abspath(__file__))):
    if _base and _base not in sys.path:
        sys.path.insert(0, _base)


def check_dependencies():
    missing = []
    for module in ("pandas", "xlrd", "openpyxl", "reportlab"):
        try:
            __import__(module)
        except ImportError:
            missing.append(module)
    if missing:
        root = tk.Tk(); root.withdraw()
        messagebox.showerror(
            "Error de instalación",
            "Faltan componentes necesarios:\n\n" + ", ".join(missing) +
            "\n\nInstala con: py -m pip install -r requirements.txt")
        root.destroy()
        return False
    return True


def self_test_pdf(output_pdf):
    """Prueba del .exe sin ventana: genera una etiqueta y verifica el archivo."""
    from src.paths import documents_dir
    if not output_pdf:
        output_pdf = os.path.join(documents_dir(), "preciadores_autoprueba.pdf")
    from src.pdf_engine.core.canvas_renderer import CanvasRenderer
    renderer = CanvasRenderer(output_pdf, {"size": "1/8", "certificate": "SIN CERTIFICADO",
                                           "branch": "VALORA_MAS", "style": "CLASICO"})
    renderer.generate_pdf([{"item_id": "83", "article": "ANILLO", "brand": "NORMAL",
                            "model": "S/M", "price": "3400", "certificate": "SIN CERTIFICADO"}])
    if not os.path.isfile(output_pdf) or os.path.getsize(output_pdf) == 0:
        raise IOError(f"No se creó el PDF de autoprueba: {output_pdf}")
    return output_pdf


def main():
    if "--self-test-pdf" in sys.argv:
        index = sys.argv.index("--self-test-pdf")
        output = sys.argv[index + 1] if index + 1 < len(sys.argv) else ""
        try:
            self_test_pdf(output)
            return 0
        except Exception:
            import traceback
            try:
                from src.paths import app_dir
                with open(os.path.join(app_dir(), "pdf_error.log"), "a", encoding="utf-8") as f:
                    traceback.print_exc(file=f)
            except Exception:
                pass
            return 1
    if not check_dependencies():
        return 1
    from src.ui.main_dashboard import MainDashboard
    app = MainDashboard()  # el actualizador se revisa ya con la ventana abierta
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
