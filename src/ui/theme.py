"""Tema visual Moderno morado / Gigantes para Tkinter."""
THEMES={
 "VALORA_MAS":{"name":"Valora Más","sidebar":"#4b1478","sidebar2":"#5e1b96","accent":"#7c3aed","accent_dark":"#5b21b6","cta":"#f97316","cta_dark":"#ea580c","bg":"#f3eefc","card":"#ffffff","border":"#ddd0f5","heading":"#e7defa","text":"#211631","muted":"#6d6480","selected":"#ede7ff"},
 "GIGANTES":{"name":"Gigantes","sidebar":"#064e3b","sidebar2":"#065f46","accent":"#059669","accent_dark":"#047857","cta":"#d97706","cta_dark":"#b45309","bg":"#eef7f1","card":"#ffffff","border":"#c7e4d2","heading":"#dcefe3","text":"#17251d","muted":"#5f7167","selected":"#e2f2e7"},
}
def theme_for(branch): return THEMES.get(branch,THEMES["VALORA_MAS"])
