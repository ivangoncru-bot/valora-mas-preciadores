import sys
import traceback
import os
import tkinter as tk
from tkinter import ttk
from tkinter import filedialog, messagebox
import platform
import queue
import threading
from datetime import datetime

from src.logic.financial_calculator import normalize_certificate, parse_price
from src.paths import app_dir, documents_dir
from src.version import APP_VERSION

from src.ui.components.bulk_entry_table import BulkEntryTable
from src.ui.components.control_panel import ControlPanel
from src.data.database_manager import DatabaseManager

def write_error_log(exc, filename="crash_report.log"):
    log_file = os.path.join(app_dir(), filename)
    try:
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(f"\n=== {datetime.now().isoformat()} ===\n")
            traceback.print_exception(type(exc), exc, exc.__traceback__, file=f)
    except OSError:
        pass
    return log_file


def global_error_handler(exc_type, exc_value, exc_tb):
    try:
        log_file = os.path.join(app_dir(), "crash_report.log")
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(f"\n=== FATAL {datetime.now().isoformat()} ===\n")
            traceback.print_exception(exc_type, exc_value, exc_tb, file=f)
    except OSError:
        pass


sys.excepthook = global_error_handler

class MainDashboard(tk.Tk):
    def __init__(self):
        super().__init__()
        self.report_callback_exception = self._report_callback_exception
        
        self.title(f"Valora Más - Preciadores v{APP_VERSION}")
        self.geometry("1100x650")
        self.minsize(850, 500)

        self.db = DatabaseManager()        
        self._create_layout()
        
        self._check_shortcut()
        from src.logic.auto_updater import check_and_update
        self.after(1000, lambda: check_and_update(parent=self))

    def _report_callback_exception(self, exc_type, exc_value, exc_tb):
        log_file = write_error_log(exc_value)
        messagebox.showerror("Error", f"Ocurrió un error: {exc_value}\n\nDetalle en: {log_file}", parent=self)

    def _check_shortcut(self):
        if not getattr(sys, 'frozen', False):
            return
            
        desktop = os.path.join(os.environ['USERPROFILE'], 'Desktop')
        shortcut_path = os.path.join(desktop, "ValoraMas_Preciadores.lnk")
        
        if not os.path.exists(shortcut_path):
            if messagebox.askyesno("Acceso Directo", "¿Deseas crear un acceso directo en tu escritorio para abrir el programa más rápido?"):
                self._create_desktop_shortcut(shortcut_path, sys.executable)

    def _create_desktop_shortcut(self, shortcut_path, target_exe):
        import subprocess
        
        work_dir = os.path.dirname(target_exe)
        vbs_script = f'''
Set ws = CreateObject("WScript.Shell")
Set shortcut = ws.CreateShortcut("{shortcut_path}")
shortcut.TargetPath = "{target_exe}"
shortcut.WorkingDirectory = "{work_dir}"
shortcut.IconLocation = "{target_exe},0"
shortcut.Save
'''
        vbs_path = os.path.join(os.environ['TEMP'], "shortcut_valora.vbs")
        with open(vbs_path, "w", encoding="utf-8") as f:
            f.write(vbs_script)
        
        try:
            subprocess.run(["cscript.exe", "/nologo", vbs_path], creationflags=0x08000000)
            messagebox.showinfo("Éxito", "El acceso directo fue creado en tu escritorio exitosamente.")
        except Exception as e:
            print(f"Error al crear acceso directo: {e}")
        finally:
            if os.path.exists(vbs_path):
                os.remove(vbs_path)

    def _create_layout(self):
        # 1. Top Frame: Database Import
        db_frame = ttk.Frame(self, padding="10")
        db_frame.pack(side=tk.TOP, fill=tk.X)
        
        self.db_status_label = ttk.Label(db_frame, text="Estado: 🔴 Sin base de datos cargada. Importa un archivo primero.")
        self.db_status_label.pack(side=tk.LEFT, padx=5)
        
        import_btn = ttk.Button(db_frame, text="📁 Importar Excel/CSV", command=self._import_database)
        import_btn.pack(side=tk.RIGHT, padx=5)

        # 2. Search Frame (Limpio, sin el menú extra de certificado)
        search_frame = ttk.Frame(self, padding="10")
        search_frame.pack(side=tk.TOP, fill=tk.X)

        ttk.Label(search_frame, text="ID / Código:").pack(side=tk.LEFT, padx=(0, 5))
        
        self.id_entry = ttk.Entry(search_frame, width=25)
        self.id_entry.pack(side=tk.LEFT, padx=5)
        self.id_entry.bind("<Return>", lambda event: self._add_scanned_item())
        self.id_entry.bind("<Control-v>", self._handle_ctrl_v)

        add_btn = ttk.Button(search_frame, text="Agregar a Lista", command=self._add_scanned_item)
        add_btn.pack(side=tk.LEFT, padx=5)

        paste_btn = ttk.Button(search_frame, text="📋 Pegar Masivo", command=self.paste_bulk_excel)
        paste_btn.pack(side=tk.LEFT, padx=5)

        clear_btn = ttk.Button(search_frame, text="Limpiar Tabla", command=self._clear_table)
        clear_btn.pack(side=tk.RIGHT, padx=5)

        # 3. Bottom Frame (Aquí vive el panel de control con los botones de radio)
        bottom_frame = ttk.Frame(self, padding="10")
        bottom_frame.pack(side=tk.BOTTOM, fill=tk.X)
        
        self.control_panel = ControlPanel(bottom_frame, on_cert_change=self._on_global_cert_changed)
        self.control_panel.pack(side=tk.LEFT, fill=tk.Y)
        
        generate_btn = ttk.Button(bottom_frame, text="GENERAR PDF", command=self._generate_pdf)
        generate_btn.pack(side=tk.RIGHT, padx=10, pady=20, ipadx=20, ipady=10)

        # 4. Center Frame
        table_frame = ttk.Frame(self, padding="10")
        table_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        
        self.entry_table = BulkEntryTable(table_frame)
        self.entry_table.pack(fill=tk.BOTH, expand=True)

    def _import_database(self):
        filepath = filedialog.askopenfilename(
            title="Seleccionar inventario",
            filetypes=(("Excel y CSV", "*.xls *.xlsx *.csv"), ("Todos", "*.*")))
        if not filepath:
            return
        self.db_status_label.config(text="Estado: ⏳ Procesando archivo, por favor espera...")
        self.config(cursor="watch")
        result = queue.Queue()
        threading.Thread(target=lambda: result.put(self.db.load_file(filepath)), daemon=True).start()
        def poll():
            try:
                total = result.get_nowait()
            except queue.Empty:
                self.after(150, poll); return
            self.config(cursor="")
            if total > 0:
                sm = self.db.last_summary
                self.db_status_label.config(text=f"Estado: 🟢 Base lista ({total} artículos)")
                messagebox.showinfo("Importación",
                    f"Se cargaron {total} artículos.\n"
                    f"Duplicados: {sm.get('duplicados',0)} · Sin precio válido: {sm.get('sin_precio',0)} · "
                    f"Omitidos: {sm.get('omitidos',0)}")
            elif total == 0:
                self.db_status_label.config(text="Estado: 🟡 El archivo no trajo artículos válidos; se conservó la base anterior.")
                messagebox.showwarning("Importación", "No se encontraron artículos con precio válido. No se borró la base anterior.")
            else:
                self.db_status_label.config(text="Estado: 🔴 No se pudo leer el archivo; se conservó la base anterior.")
                messagebox.showerror("Importación", "No se pudo leer el archivo. Revisa que no esté abierto en Excel y que traiga ID y precio.")
        self.after(150, poll)

    def _add_scanned_item(self, warn=True):
        scanned_id = self.id_entry.get().strip()
        if not scanned_id:
            return False
        if not self.db.is_loaded:
            if warn: messagebox.showwarning("Atención", "Primero debes importar el archivo de inventario.")
            return False
        item_data = self.db.get_item_data(scanned_id)
        if not item_data:
            if warn:
                messagebox.showwarning("No encontrado",
                    f"El ID {scanned_id} no está en el inventario. No se agregó ninguna etiqueta.")
            self.id_entry.delete(0, tk.END); self.id_entry.focus()
            return False
        try:
            price = parse_price(item_data.get("price", 0))
        except ValueError:
            if warn: messagebox.showwarning("Sin precio", f"El ID {scanned_id} no tiene precio válido; no se agregó.")
            return False
        self.entry_table.insert_item(
            item_id=scanned_id, article=item_data.get("article", ""),
            brand=item_data.get("brand", ""), model=item_data.get("model", ""),
            price=price, ram=item_data.get("ram", ""), rom=item_data.get("rom", ""),
            processor=item_data.get("processor", ""), company=item_data.get("company", ""),
            certificate=item_data.get("certificate") or self.control_panel.cert_var.get())
        self.id_entry.delete(0, tk.END); self.id_entry.focus()
        return True

    def _handle_ctrl_v(self, event):
        try:
            portapapeles = self.clipboard_get()
            if '\n' in portapapeles.strip():
                self.paste_bulk_excel()
                return "break"
        except tk.TclError:
            pass

    def paste_bulk_excel(self):
        try:
            portapapeles = self.clipboard_get()
            folios = portapapeles.strip().split('\n')
            agregados = 0
            no_encontrados = []
            
            for folio in folios:
                folio_limpio = folio.strip()
                if folio_limpio:
                    self.id_entry.delete(0, tk.END)
                    self.id_entry.insert(0, folio_limpio)
                    if self._add_scanned_item(warn=False):
                        agregados += 1
                    else:
                        no_encontrados.append(folio_limpio)
            
            self.id_entry.delete(0, tk.END)
            extra = f"\nNo encontrados (no se agregaron): {', '.join(no_encontrados[:20])}" if no_encontrados else ""
            messagebox.showinfo("Pegado Masivo", f"Se agregaron {agregados} folios.{extra}")
            
        except tk.TclError:
            messagebox.showwarning("Portapapeles", "El portapapeles está vacío o no contiene texto.")
        except Exception as e:
            messagebox.showerror("Error", f"Ocurrió un problema al pegar: {e}")

    def _clear_table(self):
        if self.entry_table.get_all_items() and messagebox.askyesno("Limpiar tabla", "¿Borrar todos los artículos de la lista?"):
            self.entry_table.clear_table()

    def _on_global_cert_changed(self, new_cert):
        """Si cambia el certificado global abajo, actualiza toda la tabla."""
        if hasattr(self, 'entry_table'):
            self.entry_table.update_all_certificates(new_cert)

    def _generate_pdf(self):
        settings = self.control_panel.get_print_settings()
        raw_data = self.entry_table.get_all_items()
        
        if not raw_data:
            messagebox.showwarning("Tabla vacía", "No hay artículos en la tabla para imprimir.")
            return

        errors = []
        for item in raw_data:
            if str(item.get("article", "")).strip().upper() == "NO ENCONTRADO":
                errors.append(f"ID {item.get('item_id')}: no encontrado")
            try:
                parse_price(item.get("price", 0))
            except ValueError:
                errors.append(f"ID {item.get('item_id')}: precio inválido ({item.get('price')})")
            try:
                item["certificate"] = normalize_certificate(item.get("certificate"))
            except ValueError:
                errors.append(f"ID {item.get('item_id')}: certificado inválido ({item.get('certificate')}); usa SIN CERTIFICADO, BASICO o PREMIUM")
        if errors:
            messagebox.showerror("Revisa la lista", "No se generó el PDF:\n" + "\n".join(errors[:20]))
            return
        enriched_data = []
        for item in raw_data:
            db_item = self.db.get_item_data(item["item_id"])
            if db_item:
                item["kilataje"] = db_item.get("kilataje", "")
                item["peso"] = db_item.get("peso", "")
            
            enriched_data.append({
                "item_id": item.get("item_id", ""),
                "article": item.get("article", ""),
                "brand": item.get("brand", ""),
                "model": item.get("model", ""),
                "price": item.get("price", "0"),
                "ram": item.get("ram", ""),
                "rom": item.get("rom", ""),
                "processor": item.get("processor", ""),
                "company": item.get("company", ""),
                "kilataje": item.get("kilataje", ""),
                "peso": item.get("peso", ""),
                "certificate": item.get("certificate", "SIN CERTIFICADO")
            })

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_pdf = os.path.join(documents_dir(), f"preciadores_valora_mas_{stamp}.pdf")
        try:
            from src.pdf_engine.core.canvas_renderer import CanvasRenderer
            renderer = CanvasRenderer(output_pdf, settings)
            renderer.generate_pdf(enriched_data)
            if not os.path.isfile(output_pdf) or os.path.getsize(output_pdf) == 0:
                raise IOError(f"El PDF no quedó creado en {output_pdf}")
        except Exception as e:
            log_file = write_error_log(e, "pdf_error.log")
            messagebox.showerror("Error al generar PDF",
                f"No se pudo generar el PDF.\n\n{e}\n\nDetalle en: {log_file}")
            return
        if renderer.warnings:
            messagebox.showwarning("PDF generado con avisos", "\n".join(renderer.warnings[:20]))
        try:
            if platform.system() == "Windows":
                os.startfile(output_pdf)
            elif platform.system() == "Darwin":
                import subprocess; subprocess.Popen(["open", output_pdf])
            else:
                import subprocess; subprocess.Popen(["xdg-open", output_pdf])
        except Exception as e:
            messagebox.showwarning("PDF generado",
                f"El PDF sí se generó, pero no se pudo abrir solo:\n{output_pdf}\n\n{e}")
