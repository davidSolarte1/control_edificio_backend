from django.db import models
from django.db.models import DecimalField, F, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce

from apps.core.fields import MONTO_DECIMALES, MONTO_MAX_DIGITOS
from apps.core.models import ModeloDeEdificio

CERO = Value(0, output_field=DecimalField(max_digits=MONTO_MAX_DIGITOS, decimal_places=MONTO_DECIMALES))


class UnidadQuerySet(models.QuerySet):
    def con_saldo(self) -> "UnidadQuerySet":
        """
        Agrega `total_cargado`, `total_pagado` y `saldo` (lo que debe).

        Se calcula con subconsultas separadas para no multiplicar filas al
        cruzar cargos con aplicaciones. Los pagos anulados no cuentan.
        """
        from apps.cobros.models import Cargo
        from apps.pagos.models import PagoAplicacion

        cargado = (
            Cargo.objects.filter(unidad=OuterRef("pk"))
            .values("unidad")
            .annotate(total=Sum("valor"))
            .values("total")
        )
        pagado = (
            PagoAplicacion.objects.filter(cargo__unidad=OuterRef("pk"), pago__anulado=False)
            .values("cargo__unidad")
            .annotate(total=Sum("valor"))
            .values("total")
        )
        return self.annotate(
            total_cargado=Coalesce(Subquery(cargado), CERO),
            total_pagado=Coalesce(Subquery(pagado), CERO),
        ).annotate(saldo=F("total_cargado") - F("total_pagado"))


class Unidad(ModeloDeEdificio):
    """Apartamento o local. Los aptos son datos, no algo fijo en el código (R12)."""

    numero = models.CharField("número", max_length=20)
    propietario = models.CharField(max_length=150, blank=True)
    telefono = models.CharField("teléfono", max_length=30, blank=True)
    email = models.EmailField(blank=True)
    # Una unidad inactiva no recibe cargos nuevos ni entra en la división de cuotas extra.
    activa = models.BooleanField(default=True)
    notas = models.TextField(blank=True)

    objects = UnidadQuerySet.as_manager()

    class Meta:
        verbose_name_plural = "unidades"
        ordering = ["numero"]
        constraints = [
            models.UniqueConstraint(fields=["edificio", "numero"], name="unidad_numero_unico_por_edificio"),
            models.CheckConstraint(condition=~Q(numero=""), name="unidad_numero_no_vacio"),
        ]

    def __str__(self) -> str:
        return f"Apto {self.numero}"
