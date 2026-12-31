import tkinter as tk
from tkinter import ttk

class SpecEditDialog(tk.Toplevel):
    """
    Dialog box modal para editar especificaciones técnicas de artículos.
    Bloquea la ventana principal hasta que el usuario guarda o cancela.
    """
    def __init__(self, parent, current_values, save_callback):
        super().__init__(parent)
        
        self.title("Editar Especificaciones")
        self.geometry("320x250")
        self.resizable(False, False)
        
        # Make the window modal (blocks interaction with the main window)
        self.transient(parent)
        self.grab_set()
        
        # current_values: (ram, rom, processor, company)
        self.current_values = current_values
        self.save_callback = save_callback
        
        self._create_widgets()
        
        # Center the dialog relative to the parent window
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() // 2) - (self.winfo_width() // 2)
        y = parent.winfo_rooty() + (parent.winfo_height() // 2) - (self.winfo_height() // 2)
        self.geometry(f"+{x}+{y}")

    def _create_widgets(self):
        main_frame = ttk.Frame(self, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # Predefined options based on Valora Más inventory data
        ram_options = ["", "2 GB", "4 GB", "6 GB", "8 GB", "12 GB", "16 GB", "32 GB", "64 GB"]
        rom_options = ["", "32 GB", "64 GB", "128 GB", "256 GB", "512 GB", "1 TB", "2 TB"]
        processor_options = [
            "NINGUNO", "CORE I3", "CORE I5", "CORE I7", "CORE I9", 
            "RYZEN 3", "RYZEN 5", "RYZEN 7", "RYZEN 9", 
            "AMD A4", "AMD A6", "AMD A8", "AMD A10", "INTEL CELERON", "INTEL PENTIUM"
        ]
        company_options = ["", "TELCEL", "MOVISTAR", "AT&T", "UNEFON", "BAIT", "OUI", "LIBERADO"]

        # 1. RAM
        ttk.Label(main_frame, text="RAM:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.ram_cb = ttk.Combobox(main_frame, values=ram_options, state="normal", width=20)
        self.ram_cb.grid(row=0, column=1, pady=5, padx=5)
        self.ram_cb.set(self.current_values[0] or "")

        # 2. ROM
        ttk.Label(main_frame, text="ROM:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.rom_cb = ttk.Combobox(main_frame, values=rom_options, state="normal", width=20)
        self.rom_cb.grid(row=1, column=1, pady=5, padx=5)
        self.rom_cb.set(self.current_values[1] or "")

        # 3. Processor
        ttk.Label(main_frame, text="Procesador:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.processor_cb = ttk.Combobox(main_frame, values=processor_options, state="normal", width=20)
        self.processor_cb.grid(row=2, column=1, pady=5, padx=5)
        self.processor_cb.set(self.current_values[2] if self.current_values[2] else "NINGUNO")

        # 4. Company
        ttk.Label(main_frame, text="Compañía:").grid(row=3, column=0, sticky=tk.W, pady=5)
        self.company_cb = ttk.Combobox(main_frame, values=company_options, state="normal", width=20)
        self.company_cb.grid(row=3, column=1, pady=5, padx=5)
        self.company_cb.set(self.current_values[3] or "")

        # Buttons Frame
        btn_frame = ttk.Frame(main_frame)
        btn_frame.grid(row=4, column=0, columnspan=2, pady=20)

        save_btn = ttk.Button(btn_frame, text="Guardar", command=self._on_save)
        save_btn.pack(side=tk.LEFT, padx=5)

        cancel_btn = ttk.Button(btn_frame, text="Cancelar", command=self.destroy)
        cancel_btn.pack(side=tk.LEFT, padx=5)

    def _on_save(self):
        """Fetches the selected values, triggers the callback, and closes the dialog."""
        new_values = (
            self.ram_cb.get().upper().strip(),
            self.rom_cb.get().upper().strip(),
            self.processor_cb.get().upper().strip(),
            self.company_cb.get().upper().strip()
        )
        self.save_callback(new_values)
        self.destroy()