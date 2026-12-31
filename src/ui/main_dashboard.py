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
from src.paths import app_dir, documents_dir, resource_path
from src.version import APP_VERSION
from src.ui.theme import theme_for

from src.ui.components.bulk_entry_table import BulkEntryTable
from src.ui.components.control_panel import ControlPanel
from src.data.database_manager import DatabaseManager, rubro_matches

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
        self.geometry("1220x760")
        self.minsize(940, 600)
        self.theme=theme_for("VALORA_MAS")
        self.configure(bg=self.theme["bg"])

        self.db = DatabaseManager()        
        self._create_layout()
        
        self._check_shortcut()
        from src.logic.auto_updater import check_and_update
        self.after(1000, lambda: check_and_update(parent=self))

    def _report_callback_exception(self, exc_type, exc_value, exc_tb):
        log_file = write_error_log(exc_value)
        messagebox.showerror("Error", f"Ocurrió un error: {exc_value}\n\nDetalle en: {log_file}", parent=self)

    def _check_shortcut(self):
        """Primera ejecución del .exe: acceso directo en el escritorio real.

        Sin preguntar y sin duplicar: si ya existe se actualiza destino e
        icono; si el usuario lo borró, no se recrea en cada arranque.
        """
        if not getattr(sys, 'frozen', False):
            return
        try:
            from src.logic.desktop_shortcut import ensure_shortcut_on_first_run
            ensure_shortcut_on_first_run(
                sys.executable,
                icon_path=resource_path(os.path.join("assets", "icon.ico")),
                marker_dir=app_dir())
        except Exception as exc:
            try:
                with open(os.path.join(app_dir(), "shortcut_error.log"),
                          "a", encoding="utf-8") as f:
                    f.write(f"{datetime.now().isoformat()} {exc}\n")
            except OSError:
                pass

    def _button(self,parent,text,command,kind="secondary",**kw):
        t=self.theme
        colors={"primary":(t["accent"],"white",t["accent_dark"]),"cta":(t["cta"],"white",t["cta_dark"]),"secondary":("white",t["text"],t["selected"]),"danger":("white","#c62828","#fdecec"),"nav":(t["sidebar"],"#e9ddff",t["sidebar2"]),"nav_active":(t["accent"],"white",t["accent_dark"])}
        bg,fg,active=colors[kind]
        b=tk.Button(parent,text=text,command=command,bg=bg,fg=fg,activebackground=active,activeforeground=fg,font=("Segoe UI",10,"bold"),relief="flat",bd=0,cursor="hand2",padx=16,pady=9,highlightthickness=1,highlightbackground=t["border"],**kw)
        b._kind=kind
        return b
    def _card(self,parent):
        return tk.Frame(parent,bg="white",highlightbackground=self.theme["border"],highlightthickness=1)
    def _create_layout(self):
        t=self.theme
        style=ttk.Style(self)
        try:style.theme_use("clam")
        except tk.TclError:pass
        style.configure("Treeview",background="white",fieldbackground="white",foreground=t["text"],rowheight=31,font=("Segoe UI",10),borderwidth=0)
        style.configure("Treeview.Heading",background=t["heading"],foreground=t["muted"],font=("Segoe UI",9,"bold"),relief="flat",padding=(8,9))
        style.map("Treeview",background=[("selected",t["selected"])],foreground=[("selected",t["text"])])
        style.configure("TScrollbar",background=t["border"],troughcolor=t["bg"],borderwidth=0,arrowsize=12)
        root=tk.Frame(self,bg=t["bg"]);root.pack(fill="both",expand=True)
        root.columnconfigure(1,weight=1);root.rowconfigure(0,weight=1)
        # Barra lateral
        self.sidebar=tk.Frame(root,bg=t["sidebar"],width=218);self.sidebar.grid(row=0,column=0,sticky="nsew");self.sidebar.grid_propagate(False)
        brand=tk.Frame(self.sidebar,bg=t["sidebar"]);brand.pack(fill="x",padx=20,pady=(24,20))
        self.brand_icon=tk.Label(brand,text="$",bg=t["cta"],fg="white",font=("Segoe UI",22,"bold"),width=2,height=1);self.brand_icon.pack(side="left")
        brand_text=tk.Frame(brand,bg=t["sidebar"]);brand_text.pack(side="left",padx=10)
        tk.Label(brand_text,text="Preciadores",bg=t["sidebar"],fg="white",font=("Segoe UI",15,"bold")).pack(anchor="w")
        self.brand_branch=tk.Label(brand_text,text="Valora Más",bg=t["sidebar"],fg="#d8c8f5",font=("Segoe UI",10));self.brand_branch.pack(anchor="w")
        self.nav_buttons=[]
        for text,cmd,kind in [("Etiquetas",lambda:self.id_entry.focus_set(),"nav_active"),("Inventario",self._import_database,"nav"),("Limpiar lista",self._clear_table,"nav")]:
            b=self._button(self.sidebar,text,cmd,kind,anchor="w");b.pack(fill="x",padx=16,pady=3);self.nav_buttons.append(b)
        status_card=tk.Frame(self.sidebar,bg=t["sidebar2"],highlightbackground="#7c5aa8",highlightthickness=1,padx=14,pady=13)
        status_card.pack(fill="x",padx=16,pady=(28,10))
        tk.Label(status_card,text="Inventario",bg=t["sidebar2"],fg="white",font=("Segoe UI",11,"bold")).pack(anchor="w")
        self.db_status_label=tk.Label(status_card,text="Sin base cargada\nImporta un archivo primero.",bg=t["sidebar2"],fg="#e9ddff",font=("Segoe UI",9),justify="left",wraplength=165)
        self.db_status_label.pack(anchor="w",pady=(5,0))
        self.status_card=status_card
        tk.Label(self.sidebar,text=f"v{APP_VERSION}",bg=t["sidebar"],fg="#cbb8ee",font=("Segoe UI",9)).pack(side="bottom",anchor="w",padx=20,pady=18)
        # Contenido
        content=tk.Frame(root,bg=t["bg"],padx=24,pady=20);content.grid(row=0,column=1,sticky="nsew")
        content.columnconfigure(0,weight=1);content.rowconfigure(2,weight=1)
        self.content=content
        header=tk.Frame(content,bg=t["bg"]);header.grid(row=0,column=0,sticky="ew")
        titles=tk.Frame(header,bg=t["bg"]);titles.pack(side="left")
        tk.Label(titles,text="Generar etiquetas",bg=t["bg"],fg=t["text"],font=("Segoe UI",24,"bold")).pack(anchor="w")
        tk.Label(titles,text="Busca por ID, revisa precios y genera el PDF.",bg=t["bg"],fg=t["muted"],font=("Segoe UI",10)).pack(anchor="w")
        self.import_btn=self._button(header,"Importar Excel / CSV",self._import_database,"secondary");self.import_btn.pack(side="right",pady=8)
        search=self._card(content);search.grid(row=1,column=0,sticky="ew",pady=(16,14));search.columnconfigure(0,weight=1)
        inner=tk.Frame(search,bg="white",padx=16,pady=13);inner.pack(fill="x");inner.columnconfigure(0,weight=1)
        tk.Label(inner,text="ID / Código",bg="white",fg=t["muted"],font=("Segoe UI",9,"bold")).grid(row=0,column=0,sticky="w")
        self.id_entry=tk.Entry(inner,font=("Segoe UI",12),bg="#faf8ff",fg=t["text"],relief="flat",highlightthickness=1,highlightbackground=t["border"],highlightcolor=t["accent"],insertbackground=t["text"])
        self.id_entry.grid(row=1,column=0,sticky="ew",ipady=8,padx=(0,10))
        self.id_entry.bind("<Return>",lambda e:self._add_scanned_item());self.id_entry.bind("<Control-v>",self._handle_ctrl_v)
        self.add_btn=self._button(inner,"Agregar a lista",self._add_scanned_item,"primary");self.add_btn.grid(row=1,column=1,padx=4)
        self.paste_btn=self._button(inner,"Pegar masivo",self.paste_bulk_excel,"secondary");self.paste_btn.grid(row=1,column=2,padx=4)
        self.clear_btn=self._button(inner,"Limpiar tabla",self._clear_table,"danger");self.clear_btn.grid(row=1,column=3,padx=(18,0))
        table_card=self._card(content);table_card.grid(row=2,column=0,sticky="nsew",pady=(0,14))
        self.entry_table=BulkEntryTable(table_card,on_change=self._update_count);self.entry_table.pack(fill="both",expand=True,padx=8,pady=8)
        self.control_panel=ControlPanel(content,on_cert_change=self._on_global_cert_changed,on_branch_change=self._apply_branch_theme)
        self.control_panel.grid(row=3,column=0,sticky="ew")
        footer=tk.Frame(content,bg=t["bg"]);footer.grid(row=4,column=0,sticky="ew",pady=(14,0))
        self.count_label=tk.Label(footer,text="0 etiquetas listas",bg=t["bg"],fg=t["muted"],font=("Segoe UI",10,"bold"));self.count_label.pack(side="left",pady=10)
        self.generate_btn=self._button(footer,"GENERAR PDF",self._generate_pdf,"cta");self.generate_btn.pack(side="right",ipadx=28,ipady=5)
        self._themed_buttons=[self.import_btn,self.add_btn,self.paste_btn,self.clear_btn,self.generate_btn]+self.nav_buttons
        self.id_entry.focus_set()
    def _update_count(self,count):
        if hasattr(self,"count_label"):self.count_label.config(text=f"{count} etiqueta{'s' if count!=1 else ''} lista{'s' if count!=1 else ''}")
    def _apply_branch_theme(self,branch):
        self.theme=theme_for(branch);t=self.theme;self.configure(bg=t["bg"])
        # Recolorea contenedores principales y botones; tarjetas ya se actualizan en ControlPanel.
        def walk(w):
            try:
                bg=w.cget("bg")
            except Exception:bg=None
            # Solo fondos conocidos del tema anterior se cambian por rol aproximado.
            for child in w.winfo_children():walk(child)
        self.sidebar.configure(bg=t["sidebar"]);self.brand_branch.configure(text=t["name"],bg=t["sidebar"])
        self.brand_icon.configure(bg=t["cta"])
        self.status_card.configure(bg=t["sidebar2"])
        for child in self.status_card.winfo_children():child.configure(bg=t["sidebar2"])
        self.content.configure(bg=t["bg"])
        for b in getattr(self,"_themed_buttons",[]):
            kind=getattr(b,"_kind","secondary")
            colors={"primary":(t["accent"],"white",t["accent_dark"]),"cta":(t["cta"],"white",t["cta_dark"]),"secondary":("white",t["text"],t["selected"]),"danger":("white","#c62828","#fdecec"),"nav":(t["sidebar"],"#e9ddff",t["sidebar2"]),"nav_active":(t["accent"],"white",t["accent_dark"])}
            bg,fg,active=colors[kind];b.configure(bg=bg,fg=fg,activebackground=active,activeforeground=fg,highlightbackground=t["border"])
        style=ttk.Style(self);style.configure("Treeview.Heading",background=t["heading"],foreground=t["muted"]);style.map("Treeview",background=[("selected",t["selected"])])
        if hasattr(self,"entry_table"):self.entry_table.apply_theme(t)
        if hasattr(self,"count_label"):self.count_label.configure(bg=t["bg"],fg=t["muted"])
    def _import_database(self):
        filepath = filedialog.askopenfilename(
            title="Seleccionar inventario",
            filetypes=(("Excel y CSV", "*.xls *.xlsx *.csv"), ("Todos", "*.*")))
        if not filepath:
            return
        self.db_status_label.config(text="Procesando archivo…\nEspera un momento.")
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
                self.db_status_label.config(text=f"Base lista\n{total:,} artículos")
                messagebox.showinfo("Importación",
                    f"Se cargaron {total} artículos.\n"
                    f"IDs duplicados en otro rubro (se conservan y se preguntará cuál al buscarlos): "
                    f"{sm.get('ids_duplicados',0)} · "
                    f"Repetidos en el mismo rubro (manda el último): {sm.get('duplicados_mismo_rubro',0)} · "
                    f"Sin precio válido: {sm.get('sin_precio',0)} · "
                    f"Omitidos: {sm.get('omitidos',0)}")
            elif total == 0:
                self.db_status_label.config(text="Sin artículos válidos\nSe conservó la base anterior.")
                messagebox.showwarning("Importación", "No se encontraron artículos con precio válido. No se borró la base anterior.")
            else:
                self.db_status_label.config(text="No se pudo leer\nSe conservó la base anterior.")
                messagebox.showerror("Importación", "No se pudo leer el archivo. Revisa que no esté abierto en Excel y que traiga ID y precio.")
        self.after(150, poll)

    def _add_scanned_item(self, warn=True):
        """Agrega el ID del buscador; True si se agregó.

        Si el ID existe en dos rubros (metal y varios) pregunta cuál
        es en un diálogo; cancelar no agrega nada.
        """
        scanned_id = self.id_entry.get().strip()
        if not scanned_id:
            return False
        status = self._add_by_id(scanned_id, warn=warn, ask_duplicate=True)
        if status == "agregado":
            self.id_entry.delete(0, tk.END); self.id_entry.focus()
            return True
        if status == "no_encontrado":
            self.id_entry.delete(0, tk.END); self.id_entry.focus()
        return False

    def _add_by_id(self, scanned_id, warn=True, ask_duplicate=True,
                   rubro_hint=""):
        """Busca y agrega un ID. Devuelve el estado, sin trabarse:

        "agregado", "no_encontrado", "ambiguo" (duplicado sin elegir),
        "cancelado" o "sin_precio". En pegado masivo se llama con
        ask_duplicate=False para no abrir un diálogo por renglón: los
        ambiguos se marcan y se reportan al final.
        """
        if not self.db.is_loaded:
            if warn: messagebox.showwarning("Atención", "Primero debes importar el archivo de inventario.")
            return "sin_base"
        candidates = self.db.get_item_candidates(scanned_id)
        if not candidates:
            if warn:
                messagebox.showwarning("No encontrado",
                    f"El ID {scanned_id} no está en el inventario. No se agregó ninguna etiqueta.")
            return "no_encontrado"
        if len(candidates) == 1:
            item_data = candidates[0]
        elif rubro_hint:
            match = [c for c in candidates if rubro_matches(c, rubro_hint)]
            if len(match) != 1:
                return "ambiguo"
            item_data = match[0]
        elif ask_duplicate:
            item_data = self._choose_duplicate_item(scanned_id, candidates)
            if item_data is None:
                return "cancelado"
        else:
            return "ambiguo"
        try:
            price = parse_price(item_data.get("price", 0))
        except ValueError:
            if warn: messagebox.showwarning("Sin precio", f"El ID {scanned_id} no tiene precio válido; no se agregó.")
            return "sin_precio"
        self.entry_table.insert_item(
            item_id=scanned_id, article=item_data.get("article", ""),
            brand=item_data.get("brand", ""), model=item_data.get("model", ""),
            price=price, ram=item_data.get("ram", ""), rom=item_data.get("rom", ""),
            processor=item_data.get("processor", ""), company=item_data.get("company", ""),
            certificate=item_data.get("certificate") or self.control_panel.cert_var.get(),
            rubro=item_data.get("rubro", ""))
        return "agregado"

    def _choose_duplicate_item(self, scanned_id, candidates):
        """Diálogo modal: el ID existe en más de un rubro, ¿cuál es?"""
        dialog = tk.Toplevel(self)
        dialog.title(f"ID {scanned_id} duplicado")
        dialog.transient(self)
        dialog.grab_set()
        dialog.resizable(False, False)
        ttk.Label(dialog, padding=10, text=(
            f"El ID {scanned_id} existe en {len(candidates)} rubros.\n"
            "Elige cuál artículo quieres etiquetar:")).pack(anchor=tk.W)
        choice = tk.IntVar(value=0)
        for index, item in enumerate(candidates):
            label = (f"{item.get('rubro') or 'SIN RUBRO'} — "
                     f"{item.get('article', '')} {item.get('brand', '')} "
                     f"{item.get('model', '')} — ${float(item.get('price', 0)):,.2f}")
            ttk.Radiobutton(dialog, text=label, variable=choice,
                            value=index).pack(anchor=tk.W, padx=16, pady=2)
        result = {"item": None}
        def accept():
            result["item"] = candidates[choice.get()]
            dialog.destroy()
        def cancel():
            dialog.destroy()
        buttons = ttk.Frame(dialog, padding=10)
        buttons.pack(fill=tk.X)
        ttk.Button(buttons, text="Agregar este", command=accept).pack(side=tk.RIGHT, padx=4)
        ttk.Button(buttons, text="Cancelar", command=cancel).pack(side=tk.RIGHT, padx=4)
        dialog.bind("<Return>", lambda event: accept())
        dialog.bind("<Escape>", lambda event: cancel())
        dialog.protocol("WM_DELETE_WINDOW", cancel)
        dialog.update_idletasks()
        x = self.winfo_rootx() + max(0, (self.winfo_width() - dialog.winfo_width()) // 2)
        y = self.winfo_rooty() + max(0, (self.winfo_height() - dialog.winfo_height()) // 2)
        dialog.geometry(f"+{x}+{y}")
        dialog.focus_set()
        self.wait_window(dialog)
        return result["item"]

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
            ambiguos = []

            for folio in folios:
                folio_limpio = folio.strip()
                if not folio_limpio:
                    continue
                # Acepta "83" o "83\tMETAL" / "83;VARIOS" para elegir
                # rubro desde el pegado; sin rubro, un ID duplicado no
                # se agrega a ciegas: se marca como ambiguo.
                parts = [part.strip() for part in
                         folio_limpio.replace(";", "\t").split("\t")
                         if part.strip()]
                scanned_id = parts[0] if parts else ""
                rubro_hint = " ".join(parts[1:]) if len(parts) > 1 else ""
                status = self._add_by_id(scanned_id, warn=False,
                                         ask_duplicate=False,
                                         rubro_hint=rubro_hint)
                if status == "agregado":
                    agregados += 1
                elif status == "ambiguo":
                    ambiguos.append(scanned_id)
                else:
                    no_encontrados.append(scanned_id)

            self.id_entry.delete(0, tk.END)
            extra = ""
            if ambiguos:
                extra += (f"\nIDs duplicados en metal/varios, NO agregados "
                          f"(agrégalos uno por uno para elegir rubro, o pega "
                          f"ID y rubro separados por tabulador): "
                          f"{', '.join(ambiguos[:20])}")
            if no_encontrados:
                extra += f"\nNo encontrados (no se agregaron): {', '.join(no_encontrados[:20])}"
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
            db_item = self.db.get_item_data(item["item_id"],
                                            rubro=item.get("rubro"))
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
                "certificate": item.get("certificate", "SIN CERTIFICADO"),
                "rubro": item.get("rubro", "")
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
