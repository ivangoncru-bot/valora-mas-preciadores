import tkinter as tk
from tkinter import ttk, messagebox
import json
import os

from src.logic.financial_calculator import CERTIFICATES, normalize_certificate, parse_price
from src.paths import user_config_path

class BulkEntryTable(tk.Frame):
    def __init__(self, parent, on_change=None):
        super().__init__(parent,bg="white")
        self.on_change=on_change
        
        self.options_file = user_config_path("dropdown_options.json")
        self.dropdown_options = self.load_options()
        
        self.columns = ("item_id", "article", "brand", "model", "price", "ram", "rom", "processor", "company", "rubro", "certificate")
        self.tree = ttk.Treeview(self, columns=self.columns, show="headings", selectmode="browse")
        
        self.tree.heading("item_id", text="ID / Código")
        self.tree.heading("article", text="Artículo / Prenda")
        self.tree.heading("brand", text="Marca")
        self.tree.heading("model", text="Modelo")
        self.tree.heading("price", text="Precio Base")
        self.tree.heading("ram", text="RAM (GB)")
        self.tree.heading("rom", text="ROM (GB)")
        self.tree.heading("processor", text="Procesador")
        self.tree.heading("company", text="Compañía")
        self.tree.heading("rubro", text="Rubro")
        self.tree.heading("certificate", text="Certificado")
        
        self.tree.column("item_id", width=62, minwidth=45, stretch=True, anchor=tk.CENTER)
        self.tree.column("article", width=104, minwidth=100, stretch=True, anchor=tk.W)
        self.tree.column("brand", width=92, minwidth=74, stretch=True, anchor=tk.W)
        self.tree.column("model", width=92, minwidth=87, stretch=True, anchor=tk.W)
        self.tree.column("price", width=82, minwidth=64, stretch=True, anchor=tk.E)
        self.tree.column("ram", width=58, minwidth=45, stretch=True, anchor=tk.CENTER)
        self.tree.column("rom", width=58, minwidth=45, stretch=True, anchor=tk.CENTER)
        self.tree.column("processor", width=82, minwidth=64, stretch=True, anchor=tk.CENTER)
        self.tree.column("company", width=72, minwidth=64, stretch=True, anchor=tk.CENTER)
        self.tree.column("rubro", width=68, minwidth=50, stretch=True, anchor=tk.CENTER)
        self.tree.column("certificate", width=138, minwidth=120, stretch=True, anchor=tk.CENTER)
        
        self.tree.tag_configure("odd",background="#ffffff")
        self.tree.tag_configure("even",background="#f5f0ff")
        scrollbar = ttk.Scrollbar(self, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        hbar = ttk.Scrollbar(self, orient=tk.HORIZONTAL, command=self.tree.xview)
        self.tree.configure(xscrollcommand=hbar.set)
        hbar.pack(side=tk.BOTTOM, fill=tk.X)
        
        self.tree.bind("<Double-1>", self._on_double_click)
        self.tree.bind("<Delete>", self._delete_selected)
        self.tree.bind("<BackSpace>", self._delete_selected)
        
        self.context_menu = tk.Menu(self, tearoff=0)
        self.context_menu.add_command(label="🗑️ Eliminar registro", command=self._delete_selected)
        self.tree.bind("<Button-3>", self._show_context_menu)
        
    def _delete_selected(self, event=None):
        selected_items = self.tree.selection()
        if not selected_items: return
            
        if messagebox.askyesno("Confirmar", "¿Deseas eliminar el registro seleccionado de la lista?"):
            for item in selected_items:
                self.tree.delete(item)
            self._notify()

    def _show_context_menu(self, event):
        iid = self.tree.identify_row(event.y)
        if iid:
            if iid not in self.tree.selection():
                self.tree.selection_set(iid)
            self.context_menu.tk_popup(event.x_root, event.y_root)
            
    def load_options(self):
        default_options = {
            5: ["2 GB", "4 GB", "6 GB", "8 GB", "12 GB", "16 GB"], 
            6: ["32 GB", "64 GB", "128 GB", "256 GB", "512 GB", "1 TB"], 
            7: ["CORE I3", "CORE I5", "CORE I7", "RYZEN 3", "RYZEN 5", "RYZEN 7", "PENTIUM GOLD", "CELERON", "M1", "M2"], 
            8: ["LIBERADO", "TELCEL", "MOVISTAR", "AT&T", "UNEFON", "BAIT"],
            9: ["METAL", "VARIOS"],
            10: list(CERTIFICATES)
        }
        if os.path.exists(self.options_file):
            try:
                with open(self.options_file, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                
                if "4" in loaded or 4 in loaded:
                    self.save_options(default_options)
                    return default_options
                
                loaded_dict = {int(k): v for k, v in loaded.items()}
                if 10 not in loaded_dict:
                    # Archivo viejo: el 9 era Certificado; ahora es Rubro
                    # y Certificado pasó al 10.
                    loaded_dict[9] = ["METAL", "VARIOS"]
                loaded_dict[10] = list(CERTIFICATES)  # migra NORMAL viejo
                return loaded_dict
                
            except Exception:
                return default_options
        else:
            self.save_options(default_options)
            return default_options

    def save_options(self, options_dict=None):
        if options_dict is None:
            options_dict = self.dropdown_options
        try:
            with open(self.options_file, "w", encoding="utf-8") as f:
                json.dump(options_dict, f, indent=4, ensure_ascii=False)
        except Exception as e:
            print(f"Error saving options: {e}")

    def insert_item(self, item_id, article, brand, model, price, ram="", rom="", processor="", company="", certificate="SIN CERTIFICADO", rubro=""):
        item_id = str(item_id).upper()
        article = str(article).upper()
        brand = str(brand).upper()
        model = str(model).upper()
        ram = str(ram).upper()
        rom = str(rom).upper()
        processor = str(processor).upper()
        company = str(company).upper()
        rubro = str(rubro or "").upper()
        certificate = normalize_certificate(certificate)
        
        price_str = f"${parse_price(price):,.2f}"
        
        tag="even" if len(self.tree.get_children())%2 else "odd"
        self.tree.insert("", tk.END, values=(
            item_id, article, brand, model, price_str, ram, rom, processor, company, rubro, certificate
        ),tags=(tag,))
        self._notify()
        
    def _notify(self):
        if self.on_change:self.on_change(len(self.tree.get_children()))
    def apply_theme(self,theme):
        self.configure(bg=theme["card"])
        self.tree.tag_configure("even",background=theme["selected"])
    def clear_table(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        self._notify()
            
    def get_all_items(self):
        items = []
        for child in self.tree.get_children():
            vals = self.tree.item(child, "values")
            items.append({
                "item_id": vals[0], "article": vals[1], "brand": vals[2], "model": vals[3],
                "price": vals[4], "ram": vals[5], "rom": vals[6], "processor": vals[7],
                "company": vals[8], "rubro": vals[9] if len(vals) > 10 else "",
                "certificate": normalize_certificate(vals[10] if len(vals) > 10 else (vals[9] if len(vals) > 9 else "SIN CERTIFICADO"))
            })
        return items

    def _on_double_click(self, event):
        region = self.tree.identify("region", event.x, event.y)
        if region != "cell": return
        
        row_id = self.tree.identify_row(event.y)
        column_id = self.tree.identify_column(event.x)
        if not row_id or not column_id: return
            
        x, y, width, height = self.tree.bbox(row_id, column_id)
        col_index = int(column_id.replace("#", "")) - 1
        current_value = self.tree.item(row_id, "values")[col_index]

        edit_frame = tk.Frame(self.tree)
        edit_frame.place(x=x, y=y, width=width, height=height)
        
        var = tk.StringVar(value=current_value)
        def force_upper_trace(*args):
            val = var.get()
            if val != val.upper(): var.set(val.upper())
        var.trace_add("write", force_upper_trace)
        
        def save_edit(event=None):
            new_value = var.get().strip()
            
            if col_index == 10:
                try:
                    new_value = normalize_certificate(new_value)
                except ValueError:
                    messagebox.showwarning("Certificado inválido",
                        "Usa SIN CERTIFICADO, BASICO o PREMIUM. No se cambió.")
                    edit_frame.destroy()
                    return
            if col_index == 4:
                try:
                    new_value = f"${parse_price(new_value):,.2f}"
                except ValueError:
                    messagebox.showwarning("Precio inválido", "El precio debe ser un número mayor a cero. No se cambió.")
                    edit_frame.destroy()
                    return
            
            values = list(self.tree.item(row_id, "values"))
            values[col_index] = new_value
            self.tree.item(row_id, values=values)
            
            if col_index in self.dropdown_options and col_index not in (9, 10):
                if new_value not in self.dropdown_options[col_index]:
                    self.dropdown_options[col_index].append(new_value)
                    self.save_options() 
            
            edit_frame.destroy();self._notify()
        def cancel_edit(event=None):
            edit_frame.destroy()

        if col_index in self.dropdown_options:
            input_widget = ttk.Combobox(edit_frame, values=self.dropdown_options[col_index], textvariable=var)
            input_widget.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            
            btn = tk.Button(edit_frame, text="+", bg="green", fg="white", font=("Arial", 8, "bold"), command=save_edit)
            btn.pack(side=tk.RIGHT)
        else:
            input_widget = ttk.Entry(edit_frame, textvariable=var)
            input_widget.pack(fill=tk.BOTH, expand=True)

        input_widget.focus()
        input_widget.icursor(tk.END)
        input_widget.bind("<Return>", save_edit)
        input_widget.bind("<Escape>", cancel_edit)

    def update_all_certificates(self, new_cert):
        """Actualiza la columna de certificado para todos los registros en la tabla."""
        for child in self.tree.get_children():
            vals = list(self.tree.item(child, "values"))
            if len(vals) >= 11:
                vals[10] = normalize_certificate(new_cert)
            elif len(vals) == 10:
                vals[9] = normalize_certificate(new_cert)
            self.tree.item(child, values=vals)
