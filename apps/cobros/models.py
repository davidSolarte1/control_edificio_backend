from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q, Sum
from django.db.models.functions import Coalesce

from apps.core.fields import MontoField
from apps.core.models import ModeloDeEdificio
from apps.unidades.models import CERO


class TarifaAdministracion(ModeloDeEdificio):
    """
    R1: cuota de administración, igual para todos los aptos.
    Nunca se edita: un cambio de tarifa es un registro nuevo con su fecha.
    """

    valor = MontoField()
    vigente_desde = models.DateField()
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+", null=True
    )

    class Meta:
        verbose_name = "tarifa de administración"
        verbose_name_plural = "tarifas de administración"
        ordering = ["-vigente_desde"]
        get_latest_by = "vigente_desde"
        constraints = [
            models.UniqueConstraint(fields=["edificio", "vigente_desde"], name="tarifa_una_por_fecha"),
            models.CheckConstraint(condition=Q(vigente_desde__day=1), name="tarifa_desde_primer_dia_del_mes"),
        ]

    def __str__(self) -> str:
        return f"{self.valor} desde {self.vigente_desde:%Y-%m}"


class CuotaExtraordinaria(ModeloDeEdificio):
    """
    R6: arreglo o gasto especial. El total se divide por igual entre los aptos
    activos y se cobra en `num_cuotas` meses desde `fecha_inicio`.
    Los cargos se generan en el paso 3 (services).
    """

    descripcion = models.CharField("descripción", max_length=200)
    valor_total = MontoField()
    num_cuotas = models.PositiveSmallIntegerField("número de cuotas", validators=[MinValueValidator(1)])
    fecha_inicio = models.DateField("primer mes")
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+", null=True
    )

    class Meta:
        verbose_name = "cuota extraordinaria"
        verbose_name_plural = "cuotas extraordinarias"
        ordering = ["-fecha_inicio", "-id"]
        constraints = [
            models.CheckConstraint(condition=Q(num_cuotas__gte=1), name="cuota_extra_al_menos_una_cuota"),
            models.CheckConstraint(condition=Q(fecha_inicio__day=1), name="cuota_extra_inicia_primer_dia"),
        ]

    def __str__(self) -> str:
        return self.descripcion


class TipoCargo(models.TextChoices):
    ADMIN = "ADMIN", "Administración"
    EXTRA = "EXTRA", "Cuota extraordinaria"


class EstadoCargo(models.TextChoices):
    PENDIENTE = "pendiente", "Pendiente"
    PARCIAL = "parcial", "Abonado"
    PAGADO = "pagado", "Pagado"


class CargoQuerySet(models.QuerySet):
    def con_saldo(self) -> "CargoQuerySet":
        """
        Agrega `pagado` y `saldo`. Los pagos anulados no cuentan.

        El orden se repite explícito porque Django ignora `Meta.ordering` en
        consultas con GROUP BY (R7: el más antiguo primero).
        """
        return self.order_by(*Cargo._meta.ordering).annotate(
            pagado=Coalesce(
                Sum("aplicaciones__valor", filter=Q(aplicaciones__pago__anulado=False)), CERO
            )
        ).annotate(saldo=F("valor") - F("pagado"))

    def pendientes(self) -> "CargoQuerySet":
        return self.con_saldo().filter(saldo__gt=0)


class Cargo(ModeloDeEdificio):
    """
    Lo que una unidad debe por un período. El estado (pendiente, abonado,
    pagado) no se guarda: se deriva de las aplicaciones de pagos vigentes.
    """

    unidad = models.ForeignKey("unidades.Unidad", on_delete=models.PROTECT, related_name="cargos")
    periodo = models.DateField("período")  # Siempre el día 1 del mes.
    tipo = models.CharField(max_length=10, choices=TipoCargo.choices)
    concepto = models.CharField(max_length=200)
    # R1: el valor se congela al generarse; un cambio de tarifa no lo altera.
    valor = MontoField()
    vence = models.DateField(null=True, blank=True)  # R3: opcional.
    cuota_extra = models.ForeignKey(
        CuotaExtraordinaria, on_delete=models.PROTECT, related_name="cargos", null=True, blank=True
    )
    numero_cuota = models.PositiveSmallIntegerField("número de cuota", null=True, blank=True)

    objects = CargoQuerySet.as_manager()

    class Meta:
        ordering = ["periodo", "tipo", "id"]  # R7: el más antiguo primero.
        indexes = [models.Index(fields=["edificio", "periodo"])]
        constraints = [
            models.CheckConstraint(condition=Q(periodo__day=1), name="cargo_periodo_primer_dia"),
            # Generar la administración es idempotente: una por unidad y mes.
            models.UniqueConstraint(
                fields=["unidad", "periodo"],
                condition=Q(tipo="ADMIN"),
                name="cargo_admin_uno_por_mes",
            ),
            models.UniqueConstraint(
                fields=["unidad", "cuota_extra", "numero_cuota"],
                condition=Q(tipo="EXTRA"),
                name="cargo_extra_una_cuota_por_unidad",
            ),
            models.CheckConstraint(
                condition=(
                    Q(tipo="ADMIN", cuota_extra__isnull=True, numero_cuota__isnull=True)
                    | Q(tipo="EXTRA", cuota_extra__isnull=False, numero_cuota__isnull=False)
                ),
                name="cargo_extra_con_cuota",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.unidad} · {self.concepto}"
