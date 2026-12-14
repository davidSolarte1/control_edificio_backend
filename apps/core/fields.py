"""Campos y validadores compartidos por todas las apps."""

from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MinValueValidator
from django.db import models
from django.utils.deconstruct import deconstructible

# R13: dinero siempre en Decimal. COP se muestra sin decimales, pero se guardan
# dos por si un soporte (p. ej. una factura) los trae.
MONTO_MAX_DIGITOS = 14
MONTO_DECIMALES = 2


def MontoField(**kwargs) -> models.DecimalField:
    """Monto en pesos colombianos, estrictamente positivo."""
    kwargs.setdefault("validators", [MinValueValidator(Decimal("0.01"))])
    return models.DecimalField(
        max_digits=MONTO_MAX_DIGITOS, decimal_places=MONTO_DECIMALES, **kwargs
    )


@deconstructible
class RutaPorEdificio:
    """
    Guarda cada archivo en `edificios/<id>/<carpeta>/<uuid>.<ext>`.

    El nombre original del archivo nunca se usa: evita rutas manipuladas y no
    filtra datos personales (p. ej. "cedula-juan-perez.jpg").
    """

    def __init__(self, carpeta: str) -> None:
        self.carpeta = carpeta

    def __call__(self, instance: models.Model, filename: str) -> str:
        extension = Path(filename).suffix.lower()
        return f"edificios/{instance.edificio_id}/{self.carpeta}/{uuid4().hex}{extension}"

    def __eq__(self, other: object) -> bool:
        return isinstance(other, RutaPorEdificio) and other.carpeta == self.carpeta


@deconstructible
class TamanoMaximo:
    """Rechaza archivos más grandes que `megas` MB."""

    def __init__(self, megas: int) -> None:
        self.megas = megas

    def __call__(self, archivo) -> None:
        if archivo.size > self.megas * 1024 * 1024:
            raise ValidationError(f"El archivo supera el máximo de {self.megas} MB.")

    def __eq__(self, other: object) -> bool:
        return isinstance(other, TamanoMaximo) and other.megas == self.megas


EXTENSIONES_IMAGEN = ["jpg", "jpeg", "png", "webp", "heic"]
EXTENSIONES_SOPORTE = [*EXTENSIONES_IMAGEN, "pdf"]

VALIDADORES_IMAGEN = [FileExtensionValidator(EXTENSIONES_IMAGEN), TamanoMaximo(10)]
VALIDADORES_SOPORTE = [FileExtensionValidator(EXTENSIONES_SOPORTE), TamanoMaximo(10)]
