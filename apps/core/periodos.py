"""Períodos mensuales: siempre se representan con el día 1 del mes."""

from datetime import date

MESES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]


def primer_dia(fecha: date) -> date:
    return fecha.replace(day=1)


def sumar_meses(periodo: date, meses: int) -> date:
    indice = periodo.year * 12 + (periodo.month - 1) + meses
    return date(indice // 12, indice % 12 + 1, 1)


def rango_de_meses(desde: date, hasta: date) -> list[date]:
    """Todos los períodos entre `desde` y `hasta`, ambos incluidos."""
    periodos, actual = [], primer_dia(desde)
    while actual <= hasta:
        periodos.append(actual)
        actual = sumar_meses(actual, 1)
    return periodos


def nombre_periodo(periodo: date) -> str:
    """date(2026, 3, 1) → 'marzo 2026'."""
    return f"{MESES[periodo.month - 1]} {periodo.year}"
