from decimal import ROUND_HALF_UP, Decimal

from django import template

from apps.core.periodos import nombre_periodo

register = template.Library()


@register.filter
def pesos(valor) -> str:
    """Decimal('150000') → '$ 150.000' (COP sin decimales, punto de miles)."""
    if valor in (None, ""):
        return ""
    entero = int(Decimal(valor).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return "$ " + f"{entero:,}".replace(",", ".")


@register.filter
def periodo(fecha) -> str:
    return nombre_periodo(fecha) if fecha else ""
