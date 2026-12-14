"""
Lectura de filtros de la URL (?unidad=3&desde=2026-01-01...).

Se usa en lugar de django-filter para no sumar una dependencia más. Un valor
mal formado responde 400 con un mensaje claro, nunca un 500.
"""

from datetime import date

from rest_framework.exceptions import ValidationError
from rest_framework.request import Request


def _error(nombre: str, mensaje: str) -> ValidationError:
    return ValidationError({nombre: mensaje})


def entero(request: Request, nombre: str) -> int | None:
    valor = request.query_params.get(nombre)
    if valor in (None, ""):
        return None
    if not valor.isdigit():
        raise _error(nombre, "Debe ser un número entero.")
    return int(valor)


def fecha(request: Request, nombre: str) -> date | None:
    valor = request.query_params.get(nombre)
    if valor in (None, ""):
        return None
    try:
        return date.fromisoformat(valor)
    except ValueError:
        raise _error(nombre, "Use el formato AAAA-MM-DD.") from None


def mes(request: Request, nombre: str) -> date | None:
    """'2026-03' → date(2026, 3, 1)."""
    valor = request.query_params.get(nombre)
    if valor in (None, ""):
        return None
    try:
        anio, numero = valor.split("-")
        return date(int(anio), int(numero), 1)
    except ValueError:
        raise _error(nombre, "Use el formato AAAA-MM.") from None


def booleano(request: Request, nombre: str) -> bool | None:
    valor = request.query_params.get(nombre)
    if valor in (None, ""):
        return None
    if valor.lower() in ("1", "true", "si", "sí"):
        return True
    if valor.lower() in ("0", "false", "no"):
        return False
    raise _error(nombre, "Use true o false.")


def opcion(request: Request, nombre: str, opciones) -> str | None:
    valor = request.query_params.get(nombre)
    if valor in (None, ""):
        return None
    if valor not in opciones.values:
        raise _error(nombre, f"Opciones válidas: {', '.join(opciones.values)}.")
    return valor


def validar_primer_dia(valor: date, campo: str) -> date:
    """Los períodos y tarifas se manejan por mes: siempre el día 1."""
    if valor.day != 1:
        raise ValidationError({campo: "Debe ser el primer día del mes."})
    return valor
