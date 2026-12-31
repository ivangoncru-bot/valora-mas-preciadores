import tkinter as tk
from tkinter import ttk

class ControlPanel(ttk.Frame):
    def __init__(self, parent, on_cert_change=None): # <--- AGREGAMOS EL on_cert_change
        super().__init__(parent)

        
        # Columna 1: Tamaño
        size_frame = ttk.LabelFrame(self, text="Tamaño de Etiqueta", padding="10")
        size_frame.grid(row=0, column=0, padx=10, pady=5, sticky="n")
        
        self.size_var = tk.StringVar(value="1/8")
        sizes = [
            ("Tamaño 1/8 (8 por hoja)", "1/8"), 
            ("Tamaño 1/4 (4 por hoja)", "1/4"), 
            ("Tamaño 1/2 (2 por hoja)", "1/2"), 
            ("Tamaño 1 (Hoja completa)", "1"), 
            ("Joyería y Relojes (3x5 cm)", "JOYERIA"),
            ("Etiqueta Colgante (7x11 cm)", "COLGANTE"), # <--- AQUÍ ESTÁ LA NUEVA OPCIÓN
            ("Equipos Celulares (Vertical)", "CELULARES"),
            ("Cómputo / Laptops (Horizontal)", "COMPUTO")
        ]
        
        for text, val in sizes:
            ttk.Radiobutton(size_frame, text=text, variable=self.size_var, value=val).pack(anchor=tk.W, pady=2)

        # Columna 2: Certificado
        cert_frame = ttk.LabelFrame(self, text="Tipo de Venta / Certificado", padding="10")
        cert_frame.grid(row=0, column=1, padx=10, pady=5, sticky="n")
        
        self.cert_var = tk.StringVar(value="SIN CERTIFICADO")
        certs = [
            ("Normal (SIN Certificado)", "SIN CERTIFICADO"),
            ("Con Certificado BÁSICO", "BASICO"), 
            ("Con Certificado PREMIUM", "PREMIUM")
        ]
        
        for text, val in certs:
            ttk.Radiobutton(cert_frame, text=text, variable=self.cert_var, value=val).pack(anchor=tk.W, pady=2)
            
        if on_cert_change:
            self.cert_var.trace_add("write", lambda *args: on_cert_change(self.cert_var.get()))


        # Columna 3: Estilo Visual
        style_frame = ttk.LabelFrame(self, text="Estilo Visual", padding="10")
        style_frame.grid(row=0, column=2, padx=10, pady=5, sticky="n")
        
        self.style_var = tk.StringVar(value="CLASICO")
        styles = [
            ("Clásico (Líneas Valora)", "CLASICO"), 
            ("Híbrido (Modular Gris)", "HIBRIDO")
        ]
        
        for text, val in styles:
            ttk.Radiobutton(style_frame, text=text, variable=self.style_var, value=val).pack(anchor=tk.W, pady=2)

        # Columna 4: NUEVO SELECTOR DE SUCURSAL
        branch_frame = ttk.LabelFrame(self, text="Sucursal (Diseño)", padding="10")
        branch_frame.grid(row=0, column=3, padx=10, pady=5, sticky="n")
        
        self.branch_var = tk.StringVar(value="VALORA_MAS")
        branches = [
            ("Valora Más (Morado/Naranja)", "VALORA_MAS"), 
            ("Gigantes (Verde/Dorado)", "GIGANTES")
        ]
        
        for text, val in branches:
            ttk.Radiobutton(branch_frame, text=text, variable=self.branch_var, value=val).pack(anchor=tk.W, pady=2)

    def get_print_settings(self):
        """
        Exporta la configuración actual seleccionada en el panel.
        
        Returns:
            dict: Mapeo de tamaño, certificado, estilo y sucursal para el motor PDF.
        """
        return {
            "size": self.size_var.get(),
            "certificate": self.cert_var.get(),
            "style": self.style_var.get(),
            "branch": self.branch_var.get()
        }