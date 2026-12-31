import tkinter as tk
from tkinter import ttk
from src.ui.theme import theme_for

class ControlPanel(tk.Frame):
    """Tarjetas de opciones; misma API y valores que antes."""
    def __init__(self,parent,on_cert_change=None,on_branch_change=None):
        self.theme=theme_for("VALORA_MAS")
        super().__init__(parent,bg=self.theme["bg"])
        self.on_branch_change=on_branch_change
        self.size_var=tk.StringVar(value="1/8")
        self.cert_var=tk.StringVar(value="SIN CERTIFICADO")
        self.style_var=tk.StringVar(value="CLASICO")
        self.branch_var=tk.StringVar(value="VALORA_MAS")
        groups=[
         ("Tamaño de etiqueta",self.size_var,[("1/8 · 8 por hoja","1/8"),("1/4 · 4 por hoja","1/4"),("1/2 · 2 por hoja","1/2"),("Hoja completa","1"),("Joyería 3×5 cm","JOYERIA"),("Colgante 7×11 cm","COLGANTE"),("Celulares vertical","CELULARES"),("Cómputo horizontal","COMPUTO")]),
         ("Certificado",self.cert_var,[("Sin certificado","SIN CERTIFICADO"),("Básico","BASICO"),("Premium","PREMIUM")]),
         ("Estilo visual",self.style_var,[("Clásico · Líneas Valora","CLASICO"),("Híbrido · Modular gris","HIBRIDO")]),
         ("Diseño / sucursal",self.branch_var,[("Valora Más · Morado","VALORA_MAS"),("Gigantes · Verde","GIGANTES")]),
        ]
        self.cards=[];self.radios=[]
        for col,(title,var,options) in enumerate(groups):
            card=tk.Frame(self,bg="white",highlightbackground=self.theme["border"],highlightthickness=1,padx=14,pady=12)
            card.grid(row=0,column=col,sticky="nsew",padx=(0 if col==0 else 6,0 if col==3 else 6))
            self.columnconfigure(col,weight=1,uniform="cards")
            label=tk.Label(card,text=title,bg="white",fg=self.theme["text"],font=("Segoe UI",11,"bold"),anchor="w")
            label.pack(fill="x",pady=(0,7));self.cards.append((card,label))
            for text,val in options:
                rb=tk.Radiobutton(card,text=text,variable=var,value=val,bg="white",fg=self.theme["text"],activebackground="white",selectcolor="white",font=("Segoe UI",9),anchor="w",highlightthickness=0,bd=0,cursor="hand2")
                rb.pack(fill="x",anchor="w",pady=1);self.radios.append(rb)
        if on_cert_change:
            self.cert_var.trace_add("write",lambda *a:on_cert_change(self.cert_var.get()))
        self.branch_var.trace_add("write",lambda *a:self.apply_theme(self.branch_var.get(),notify=True))
    def apply_theme(self,branch,notify=False):
        self.theme=theme_for(branch);t=self.theme
        self.configure(bg=t["bg"])
        for card,label in self.cards:
            card.configure(bg=t["card"],highlightbackground=t["border"]);label.configure(bg=t["card"],fg=t["text"])
        for rb in self.radios:rb.configure(bg=t["card"],fg=t["text"],activebackground=t["card"],selectcolor=t["card"])
        if notify and self.on_branch_change:self.on_branch_change(branch)
    def get_print_settings(self):
        return {"size":self.size_var.get(),"certificate":self.cert_var.get(),"style":self.style_var.get(),"branch":self.branch_var.get()}
