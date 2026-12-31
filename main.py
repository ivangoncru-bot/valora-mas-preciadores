import os
import sys
import tkinter as tk
from tkinter import messagebox

os.environ.setdefault("NUMPY_EXPERIMENTAL_ARRAY_FUNCTION", "0")
os.environ.setdefault("MKL_NUM_THREADS", "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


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


def main():
    if not check_dependencies():
        return 1
    from src.ui.main_dashboard import MainDashboard
    app = MainDashboard()  # el actualizador se revisa ya con la ventana abierta
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
