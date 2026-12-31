from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re
import unicodedata

CENT = Decimal("0.01")

CERT_SIN = "SIN CERTIFICADO"
CERT_BASICO = "BASICO"
CERT_PREMIUM = "PREMIUM"
CERTIFICATES = (CERT_SIN, CERT_BASICO, CERT_PREMIUM)

_SIN = {"", "NONE", "NULL", "NAN", "NORMAL", "SIN", "NO", "NO TRAE",
        "NO LLEVA", "NO TIENE", "SIN CERTIFICADO", "SIN CERT",
        "NO CERTIFICADO", "NORMAL SIN CERTIFICADO", "0", "FALSE", "FALSO"}
_BASICO = {"BASICO", "CERTIFICADO BASICO", "CON CERTIFICADO BASICO",
           "CON BASICO", "CERT BASICO"}
_PREMIUM = {"PREMIUM", "CERTIFICADO PREMIUM", "CON CERTIFICADO PREMIUM",
            "CON PREMIUM", "CERT PREMIUM"}


def normalize_certificate(value):
    """Devuelve SIN CERTIFICADO/BASICO/PREMIUM; nunca adivina un 'sí'.

    Acepta las formas que ya circulaban en la tabla/panel/importaciones
    (NORMAL, NO, NO TRAE, BÁSICO, 'Normal (SIN Certificado)', etc.).
    Un valor desconocido o ambiguo ('CON CERTIFICADO' sin tipo) se rechaza
    para que no se imprima como si llevara certificado.
    """
    if value is None or value is False:
        return CERT_SIN
    text = unicodedata.normalize("NFKD", str(value))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"[^A-Z0-9]+", " ", text.upper()).strip()
    text = re.sub(r"\s+", " ", text)
    if text in _SIN:
        return CERT_SIN
    if text in _BASICO:
        return CERT_BASICO
    if text in _PREMIUM:
        return CERT_PREMIUM
    raise ValueError(
        f"Tipo de certificado no válido: {value!r}. "
        "Usa SIN CERTIFICADO, BASICO o PREMIUM.")


def has_certificate(value):
    return normalize_certificate(value) != CERT_SIN


def parse_price(value):
    """Convierte '$1,234.50' a Decimal; rechaza texto, cero y negativos."""
    if isinstance(value, Decimal):
        amount = value
    elif isinstance(value, (int, float)):
        amount = Decimal(str(value))
    else:
        text = str(value or "").strip().replace("$", "").replace(",", "").replace(" ", "")
        if not text:
            raise ValueError("El precio está vacío.")
        try:
            amount = Decimal(text)
        except InvalidOperation as exc:
            raise ValueError(f"Precio inválido: {value!r}") from exc
    if not amount.is_finite() or amount <= 0:
        raise ValueError("El precio debe ser mayor a cero.")
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def _money(value):
    return float(Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP))


class FinancialCalculator:
    """Reglas financieras de Valora Más, con Decimal para no perder centavos."""

    @staticmethod
    def calculate_tag_data(base_price, cert_type=CERT_SIN):
        base = parse_price(base_price)
        cert = normalize_certificate(cert_type)

        basic_cost = (base * Decimal("0.05")).quantize(CENT, rounding=ROUND_HALF_UP)
        premium_cost = (base * Decimal("0.10")).quantize(CENT, rounding=ROUND_HALF_UP)
        total_basic = base + basic_cost
        total_premium = base + premium_cost
        final = {CERT_SIN: base, CERT_BASICO: total_basic, CERT_PREMIUM: total_premium}[cert]

        if final <= Decimal("3000.00"):
            pct, weeks = Decimal("0.10"), 4
        elif final <= Decimal("6000.00"):
            pct, weeks = Decimal("0.20"), 8
        else:
            pct, weeks = Decimal("0.30"), 12

        downpayment = (final * pct).quantize(CENT, rounding=ROUND_HALF_UP)
        debt = final - downpayment
        weekly = (debt / weeks).quantize(CENT, rounding=ROUND_HALF_UP)
        last_payment = debt - weekly * (weeks - 1)

        return {
            "certificate": cert,
            "has_certificate": cert != CERT_SIN,
            "base_price": _money(base),
            "final_price": _money(final),
            "downpayment": _money(downpayment),
            "weekly_payment": _money(weekly),
            "last_payment": _money(last_payment),
            "weeks": weeks,
            "downpayment_pct_text": f"{int(pct * 100)}%",
            "basic_cert_cost": _money(basic_cost),
            "total_basic": _money(total_basic),
            "premium_cert_cost": _money(premium_cost),
            "total_premium": _money(total_premium),
        }
