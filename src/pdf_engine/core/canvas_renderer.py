import os
import sys

from src.paths import resource_path

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.graphics.barcode import code128

import reportlab.graphics.barcode.usps
import reportlab.graphics.barcode.usps4s
import reportlab.graphics.barcode.code39
import reportlab.graphics.barcode.code93
import reportlab.graphics.barcode.code128

from src.logic.financial_calculator import (
    CERT_SIN, FinancialCalculator, has_certificate,
    normalize_certificate, parse_price)

class CanvasRenderer:
    def __init__(self, output_path, settings):
        self.output_path = output_path
        self.size = settings.get("size", "COMPUTO")
        self.cert_type = normalize_certificate(settings.get("certificate", CERT_SIN))
        self.branch = settings.get("branch", "VALORA_MAS")
        self.style = str(settings.get("style", "CLASICO")).upper()
        self.warnings = []
        if self.size in ["1/4", "CUARTO", "1", "CARTA"]:
            self.page_width, self.page_height = letter[1], letter[0]
        else:
            self.page_width, self.page_height = letter
        self.grid_config = self._get_grid_configuration()
            
        # 2. MOTOR DE TEMAS CON COLORES INTENSOS Y LOGOS
        if self.branch == "GIGANTES":
            # Colores súper llamativos para Gigantes
            self.valora_purple = (0.16, 0.55, 0.28) # Verde Esmeralda Intenso
            self.valora_yellow = (0.96, 0.71, 0.18) # Dorado Brillante
            self.valora_orange = (0.96, 0.71, 0.18) # Dorado Brillante
            
            # Corrección del logo principal
            logo_gigantes_jpeg = resource_path(os.path.join("assets", "images", "logos", "logo_gigantes.jpeg"))
            if os.path.exists(logo_gigantes_jpeg):
                self.logo_path = logo_gigantes_jpeg
            else:
                self.logo_path = resource_path(os.path.join("assets", "images", "logos", "logo_gigantes.jpg"))
                
            # Sello de certificado exclusivo para Gigantes
            self.sello_path = resource_path(os.path.join("assets", "images", "logos", "sello_gigantes.png"))
                
        else:
            # Colores originales intensos y logos para Valora Más
            self.logo_path = resource_path(os.path.join("assets", "images", "logos", "logo.png"))
            self.sello_path = resource_path(os.path.join("assets", "images", "logos", "sello.png"))
            
            self.valora_purple = (0.38, 0.15, 0.50) # Morado Fuerte
            self.valora_yellow = (0.95, 0.76, 0.0)  # Amarillo
            self.valora_orange = (1.0, 0.45, 0.0)   # Naranja Brillante

        self.ribbon_color = (0.35, 0.35, 0.38) if self.style == "HIBRIDO" else self.valora_purple

    @property
    def _has_certificate(self):
        return has_certificate(self.cert_type)

    @property
    def _certificate_subtitle(self):
        if self._has_certificate:
            return "LLEVAMÉ DE CONTADO Y CON CERTIFICADO"
        return "LLEVAMÉ DE CONTADO"


    @staticmethod
    def _offer_money(value):
        # Exacto: sin centavos cuando es entero, con centavos si los trae.
        return f"${value:,.0f}" if float(value).is_integer() else f"${value:,.2f}"

    def _draw_certificate_offer(self, c, center_x, top_y, max_width, finances,
                                heading_size, price_size, note_size, line_gap,
                                note="NO INCLUIDO \u00b7 P\u00cdDELO EN CAJA"):
        """Oferta de certificado para etiquetas SIN certificado.

        Ocupa la caja izquierda que quedaba vac\u00eda. Dice \u00abAGREGA
        CERTIFICADO\u00bb con el precio total b\u00e1sico/premium (la misma
        l\u00f3gica de siempre: +5% / +10% sobre el precio base) y aclara
        que no viene incluido: nunca dice que la prenda ya lo lleva,
        no lleva sello ni \u00abPROTEGE TU PATRIMONIO\u00bb.
        """
        lines = [
            ("AGREGA CERTIFICADO", heading_size, self.valora_orange),
            (f"B\u00c1SICO: {self._offer_money(finances['total_basic'])}",
             price_size, (0, 0, 0)),
            (f"PREMIUM: {self._offer_money(finances['total_premium'])}",
             price_size, (0, 0, 0)),
            (note, note_size, self.valora_purple),
        ]
        y = top_y
        for text, size, color in lines:
            c.setFillColorRGB(*color)
            self._draw_adaptive_text(c, center_x, y, text,
                                     "Helvetica-Bold", size, max_width, "center")
            y -= line_gap
        c.setFillColorRGB(0, 0, 0)

    def _draw_adaptive_text(self, c, pos_x, pos_y, text, font_name, max_size, max_width, align="left"):
        f_size = max_size
        c.setFont(font_name, f_size)
        text = str(text)
        while c.stringWidth(text, font_name, f_size) > max_width and f_size > 4:
            f_size -= 0.5
            c.setFont(font_name, f_size)
        while text and c.stringWidth(text, font_name, f_size) > max_width:
            text = text[:-2].rstrip() + "…" if len(text) > 2 else ""
            
        if align == "center":
            c.drawCentredString(pos_x, pos_y, text)
        elif align == "right":
            c.drawRightString(pos_x, pos_y, text)
        else:
            c.drawString(pos_x, pos_y, text)

    def _raw_grid_configuration(self):
        if self.size == "COLGANTE": 
            # 70x110 mm. Caben 4 por hoja tamaño Carta (2 columnas x 2 filas)
            return {"cols": 2, "rows": 2, "width": 70 * mm, "height": 110 * mm, "margin_x": 30 * mm, "margin_y": 20 * mm, "gap_x": 10 * mm, "gap_y": 10 * mm}
        elif self.size == "JOYERIA": 
            return {"cols": 6, "rows": 5, "width": 30 * mm, "height": 50 * mm, "margin_x": 8 * mm, "margin_y": 6 * mm, "gap_x": 4 * mm, "gap_y": 4 * mm}
        elif self.size in ["1/8", "OCTAVO"]: 
            return {"cols": 2, "rows": 4, "width": 90 * mm, "height": 60 * mm, "margin_x": 12 * mm, "margin_y": 12 * mm, "gap_x": 5 * mm, "gap_y": 5 * mm}
        elif self.size in ["1/4", "CUARTO"]: 
            return {"cols": 2, "rows": 2, "width": 120 * mm, "height": 70 * mm, "margin_x": 15 * mm, "margin_y": 30 * mm, "gap_x": 5 * mm, "gap_y": 5 * mm}
        elif self.size in ["1/2", "MEDIA"]: 
            return {"cols": 1, "rows": 2, "width": 190 * mm, "height": 120 * mm, "margin_x": 13 * mm, "margin_y": 15 * mm, "gap_x": 0 * mm, "gap_y": 10 * mm}
        elif self.size == "COMPUTO": 
            return {"cols": 1, "rows": 2, "width": 130 * mm, "height": 80 * mm, "margin_x": 42 * mm, "margin_y": 25 * mm, "gap_x": 0 * mm, "gap_y": 20 * mm}
        elif self.size == "CELULARES": 
            return {"cols": 3, "rows": 3, "width": 60 * mm, "height": 86 * mm, "margin_x": 12 * mm, "margin_y": 8 * mm, "gap_x": 5 * mm, "gap_y": 3 * mm}
        else: 
            return {"cols": 1, "rows": 1, "width": 250 * mm, "height": 190 * mm, "margin_x": 14 * mm, "margin_y": 12 * mm, "gap_x": 0 * mm, "gap_y": 0 * mm}

    def _get_grid_configuration(self):
        cfg = self._raw_grid_configuration()
        total_w = cfg["cols"] * cfg["width"] + (cfg["cols"] - 1) * cfg["gap_x"]
        total_h = cfg["rows"] * cfg["height"] + (cfg["rows"] - 1) * cfg["gap_y"]
        cfg["margin_x"] = max(4 * mm, (self.page_width - total_w) / 2)
        cfg["margin_y"] = max(4 * mm, (self.page_height - total_h) / 2)
        cfg["total_width"], cfg["total_height"] = total_w, total_h
        return cfg

    def generate_pdf(self, items_data):
        if not items_data:
            raise ValueError("No hay artículos para imprimir.")
        for item in items_data:
            if not str(item.get("item_id", "")).strip():
                raise ValueError("Hay una etiqueta sin ID.")
            if str(item.get("article", "")).strip().upper() == "NO ENCONTRADO":
                raise ValueError(f"El ID {item.get('item_id')} no se encontró; no se imprime.")
            parse_price(item.get("price", 0))
            item["certificate"] = normalize_certificate(
                item.get("certificate", self.cert_type))

        c = canvas.Canvas(self.output_path, pagesize=(self.page_width, self.page_height))
        config = self.grid_config
        current_item_idx = 0
        total_items = len(items_data)
        
        pdf_dibujado = False
        
        while current_item_idx < total_items:
            for row in range(config["rows"]):
                for col in range(config["cols"]):
                    if current_item_idx >= total_items: 
                        break
                    
                    item = items_data[current_item_idx]
                    
                    # Leer el certificado específico de esta prenda
                    self.cert_type = normalize_certificate(item.get("certificate", CERT_SIN))
                    
                    espacio_x = config.get("gap_x", 0) if config["cols"] > 1 else 0
                    espacio_y = config.get("gap_y", 0) if config["rows"] > 1 else 0
                    
                    x = config["margin_x"] + (col * (config["width"] + espacio_x))
                    y = self.page_height - config["margin_y"] - ((row + 1) * config["height"]) - (row * espacio_y)
                    
                    if self.size == "JOYERIA":
                        self._draw_jewelry_tag(c, x, y, config["width"], config["height"], item)
                    elif self.size == "CELULARES":
                        self._draw_cellphone_tag(c, x, y, config["width"], config["height"], item)
                    elif self.size == "COMPUTO":
                        self._draw_computo_tag(c, x, y, config["width"], config["height"], item)
                    elif self.size == "COLGANTE": 
                        self._draw_colgante_tag(c, x, y, config["width"], config["height"], item)
                    elif self.size in ["1/8", "OCTAVO"]:
                        self._render_scaled_template(c, x, y, config["width"], config["height"], item)
                    elif self.size in ["1/4", "CUARTO"]:
                        self._draw_small_tag(c, x, y, config["width"], config["height"], item)
                    elif self.size in ["1/2", "MEDIA"]:
                        self._draw_half_tag(c, x, y, config["width"], config["height"], item)
                    elif self.size in ["1", "CARTA"]:
                        self._draw_full_tag(c, x, y, config["width"], config["height"], item)
                    
                    pdf_dibujado = True
                    current_item_idx += 1
            if current_item_idx < total_items: 
                c.showPage()
                
        if not pdf_dibujado:
            c.drawString(100, 100, "Error interno: Tamaño no reconocido.")
            
        c.save()

    def _draw_hanger_outline(self, c, x, y, w, h, tw, th, r, offset=0):
        ox = x + offset
        oy = y + offset
        ow = w - 2*offset
        oh = h - 2*offset
        otw = tw - 2*offset
        oth = th
        
        p = c.beginPath()
        p.moveTo(ox + r, oy)
        p.lineTo(ox + ow - r, oy)
        p.arcTo(ox + ow - 2*r, oy, ox + ow, oy + 2*r, 270, 90)
        p.lineTo(ox + ow, oy + oh - oth - r)
        p.arcTo(ox + ow - 2*r, oy + oh - oth - 2*r, ox + ow, oy + oh - oth, 0, 90)
        
        p.lineTo(ox + ow/2 + otw/2, oy + oh - oth)
        p.lineTo(ox + ow/2 + otw/2, oy + oh - r)
        p.arcTo(ox + ow/2 + otw/2 - 2*r, oy + oh - 2*r, ox + ow/2 + otw/2, oy + oh, 0, 90)
        
        p.lineTo(ox + ow/2 - otw/2 + r, oy + oh)
        p.arcTo(ox + ow/2 - otw/2, oy + oh - 2*r, ox + ow/2 - otw/2 + 2*r, oy + oh, 90, 90)
        
        p.lineTo(ox + ow/2 - otw/2, oy + oh - oth)
        p.lineTo(ox + r, oy + oh - oth)
        p.arcTo(ox, oy + oh - oth - 2*r, ox + 2*r, oy + oh - oth, 90, 90)
        
        p.lineTo(ox, oy + r)
        p.arcTo(ox, oy, ox + 2*r, oy + 2*r, 180, 90)
        p.close()
        c.drawPath(p, stroke=1, fill=0)

    def _draw_jewelry_tag(self, c, x, y, width, height, item):
        raw_price = str(item.get("price", "0")).replace("$", "").replace(",", "")
        finances = FinancialCalculator.calculate_tag_data(parse_price(raw_price), self.cert_type)

        tab_w = 11 * mm
        tab_h = 7 * mm
        radius = 1.5 * mm

        c.setLineWidth(0.3)
        c.setStrokeColorRGB(0.7, 0.7, 0.7)
        c.setDash(1, 1)
        self._draw_hanger_outline(c, x, y, width, height, tab_w, tab_h, radius, offset=0)

        c.setLineWidth(1)
        c.setStrokeColorRGB(*self.valora_purple)
        c.setDash() 
        self._draw_hanger_outline(c, x, y, width, height, tab_w, tab_h, radius, offset=1*mm)

        c.setFillColorRGB(0.9, 0.9, 0.9)
        c.setLineWidth(0.3)
        c.setStrokeColorRGB(0.7, 0.7, 0.7)
        c.circle(x + width/2, y + height - 3.5*mm, 1*mm, fill=True, stroke=True)

        y_base = y + 1*mm
        y_top = y + height - tab_h - 1*mm
        mid_x = x + width/2
        ix = x + 1*mm
        iw = width - 2*mm

        line_logo_y = y_base + 6*mm
        line_usado_y = y_base + 15*mm
        line_ribbon_bottom_y = y_top - 12.5*mm
        line_ribbon_top_y = y_top - 8.5*mm

        c.setLineWidth(0.4)
        c.setStrokeColorRGB(0.65, 0.65, 0.65)
        
        c.line(ix, line_logo_y, ix + iw, line_logo_y)
        c.line(ix, line_usado_y, ix + iw, line_usado_y)
        c.line(ix, line_ribbon_bottom_y, ix + iw, line_ribbon_bottom_y)
        c.line(ix, line_ribbon_top_y, ix + iw, line_ribbon_top_y)
        c.line(mid_x, line_logo_y, mid_x, line_ribbon_bottom_y)

        c.setFillColorRGB(0, 0, 0)
        article = str(item.get('article', 'ARTICULO')).upper()
        self._draw_adaptive_text(c, mid_x, y_top - 3*mm, article, "Helvetica-Bold", 6.5, iw - 2*mm, "center")
        
        c.setFont("Helvetica-Bold", 3.5)
        c.drawString(ix + 1*mm, y_top - 5.5*mm, "MARCA:")
        c.drawString(ix + 1*mm, y_top - 7.5*mm, "MODELO:") 
        
        brand = str(item.get('brand', '')).upper()
        model = str(item.get('model', '')).upper()
        self._draw_adaptive_text(c, ix + iw - 1*mm, y_top - 5.5*mm, brand, "Helvetica", 3.5, iw/2, "right")
        self._draw_adaptive_text(c, ix + iw - 1*mm, y_top - 7.5*mm, model, "Helvetica", 3.5, iw/2, "right")

        # CINTA MORADA
        c.setFillColorRGB(*self.valora_purple)
        subtitle = self._certificate_subtitle
        self._draw_adaptive_text(c, mid_x, line_ribbon_bottom_y + 1.2*mm, subtitle, "Helvetica-Bold", 5.5, iw - 1*mm, "center")

        if self._has_certificate:
            c.setFillColorRGB(*self.valora_orange)
            self._draw_adaptive_text(c, x + width/4, line_ribbon_bottom_y - 2*mm, "PROTEGE TU PATRIMONIO", "Helvetica-Bold", 2, (width/2) - 2*mm, "center")

            if os.path.exists(self.sello_path):
                sello_size = 6 * mm
                c.drawImage(self.sello_path, x + width/4 - sello_size/2, line_ribbon_bottom_y - 9.5*mm, width=sello_size, height=sello_size, preserveAspectRatio=True, mask='auto')

            c.setFillColorRGB(0, 0, 0)
            c.setFont("Helvetica-Bold", 2.5)
            c.drawString(ix + 1*mm, line_usado_y + 4.5*mm, "PREM:")
            c.drawString(ix + 1*mm, line_usado_y + 2*mm, "BÁS:")
            self._draw_adaptive_text(c, mid_x - 1*mm, line_usado_y + 4.5*mm, f"${finances['total_premium']:,.0f}", "Helvetica-Bold", 2.5, 6*mm, "right")
            self._draw_adaptive_text(c, mid_x - 1*mm, line_usado_y + 2*mm, f"${finances['total_basic']:,.0f}", "Helvetica-Bold", 2.5, 6*mm, "right")
        else:
            self._draw_certificate_offer(
                c, x + width/4, line_ribbon_bottom_y - 2.2*mm,
                (width/2) - 2*mm, finances, heading_size=3, price_size=3,
                note_size=2.4, line_gap=2.7*mm, note="NO INCLUIDO")

        c.setFillColorRGB(0, 0, 0)
        c.setFont("Helvetica-Bold", 3.5)
        c.drawString(mid_x + 1.5*mm, line_ribbon_bottom_y - 2.5*mm, "PRECIO:")
        
        price_str = f"${finances['final_price']:,.0f}"
        self._draw_adaptive_text(c, ix + iw - 1*mm, line_ribbon_bottom_y - 6*mm, price_str, "Helvetica-Bold", 10, (width/2) - 3*mm, "right")

        c.setLineWidth(0.3)
        c.setStrokeColorRGB(0.7, 0.7, 0.7)
        c.line(mid_x + 1.5*mm, line_ribbon_bottom_y - 7.5*mm, ix + iw - 1*mm, line_ribbon_bottom_y - 7.5*mm)

        c.setFont("Helvetica", 2.5)
        c.drawString(mid_x + 1.5*mm, line_ribbon_bottom_y - 10*mm, "APÁRTAME CON:")
        self._draw_adaptive_text(c, ix + iw - 1*mm, line_ribbon_bottom_y - 10*mm, f"${finances['downpayment']:,.0f}", "Helvetica-Bold", 2.5, 6*mm, "right")

        c.drawString(mid_x + 1.5*mm, line_ribbon_bottom_y - 12*mm, "Plazos:")
        c.drawRightString(ix + iw - 1*mm, line_ribbon_bottom_y - 12*mm, f"{finances['weeks']} Sem")

        c.setFont("Helvetica-Bold", 3)
        c.drawString(ix + 1*mm, line_usado_y - 3*mm, "ARTÍCULO USADO")
        c.setFont("Helvetica", 2)
        c.drawString(ix + 1*mm, line_usado_y - 5*mm, "Este artículo es USADO y")
        c.drawString(ix + 1*mm, line_usado_y - 7*mm, "procede de empeño.")

        id_str = str(item.get('item_id', ''))
        if id_str:
            if "RELOJ" in article:
                self._draw_adaptive_text(c, mid_x + (width/4), line_logo_y + 3.5*mm, id_str.upper(), "Helvetica-Bold", 7, (width/2) - 2*mm, "center")
            else:
                try:
                    available_w = (width / 2) - 2*mm
                    bar_w = 0.15 * mm
                    bar_h = 4 * mm
                    barcode = code128.Code128(id_str, barWidth=bar_w, barHeight=bar_h)
                    while barcode.width > available_w and bar_w > 0.05 * mm:
                        bar_w -= 0.01 * mm
                        barcode = code128.Code128(id_str, barWidth=bar_w, barHeight=bar_h)
                    
                    bc_x = mid_x + ((width/2) - barcode.width)/2
                    c.setFillColorRGB(0, 0, 0)
                    barcode.drawOn(c, bc_x, line_logo_y + 2.5*mm)
                    self._draw_adaptive_text(c, mid_x + (width/4), line_logo_y + 0.8*mm, id_str.upper(), "Helvetica", 3, available_w, "center")
                except Exception:
                    self.warnings.append(f'ID {id_str}: no se pudo generar el código de barras.')

        if os.path.exists(self.logo_path):
            logo_h = 4 * mm
            logo_w = 12 * mm
            c.drawImage(self.logo_path, mid_x - logo_w/2, y_base + 1.5*mm, width=logo_w, height=logo_h, preserveAspectRatio=True, mask='auto')

    def _draw_colgante_tag(self, c, x, y, width, height, item):
        raw_price = str(item.get("price", "0")).replace("$", "").replace(",", "")
        finances = FinancialCalculator.calculate_tag_data(parse_price(raw_price), self.cert_type)

        tab_w = 26 * mm
        tab_h = 15 * mm
        radius = 4 * mm

        c.setLineWidth(0.5)
        c.setStrokeColorRGB(0.7, 0.7, 0.7)
        c.setDash(2, 2)
        self._draw_hanger_outline(c, x, y, width, height, tab_w, tab_h, radius, offset=0)

        c.setLineWidth(2)
        c.setStrokeColorRGB(*self.valora_purple)
        c.setDash() 
        self._draw_hanger_outline(c, x, y, width, height, tab_w, tab_h, radius, offset=2*mm)

        c.setFillColorRGB(0.9, 0.9, 0.9)
        c.setLineWidth(0.5)
        c.setStrokeColorRGB(0.7, 0.7, 0.7)
        c.circle(x + width/2, y + height - 7.5*mm, 2.5*mm, fill=True, stroke=True)

        y_base = y + 2*mm
        y_top = y + height - tab_h - 2*mm
        mid_x = x + width/2
        ix = x + 2*mm
        iw = width - 4*mm

        line_logo_y = y_base + 16*mm
        line_usado_y = y_base + 36*mm
        line_ribbon_bottom_y = y_top - 26*mm
        line_ribbon_top_y = y_top - 20*mm

        c.setLineWidth(0.8)
        c.setStrokeColorRGB(0.65, 0.65, 0.65)
        
        c.line(ix, line_logo_y, ix + iw, line_logo_y)
        c.line(ix, line_usado_y, ix + iw, line_usado_y)
        c.line(ix, line_ribbon_bottom_y, ix + iw, line_ribbon_bottom_y)
        c.line(ix, line_ribbon_top_y, ix + iw, line_ribbon_top_y)
        c.line(mid_x, line_logo_y, mid_x, line_ribbon_bottom_y)

        c.setFillColorRGB(0, 0, 0)
        article = str(item.get('article', 'ARTICULO')).upper()
        self._draw_adaptive_text(c, mid_x, y_top - 6*mm, article, "Helvetica-Bold", 14, iw - 4*mm, "center")
        
        c.setFont("Helvetica-Bold", 7.5)
        c.drawString(ix + 2*mm, y_top - 12*mm, "MARCA:")
        c.drawString(ix + 2*mm, y_top - 16*mm, "MODELO:") 
        
        brand = str(item.get('brand', '')).upper()
        model = str(item.get('model', '')).upper()
        self._draw_adaptive_text(c, ix + iw - 2*mm, y_top - 12*mm, brand, "Helvetica", 7.5, (iw/2) + 10*mm, "right")
        self._draw_adaptive_text(c, ix + iw - 2*mm, y_top - 16*mm, model, "Helvetica", 7.5, (iw/2) + 10*mm, "right")

        c.setFillColorRGB(*self.valora_purple)
        subtitle = self._certificate_subtitle
        self._draw_adaptive_text(c, mid_x, line_ribbon_bottom_y + 2.2*mm, subtitle, "Helvetica-Bold", 12.5, iw - 2*mm, "center")

        if self._has_certificate:
            c.setFillColorRGB(*self.valora_orange)
            self._draw_adaptive_text(c, x + width/4, line_ribbon_bottom_y - 4*mm, "PROTEGE TU PATRIMONIO", "Helvetica-Bold", 4.5, (width/2) - 4*mm, "center")

            if os.path.exists(self.sello_path):
                sello_size = 14 * mm
                c.drawImage(self.sello_path, x + width/4 - sello_size/2, line_ribbon_bottom_y - 20*mm, width=sello_size, height=sello_size, preserveAspectRatio=True, mask='auto')

            c.setFillColorRGB(0, 0, 0)
            c.setFont("Helvetica-Bold", 6)
            c.drawString(ix + 2*mm, line_usado_y + 9*mm, "PREMIUM:")
            c.drawString(ix + 2*mm, line_usado_y + 4*mm, "BÁSICO:")
            self._draw_adaptive_text(c, mid_x - 2*mm, line_usado_y + 9*mm, f"${finances['total_premium']:,.2f}", "Helvetica-Bold", 6, 12*mm, "right")
            self._draw_adaptive_text(c, mid_x - 2*mm, line_usado_y + 4*mm, f"${finances['total_basic']:,.2f}", "Helvetica-Bold", 6, 12*mm, "right")
        else:
            self._draw_certificate_offer(
                c, x + width/4, line_ribbon_bottom_y - 6*mm,
                (width/2) - 4*mm, finances, heading_size=7, price_size=7.5,
                note_size=5, line_gap=6*mm)

        c.setFillColorRGB(0, 0, 0)
        c.setFont("Helvetica-Bold", 7.5)
        
        c.drawString(mid_x + 3*mm, line_ribbon_bottom_y - 5*mm, "PRECIO:")
        
        price_str = f"${finances['final_price']:,.0f}"
        self._draw_adaptive_text(c, ix + iw - 2*mm, line_ribbon_bottom_y - 12*mm, price_str, "Helvetica-Bold", 22, (width/2) - 6*mm, "right")

        c.setLineWidth(0.5)
        c.setStrokeColorRGB(0.7, 0.7, 0.7)
        c.line(mid_x + 3*mm, line_ribbon_bottom_y - 16*mm, ix + iw - 2*mm, line_ribbon_bottom_y - 16*mm)

        c.setFont("Helvetica", 6)
        c.drawString(mid_x + 3*mm, line_ribbon_bottom_y - 19.5*mm, "APÁRTAME CON:")
        self._draw_adaptive_text(c, ix + iw - 2*mm, line_ribbon_bottom_y - 19.5*mm, f"${finances['downpayment']:,.0f}", "Helvetica-Bold", 6, 12*mm, "right")

        c.drawString(mid_x + 3*mm, line_ribbon_bottom_y - 23.5*mm, "Págalo en:")
        c.drawRightString(ix + iw - 2*mm, line_ribbon_bottom_y - 23.5*mm, f"{finances['weeks']} Semanas")
        
        c.setFont("Helvetica", 5)
        c.drawString(mid_x + 3*mm, line_ribbon_bottom_y - 27.5*mm, "Pagos mínimos desde:")
        c.drawRightString(ix + iw - 2*mm, line_ribbon_bottom_y - 27.5*mm, f"${finances['weekly_payment']:,.2f}")

        c.setFont("Helvetica-Bold", 7.5)
        c.drawString(ix + 2*mm, line_usado_y - 6*mm, "ARTÍCULO USADO")
        c.setFont("Helvetica", 4.5)
        c.drawString(ix + 2*mm, line_usado_y - 10*mm, "Este artículo es USADO y procede")
        c.drawString(ix + 2*mm, line_usado_y - 13*mm, "de un empeño no cuenta")
        c.drawString(ix + 2*mm, line_usado_y - 16*mm, "con garantía.")

        id_str = str(item.get('item_id', ''))
        if id_str:
            if "RELOJ" in article:
                self._draw_adaptive_text(c, mid_x + (width/4), line_logo_y + 8*mm, id_str.upper(), "Helvetica-Bold", 14, (width/2) - 4*mm, "center")
            else:
                try:
                    available_w = (width / 2) - 6*mm
                    bar_w = 0.35 * mm
                    bar_h = 9 * mm
                    barcode = code128.Code128(id_str, barWidth=bar_w, barHeight=bar_h)
                    
                    while barcode.width > available_w and bar_w > 0.12 * mm:
                        bar_w -= 0.02 * mm
                        barcode = code128.Code128(id_str, barWidth=bar_w, barHeight=bar_h)
                    
                    bc_x = mid_x + ((width/2) - barcode.width)/2
                    c.setFillColorRGB(0, 0, 0)
                    barcode.drawOn(c, bc_x, line_logo_y + 6*mm)
                    self._draw_adaptive_text(c, mid_x + (width/4), line_logo_y + 2.5*mm, id_str.upper(), "Helvetica", 6, available_w, "center")
                except Exception:
                    self.warnings.append(f'ID {id_str}: no se pudo generar el código de barras.')

        if os.path.exists(self.logo_path):
            logo_h = 10 * mm
            logo_w = 28 * mm
            c.drawImage(self.logo_path, mid_x - logo_w/2, y_base + 3*mm, width=logo_w, height=logo_h, preserveAspectRatio=True, mask='auto')

    def _draw_small_tag(self, c, x, y, width, height, item):
        raw_price = str(item.get("price", "0")).replace("$", "").replace(",", "")
        finances = FinancialCalculator.calculate_tag_data(parse_price(raw_price), self.cert_type)

        c.setLineWidth(1.5)
        c.setStrokeColorRGB(0.65, 0.65, 0.65)
        c.rect(x, y, width, height)

        y_top = y + height
        y_header = y_top - 16 * mm 
        y_ribbon = y_header - 8 * mm 
        y_footer = y + 18 * mm 
        
        mid_x = x + (width * 0.42) 

        c.line(x, y_header, x + width, y_header)
        c.line(x, y_ribbon, x + width, y_ribbon)
        c.line(x, y_footer, x + width, y_footer)
        c.line(mid_x, y_ribbon, mid_x, y) 
        
        y_price_div = y_ribbon - 10 * mm
        c.line(mid_x, y_price_div, x + width, y_price_div)

        c.setFillColorRGB(*self.ribbon_color)
        c.rect(x, y_ribbon, width, 8*mm, fill=True, stroke=True)

        c.setFillColorRGB(0, 0, 0)
        article = str(item.get('article', 'ARTICULO')).upper()
        self._draw_adaptive_text(c, x + width/2, y_top - 5*mm, article, "Helvetica-Bold", 12.5, width * 0.8, "center")

        c.setFont("Helvetica-Bold", 9.5)
        c.drawString(x + 2*mm, y_top - 10*mm, "MARCA:")
        brand = str(item.get('brand', '')).upper()
        self._draw_adaptive_text(c, x + width/2, y_top - 10*mm, brand, "Helvetica-Bold", 9.5, (width/2)-10*mm, "center")
        
        c.setFont("Helvetica-Bold", 9.5)
        c.drawString(x + 2*mm, y_top - 15*mm, "MODELO:")
        model = str(item.get('model', '')).upper()
        self._draw_adaptive_text(c, x + width/2, y_top - 15*mm, model, "Helvetica-Bold", 9.5, (width/2)-10*mm, "center")
        
        if os.path.exists(self.logo_path): 
            c.drawImage(self.logo_path, x + width - 32*mm, y_top - 15*mm, width=30*mm, height=13*mm, preserveAspectRatio=True, mask='auto')

        c.setFillColorRGB(1, 1, 1)
        subtitle = self._certificate_subtitle
        self._draw_adaptive_text(c, x + width/2, y_ribbon + 2*mm, subtitle, "Helvetica-Bold", 16.5, width - 4*mm, "center")

        if self._has_certificate:
            c.setFillColorRGB(*self.valora_orange)
            self._draw_adaptive_text(c, x + (width * 0.42)/2, y_ribbon - 4*mm, "PROTEGE TU PATRIMONIO", "Helvetica-Bold", 7.5, (width * 0.42)-2*mm, "center")
        
            if os.path.exists(self.sello_path):
                sello_size = 14*mm
                c.drawImage(self.sello_path, x + (width * 0.42)/2 - sello_size/2, y_ribbon - 19*mm, width=sello_size, height=sello_size, preserveAspectRatio=True, mask='auto')
        
            c.setFillColorRGB(0, 0, 0)
            c.setFont("Helvetica-Bold", 8.5)
            c.drawString(x + 2*mm, y_footer + 5*mm, "PREMIUM:")
            c.drawString(x + 2*mm, y_footer + 1.5*mm, "BASICO:")
        
            self._draw_adaptive_text(c, mid_x - 2*mm, y_footer + 5*mm, f"${finances['total_premium']:,.2f}", "Helvetica-Bold", 8.5, 20*mm, "right")
            self._draw_adaptive_text(c, mid_x - 2*mm, y_footer + 1.5*mm, f"${finances['total_basic']:,.2f}", "Helvetica-Bold", 8.5, 20*mm, "right")
        else:
            self._draw_certificate_offer(
                c, x + (width * 0.42)/2, y_ribbon - 7*mm,
                (width * 0.42) - 4*mm, finances, heading_size=10,
                price_size=10, note_size=7.5, line_gap=6.5*mm)

        # Sin certificado la oferta ya deja el color en negro;
        # sin esto el precio/apartado quedaban en blanco sobre blanco.
        c.setFillColorRGB(0, 0, 0)
        c.setFont("Helvetica-Bold", 13)
        c.drawString(mid_x + 2*mm, y_price_div + 3.5*mm, "PRECIO:")
        self._draw_adaptive_text(c, x + width - 2*mm, y_price_div + 3*mm, f"${finances['final_price']:,.0f}", "Helvetica-Bold", 22, (width * 0.58)-20*mm, "right")
        
        c.setFont("Helvetica-Bold", 7.5)
        c.drawString(mid_x + 2*mm, y_price_div - 4*mm, "A P A R T A M E   C O N :")
        self._draw_adaptive_text(c, x + width - 2*mm, y_price_div - 4*mm, f"${finances['downpayment']:,.0f}", "Helvetica-Bold", 11, 20*mm, "right")
        
        c.setFont("Helvetica-Bold", 8.5)
        c.drawString(mid_x + 2*mm, y_price_div - 9*mm, "Pagalo en plazo:")
        self._draw_adaptive_text(c, x + width - 2*mm, y_price_div - 9*mm, f"{finances['weeks']} Semanas", "Helvetica-Bold", 9.5, 30*mm, "right")
        
        c.setFont("Helvetica-Bold", 7.5)
        c.drawString(mid_x + 2*mm, y_footer + 1.5*mm, "Con pagos minimos desde")
        self._draw_adaptive_text(c, x + width - 2*mm, y_footer + 1.5*mm, f"${finances['weekly_payment']:,.2f}", "Helvetica-Bold", 9.5, 25*mm, "right")

        c.setFont("Helvetica-Bold", 10.5)
        c.drawString(x + 2*mm, y + 12*mm, "ARTICULO USADO")
        
        c.setFont("Helvetica-Bold", 6.5)
        c.drawString(x + 2*mm, y + 6*mm, "Este articulo es USADO y procede de")
        c.drawString(x + 2*mm, y + 3.5*mm, "un empeño no cuenta con garantia.")

        id_str = str(item.get('item_id', ''))
        if id_str:
            try:
                available_w = (width - (width * 0.42)) - 8*mm 
                bar_w = 0.38 * mm  
                bar_h = 12.5 * mm  
                
                barcode = code128.Code128(id_str, barWidth=bar_w, barHeight=bar_h)
                
                while barcode.width > available_w and bar_w > 0.18 * mm:
                    bar_w -= 0.02 * mm
                    barcode = code128.Code128(id_str, barWidth=bar_w, barHeight=bar_h)
                
                bc_x = mid_x + ((width - (width * 0.42)) - barcode.width) / 2
                
                c.setFillColorRGB(1, 1, 1)
                c.rect(bc_x - 3*mm, y + 3*mm, barcode.width + 6*mm, bar_h + 2*mm, fill=True, stroke=False)
                c.setFillColorRGB(0, 0, 0)
                barcode.drawOn(c, bc_x, y + 4*mm)
                
                self._draw_adaptive_text(c, mid_x + (width - (width * 0.42))/2, y + 1.5*mm, id_str, "Helvetica-Bold", 8.5, available_w, "center")
            except Exception:
                self.warnings.append(f'ID {id_str}: no se pudo generar el código de barras.')

    def _draw_half_tag(self, c, x, y, width, height, item):
        self._render_scaled_template(c, x, y, width, height, item)

    def _draw_full_tag(self, c, x, y, width, height, item):
        self._render_scaled_template(c, x, y, width, height, item)

    def _render_scaled_template(self, c, x, y, target_width, target_height, item):
        base_w = 120 * mm
        base_h = 70 * mm
        
        scale = min(target_width / base_w, target_height / base_h)
        scaled_w = base_w * scale
        scaled_h = base_h * scale
        
        offset_x = x + (target_width - scaled_w) / 2
        offset_y = y + (target_height - scaled_h) / 2
        
        c.saveState()
        c.translate(offset_x, offset_y)
        c.scale(scale, scale)
        
        self._draw_small_tag(c, 0, 0, base_w, base_h, item)
        c.restoreState()

    def _draw_cellphone_tag(self, c, x, y, width, height, item):
        c.setLineWidth(1.5)
        c.setStrokeColorRGB(0.65, 0.65, 0.65)
        c.rect(x, y, width, height)
        
        raw_price = str(item.get("price", "0")).replace("$", "").replace(",", "")
        finances = FinancialCalculator.calculate_tag_data(parse_price(raw_price), self.cert_type)

        if os.path.exists(self.logo_path): 
            c.drawImage(self.logo_path, x + width - 23*mm, y + height - 12*mm, width=20*mm, height=8*mm, preserveAspectRatio=True, mask='auto')
        
        c.setFillColorRGB(0, 0, 0)
        article = str(item.get('article', 'ARTICULO')).upper()
        brand = str(item.get('brand', 'NO ENCONTRADO')).upper()
        model = str(item.get('model', 'REVISAR SISTEMA')).upper()
        
        self._draw_adaptive_text(c, x + 2*mm, y + height - 4*mm, article, "Helvetica-Bold", 10, width - 26*mm)
        self._draw_adaptive_text(c, x + 2*mm, y + height - 8.5*mm, brand, "Helvetica-Bold", 12.5, width - 26*mm)
        self._draw_adaptive_text(c, x + 2*mm, y + height - 13*mm, model, "Helvetica-Bold", 9.5, width - 26*mm)

        ribbon_y = y + height - 20*mm
        c.setFillColorRGB(*self.ribbon_color)
        c.rect(x, ribbon_y, width, 5.5*mm, fill=True, stroke=False)
        c.setFillColorRGB(1, 1, 1)
        
        subtitle = self._certificate_subtitle
        self._draw_adaptive_text(c, x + width/2, ribbon_y + 1.5*mm, subtitle, "Helvetica-Bold", 9, width - 2*mm, "center")

        c.setFillColorRGB(0, 0, 0)
        self._draw_adaptive_text(c, x + width/2, ribbon_y - 15*mm, f"${finances['final_price']:,.0f}", "Helvetica-Bold", 32, width - 4*mm, "center")

        pay_hdr_y = ribbon_y - 21*mm
        c.setFillColorRGB(0.85, 0.85, 0.85)
        c.rect(x, pay_hdr_y, width, 4.5*mm, fill=True, stroke=True)
        c.setFillColorRGB(0, 0, 0)
        c.setFont("Helvetica-Bold", 8)
        c.drawString(x + 2*mm, pay_hdr_y + 1*mm, "APARTAME")
        c.drawString(x + width/2 + 2*mm, pay_hdr_y + 1*mm, "PAGOS DE:")

        pay_val_y = pay_hdr_y - 7.5*mm
        c.rect(x, pay_val_y, width/2, 7.5*mm, fill=False, stroke=True)
        c.rect(x+width/2, pay_val_y, width/2, 7.5*mm, fill=False, stroke=True)
        
        self._draw_adaptive_text(c, x + width/4, pay_val_y + 1.8*mm, f"${finances['downpayment']:,.2f}", "Helvetica-Bold", 11, (width/2) - 4*mm, "center")
        self._draw_adaptive_text(c, x + (width * 0.75), pay_val_y + 1.8*mm, f"${finances['weekly_payment']:,.2f}", "Helvetica-Bold", 11, (width/2) - 4*mm, "center")

        spec_hdr_y = pay_val_y - 5.5*mm
        c.setFillColorRGB(*self.ribbon_color)
        c.rect(x, spec_hdr_y, width, 5.5*mm, fill=True, stroke=True)
        c.setFillColorRGB(1, 1, 1)
        self._draw_adaptive_text(c, x + width/2, spec_hdr_y + 1.5*mm, "CARACTERISTICAS", "Helvetica-Bold", 9, width - 4*mm, "center")

        spec_box_y = spec_hdr_y - 13*mm
        w_left = width * 0.38 
        w_right = width * 0.62
        
        c.setFillColorRGB(0, 0, 0)
        c.rect(x, spec_box_y, w_left, 13*mm, fill=False, stroke=True)
        c.rect(x + w_left, spec_box_y, w_right, 13*mm, fill=False, stroke=True)

        if self._has_certificate and os.path.exists(self.sello_path):
            sello_size = 11*mm
            c.drawImage(self.sello_path, x + (w_left - sello_size)/2, spec_box_y + 1*mm, width=sello_size, height=sello_size, preserveAspectRatio=True, mask='auto')
        elif not self._has_certificate:
            self._draw_certificate_offer(
                c, x + w_left/2, spec_box_y + 10.6*mm, w_left - 2*mm,
                finances, heading_size=5, price_size=5.5, note_size=4.5,
                line_gap=3.1*mm, note="NO INCLUIDO")

        c.setDash(1, 1.5)
        c.line(x + w_left, spec_box_y + 8.5*mm, x + width, spec_box_y + 8.5*mm)
        c.line(x + w_left, spec_box_y + 4.5*mm, x + width, spec_box_y + 4.5*mm)
        c.setDash()

        sx = x + w_left
        c.setFont("Helvetica-Bold", 8)
        
        c.drawString(sx + 2*mm, spec_box_y + 9.5*mm, "ROM")
        rom_val = str(item.get('rom', '')).strip().upper()
        if rom_val and not rom_val.endswith('GB') and rom_val not in ["NINGUNO", "NAN", ""]: 
            rom_val += ' GB'
        self._draw_adaptive_text(c, x + width - 2*mm, spec_box_y + 9.5*mm, rom_val, "Helvetica-Bold", 8, w_right - 8*mm, "right")

        c.drawString(sx + 2*mm, spec_box_y + 5.5*mm, "RAM")
        ram_val = str(item.get('ram', '')).strip().upper()
        if ram_val and not ram_val.endswith('GB') and ram_val not in ["NINGUNO", "NAN", ""]: 
            ram_val += ' GB'
        self._draw_adaptive_text(c, x + width - 2*mm, spec_box_y + 5.5*mm, ram_val, "Helvetica-Bold", 8, w_right - 8*mm, "right")

        c.setFillColorRGB(*self.ribbon_color)
        bg_w = w_right * 0.48
        c.rect(x + width - bg_w, spec_box_y + 0.5*mm, bg_w - 0.5*mm, 3.5*mm, fill=True, stroke=False)
        c.setFillColorRGB(0, 0, 0)
        c.setFont("Helvetica-Bold", 7.5)
        c.drawString(sx + 2*mm, spec_box_y + 1.2*mm, "COMPAÑÍA:")
        c.setFillColorRGB(1, 1, 1)
        comp_val = str(item.get("company", "")).strip().upper()
        if not comp_val or comp_val in ["NINGUNO", "NAN"]: 
            comp_val = "LIBERADO"
        self._draw_adaptive_text(c, x + width - 2*mm, spec_box_y + 1.2*mm, comp_val, "Helvetica-Bold", 7.5, bg_w - 2*mm, "right")

        try:
            id_str = str(item.get('item_id', ''))
            c.setFillColorRGB(0, 0, 0)
            c.setFont("Helvetica-Bold", 9)
            c.drawCentredString(x + width/2, y + 13.5*mm, f"ID: {id_str}")
            
            available_w = width - 6*mm 
            bar_w = 0.35 * mm  
            bar_h = 9 * mm  
            
            barcode = code128.Code128(id_str, barWidth=bar_w, barHeight=bar_h)
            while barcode.width > available_w and bar_w > 0.15 * mm:
                bar_w -= 0.02 * mm
                barcode = code128.Code128(id_str, barWidth=bar_w, barHeight=bar_h)
            
            bc_x = x + (width - barcode.width)/2
            
            c.setFillColorRGB(1, 1, 1)
            c.rect(bc_x - 2*mm, y + 2.5*mm, barcode.width + 4*mm, bar_h + 1*mm, fill=True, stroke=False)
            c.setFillColorRGB(0, 0, 0)
            barcode.drawOn(c, bc_x, y + 3*mm)
        except Exception:
            self.warnings.append(f"ID {item.get('item_id','')}: no se pudo generar el código de barras.")

    def _draw_computo_tag(self, c, x, y, width, height, item):
        raw_price = str(item.get("price", "0")).replace("$", "").replace(",", "")
        finances = FinancialCalculator.calculate_tag_data(parse_price(raw_price), self.cert_type)

        c.setLineWidth(1.5)
        c.setStrokeColorRGB(0.65, 0.65, 0.65)
        c.rect(x, y, width, height)

        y_ribbon_top = y + 61 * mm
        # Sin certificado se comprime un poco la tabla de
        # caracteristicas para que quepa la franja de oferta entre el
        # precio y CARACTERISTICAS (este tamano no tiene caja izquierda).
        offer = not self._has_certificate
        y_caract = y + (36 if offer else 39) * mm
        y_table_hdr = y + (30.5 if offer else 33) * mm
        y_rom = y + (24 if offer else 25.5) * mm
        y_ram = y + (17.5 if offer else 18) * mm
        y_barcode = y + 3.5 * mm
        y_price_row = y + (49.5 if offer else 48) * mm
        
        mid_x = x + (width * 0.55)

        c.setFillColorRGB(0, 0, 0)
        article = str(item.get('article', 'ARTICULO')).upper()
        brand = str(item.get('brand', 'NO ENCONTRADO')).upper()
        model = str(item.get('model', 'REVISAR SISTEMA')).upper()
        
        self._draw_adaptive_text(c, x + 3*mm, y + 74*mm, article, "Helvetica-Bold", 10, width - 40*mm)
        self._draw_adaptive_text(c, x + 3*mm, y + 69*mm, f"{brand} {model}", "Helvetica-Bold", 13.5, width - 40*mm)

        if os.path.exists(self.logo_path):
            c.drawImage(self.logo_path, x + width - 36*mm, y + 68.5*mm, width=34*mm, height=10*mm, preserveAspectRatio=True, mask='auto')

        c.setFillColorRGB(*self.ribbon_color)
        c.rect(x, y_ribbon_top, width, 7*mm, fill=True, stroke=False)

        c.setFillColorRGB(1, 1, 1)
        subtitle = self._certificate_subtitle
        self._draw_adaptive_text(c, x + width/2, y_ribbon_top + 2*mm, subtitle, "Helvetica-Bold", 12.5, width - 6*mm, "center")

        c.setFont("Helvetica-Bold", 9) 
        c.setFillColorRGB(0, 0, 0)
        
        c.drawString(x + 2*mm, y_price_row, "APÁRTAME:")
        self._draw_adaptive_text(c, x + 21*mm, y_price_row, f"${finances['downpayment']:,.2f}", "Helvetica-Bold", 11.5, 23*mm)

        c.drawString(x + width - 44*mm, y_price_row, "PAGOS DE:")
        self._draw_adaptive_text(c, x + width - 2*mm, y_price_row, f"${finances['weekly_payment']:,.2f}", "Helvetica-Bold", 11.5, 23*mm, "right")

        precio_str = f"${finances['final_price']:,.0f}"
        self._draw_adaptive_text(c, x + width/2, y_price_row - 1*mm, precio_str, "Helvetica-Bold", 42, 38*mm, "center")

        if offer:
            c.setFillColorRGB(*self.valora_orange)
            self._draw_adaptive_text(
                c, x + width/2, y_caract + 7*mm,
                f"AGREGA CERTIFICADO: BÁSICO {self._offer_money(finances['total_basic'])}"
                f" \u00b7 PREMIUM {self._offer_money(finances['total_premium'])}"
                " \u00b7 NO INCLUIDO, PÍDELO EN CAJA",
                "Helvetica-Bold", 8, width - 4*mm, "center")
            c.setFillColorRGB(0, 0, 0)

        c.setFillColorRGB(*self.ribbon_color)
        c.rect(x, y_caract, width, 5.5*mm, fill=True, stroke=False) 
        c.setFillColorRGB(1, 1, 1)
        self._draw_adaptive_text(c, x + width/2, y_caract + 1.2*mm, "C A R A C T E R I S T I C A S", "Helvetica-Bold", 10, width, "center")

        c.setFillColorRGB(0.92, 0.92, 0.92)
        c.rect(x, y_table_hdr, width, y_caract - y_table_hdr, fill=True, stroke=False)
        c.rect(x, y_rom, 15*mm, y_table_hdr - y_rom, fill=True, stroke=False)
        c.rect(x, y_ram, 15*mm, y_rom - y_ram, fill=True, stroke=False)

        c.setStrokeColorRGB(0.65, 0.65, 0.65)
        c.setLineWidth(1.5)

        c.rect(x, y_barcode, mid_x - x, 29.5*mm, fill=False, stroke=True) 
        c.rect(mid_x, y_barcode, width - (mid_x - x), 29.5*mm, fill=False, stroke=True) 

        c.line(x, y_table_hdr, x + width, y_table_hdr) 
        c.line(x, y_rom, mid_x, y_rom)             
        c.line(x, y_ram, mid_x, y_ram)             
        c.line(x + 15*mm, y_ram, x + 15*mm, y_caract) 

        c.setFillColorRGB(0, 0, 0)
        self._draw_adaptive_text(c, x + (mid_x - x)/2, y_table_hdr + 1.8*mm, "ALMACENAMIENTO", "Helvetica-Bold", 8.5, (mid_x - x), "center")
        self._draw_adaptive_text(c, mid_x + (width - (mid_x - x))/2, y_table_hdr + 1.8*mm, "PROCESADOR:", "Helvetica-Bold", 8.5, width - (mid_x - x), "center")

        c.setFont("Helvetica-Bold", 8.5)
        c.drawString(x + 2*mm, y_rom + 2.5*mm, "ROM:")
        c.drawString(x + 2*mm, y_ram + 2.5*mm, "RAM:")

        rom_val = str(item.get('rom', '')).strip().upper()
        if rom_val and not rom_val.endswith('GB') and rom_val not in ["NINGUNO", "NAN", ""]: rom_val += ' GB'
        self._draw_adaptive_text(c, x + 17*mm, y_rom + 2.5*mm, rom_val, "Helvetica-Bold", 9, (mid_x - x) - 19*mm)

        ram_val = str(item.get('ram', '')).strip().upper()
        if ram_val and not ram_val.endswith('GB') and ram_val not in ["NINGUNO", "NAN", ""]: ram_val += ' GB'
        self._draw_adaptive_text(c, x + 17*mm, y_ram + 2.5*mm, ram_val, "Helvetica-Bold", 9, (mid_x - x) - 19*mm)

        proc_box_height = y_table_hdr - y_barcode
        proc_val = str(item.get("processor", "")).strip().upper()
        proc_img_drawn = False

        if proc_val and proc_val not in ["NINGUNO", "NAN", ""]:
            safe_name = proc_val.lower().replace(" ", "_").replace("-", "_")
            for ext in [".png", ".PNG", ".jpg", ".JPG", ".jpeg"]:
                temp_path = resource_path(os.path.join("assets", "images", "processors", f"{safe_name}{ext}"))
                if os.path.exists(temp_path):
                    c.drawImage(temp_path, mid_x + 2*mm, y_barcode + 2*mm, width=(width - (mid_x - x)) - 4*mm, height=proc_box_height - 4*mm, preserveAspectRatio=True, mask='auto')
                    proc_img_drawn = True
                    break

        if not proc_img_drawn and proc_val:
            c.setFillColorRGB(*self.ribbon_color)
            c.rect(mid_x + 4*mm, y_barcode + 4*mm, (width - (mid_x - x)) - 8*mm, proc_box_height - 8*mm, fill=True, stroke=False)
            c.setFillColorRGB(1, 1, 1)
            self._draw_adaptive_text(c, mid_x + (width - (mid_x - x))/2, y_barcode + (proc_box_height)/2 - 1.5*mm, proc_val, "Helvetica-Bold", 9.5, (width - (mid_x - x)) - 10*mm, "center")
            c.setFillColorRGB(0, 0, 0)

        id_str = str(item.get('item_id', ''))
        if id_str:
            try:
                available_w = (mid_x - x) - 6*mm
                bar_w = 0.35 * mm
                bar_h = 8 * mm
                barcode = code128.Code128(id_str, barWidth=bar_w, barHeight=bar_h)

                while barcode.width > available_w and bar_w > 0.15 * mm:
                    bar_w -= 0.02 * mm
                    barcode = code128.Code128(id_str, barWidth=bar_w, barHeight=bar_h)

                bc_x = x + ((mid_x - x) - barcode.width)/2
                c.setFillColorRGB(1, 1, 1)
                c.rect(bc_x - 1.5*mm, y_barcode + 5*mm, barcode.width + 3*mm, bar_h + 1.5*mm, fill=True, stroke=False)
                c.setFillColorRGB(0, 0, 0)
                barcode.drawOn(c, bc_x, y_barcode + 6*mm)
                self._draw_adaptive_text(c, x + (mid_x - x)/2, y_barcode + 2*mm, f"ID: {id_str}", "Helvetica-Bold", 8.5, available_w, "center")
            except Exception:
                self.warnings.append(f'ID {id_str}: no se pudo generar el código de barras.')

        c.setFont("Helvetica-Bold", 5)
        c.drawCentredString(x + width/2, y + 1.5*mm, "Este artículo es USADO y procede de un empeño. No cuenta con garantía.")