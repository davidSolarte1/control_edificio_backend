from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.core.fields import VALIDADORES_IMAGEN, VALIDADORES_SOPORTE, MontoField, RutaPorEdificio
from apps.core.models import ModeloDeEdificio


class PoliticaDatos(ModeloDeEdificio):
    """
    R9: política de tratamiento de datos (Ley 1581 de 2012).
    Inmutable: cada cambio es una versión nueva, y cada firma apunta a la
    versión que la persona aceptó.
    """

    version = models.CharField("versión", max_length=20)
    texto = models.TextField()
    vigente_desde = models.DateField()

    class Meta:
        verbose_name = "política de datos"
        verbose_name_plural = "políticas de datos"
        ordering = ["-vigente_desde", "-id"]
        get_latest_by = "vigente_desde"
        constraints = [
            models.UniqueConstraint(fields=["edificio", "version"], name="politica_version_unica"),
        ]

    def __str__(self) -> str:
        return f"Política v{self.version}"


class MedioPago(models.TextChoices):
    EFECTIVO = "efectivo", "Efectivo"
    TRANSFERENCIA = "transferencia", "Transferencia"


class Pago(ModeloDeEdificio):
    """
    Dinero recibido de una unidad (R4). Se reparte entre cargos mediante
    `PagoAplicacion` (R7) y genera un Recibo de Caja Menor (R5).
    Un pago nunca se borra: se anula, y conserva su número de recibo.
    """

    unidad = models.ForeignKey("unidades.Unidad", on_delete=models.PROTECT, related_name="pagos")
    fecha = models.DateField()
    valor = MontoField()
    medio = models.CharField(max_length=20, choices=MedioPago.choices)
    referencia = models.CharField(max_length=100, blank=True)
    comprobante = models.FileField(
        upload_to=RutaPorEdificio("comprobantes"), validators=VALIDADORES_SOPORTE, blank=True
    )
    observaciones = models.TextField(blank=True)
    # R8: pago pasado cargado por el admin; puede no tener firma.
    historico = models.BooleanField("histórico", default=False, editable=False)

    # Recibo de Caja Menor (lo llena el servicio del paso 3).
    recibo_numero = models.PositiveIntegerField("número de recibo", null=True, blank=True, editable=False)
    recibo_pdf = models.FileField(upload_to=RutaPorEdificio("recibos"), blank=True, editable=False)
    recibo_hash = models.CharField("hash SHA-256 del PDF", max_length=64, blank=True, editable=False)

    anulado = models.BooleanField(default=False, editable=False)
    anulado_motivo = models.CharField(max_length=300, blank=True, editable=False)
    anulado_en = models.DateTimeField(null=True, blank=True, editable=False)
    anulado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+",
        null=True, blank=True, editable=False,
    )
    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+", null=True, editable=False
    )

    class Meta:
        ordering = ["-fecha", "-id"]
        indexes = [models.Index(fields=["edificio", "fecha"])]
        constraints = [
            models.UniqueConstraint(
                fields=["edificio", "recibo_numero"],
                condition=Q(recibo_numero__isnull=False),
                name="recibo_numero_unico_por_edificio",
            ),
            models.CheckConstraint(
                condition=Q(anulado=False) | ~Q(anulado_motivo=""),
                name="pago_anulado_con_motivo",
            ),
        ]

    def __str__(self) -> str:
        numero = f"RC-{self.recibo_numero:05d}" if self.recibo_numero else f"pago {self.pk}"
        return f"{numero} · {self.unidad}"


class PagoAplicacion(models.Model):
    """Parte de un pago que cubre un cargo. Permite abonos parciales (R7)."""

    pago = models.ForeignKey(Pago, on_delete=models.PROTECT, related_name="aplicaciones")
    cargo = models.ForeignKey("cobros.Cargo", on_delete=models.PROTECT, related_name="aplicaciones")
    valor = MontoField()

    class Meta:
        verbose_name = "aplicación de pago"
        verbose_name_plural = "aplicaciones de pago"
        constraints = [
            models.UniqueConstraint(fields=["pago", "cargo"], name="aplicacion_una_por_cargo"),
        ]

    def __str__(self) -> str:
        return f"{self.valor} → {self.cargo}"


class FirmaRecibo(models.Model):
    """
    R9: firma dibujada y evidencia de quien entrega el dinero.
    Fecha y hora salen del servidor, nunca del cliente.
    """

    pago = models.OneToOneField(Pago, on_delete=models.PROTECT, related_name="firma")
    nombre = models.CharField(max_length=150)
    cedula = models.CharField("cédula", max_length=20)
    imagen = models.FileField(upload_to=RutaPorEdificio("firmas"), validators=VALIDADORES_IMAGEN)
    politica = models.ForeignKey(PoliticaDatos, on_delete=models.PROTECT, related_name="firmas")
    ip = models.GenericIPAddressField("IP")
    user_agent = models.CharField(max_length=400)
    firmado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "firma de recibo"
        verbose_name_plural = "firmas de recibo"

    def __str__(self) -> str:
        return f"Firma de {self.nombre} ({self.pago})"

    @property
    def edificio_id(self) -> int:
        return self.pago.edificio_id
