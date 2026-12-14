from django.conf import settings
from django.db import models

from apps.core.fields import VALIDADORES_SOPORTE, MontoField, RutaPorEdificio
from apps.core.models import ModeloDeEdificio
from apps.pagos.models import MedioPago


class FacturaServicio(ModeloDeEdificio):
    """
    R11: factura de servicios (agua, luz, gas, internet...).
    La IA propone los datos (`datos_ia`), pero solo cuentan cuando una persona
    los confirma. Se considera pagada cuando tiene un gasto asociado.
    """

    proveedor = models.CharField(max_length=120)
    numero = models.CharField("número de factura", max_length=60, blank=True)
    periodo = models.DateField("período", null=True, blank=True)
    valor = MontoField()
    vence = models.DateField(null=True, blank=True)
    imagen = models.FileField(
        upload_to=RutaPorEdificio("facturas"), validators=VALIDADORES_SOPORTE, blank=True
    )
    datos_ia = models.JSONField("datos extraídos por IA", default=dict, blank=True, editable=False)
    confirmada = models.BooleanField(default=False)
    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+", null=True, editable=False
    )

    class Meta:
        verbose_name = "factura de servicio"
        verbose_name_plural = "facturas de servicio"
        ordering = ["-periodo", "-id"]

    def __str__(self) -> str:
        return f"{self.proveedor} {self.periodo:%Y-%m}" if self.periodo else self.proveedor


class CategoriaGasto(models.TextChoices):
    SERVICIOS = "servicios", "Servicios públicos"
    MANTENIMIENTO = "mantenimiento", "Mantenimiento y arreglos"
    ASEO = "aseo", "Aseo"
    SEGURIDAD = "seguridad", "Seguridad"
    ADMINISTRATIVO = "administrativo", "Administrativo"
    OTRO = "otro", "Otro"


class Gasto(ModeloDeEdificio):
    """Dinero que sale de la caja. Saldo de caja = pagos − gastos."""

    categoria = models.CharField("categoría", max_length=20, choices=CategoriaGasto.choices)
    descripcion = models.CharField("descripción", max_length=200)
    proveedor = models.CharField(max_length=120, blank=True)
    fecha = models.DateField()
    valor = MontoField()
    medio = models.CharField(max_length=20, choices=MedioPago.choices, default=MedioPago.EFECTIVO)
    soporte = models.FileField(
        upload_to=RutaPorEdificio("soportes"), validators=VALIDADORES_SOPORTE, blank=True
    )
    factura_servicio = models.OneToOneField(
        FacturaServicio, on_delete=models.PROTECT, related_name="gasto", null=True, blank=True
    )
    # Para reportar recaudado vs. gastado por cuota extra (fase 2).
    cuota_extra = models.ForeignKey(
        "cobros.CuotaExtraordinaria", on_delete=models.PROTECT, related_name="gastos",
        null=True, blank=True,
    )
    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+", null=True, editable=False
    )

    class Meta:
        ordering = ["-fecha", "-id"]
        indexes = [models.Index(fields=["edificio", "fecha"])]

    def __str__(self) -> str:
        return f"{self.fecha} · {self.descripcion}"
