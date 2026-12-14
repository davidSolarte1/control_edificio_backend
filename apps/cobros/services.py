"""
Reglas de cobro: administración mensual (R1, R3) y cuotas extraordinarias (R6).
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from django.db import transaction

from apps.core.errores import ReglaDeNegocio
from apps.core.models import Edificio, Usuario
from apps.core.periodos import nombre_periodo, primer_dia, rango_de_meses, sumar_meses
from apps.unidades.models import Unidad

from .models import Cargo, CuotaExtraordinaria, TarifaAdministracion, TipoCargo

# --- Administración mensual ---


def tarifa_vigente(edificio: Edificio, periodo: date) -> TarifaAdministracion | None:
    """R1: la tarifa más reciente que ya estaba vigente en ese período."""
    return (
        TarifaAdministracion.objects.filter(edificio=edificio, vigente_desde__lte=primer_dia(periodo))
        .order_by("-vigente_desde")
        .first()
    )


def _vencimiento(edificio: Edificio, periodo: date) -> date | None:
    # R3: hoy no hay vencimiento; si el edificio lo configura, se aplica.
    return periodo.replace(day=edificio.dia_vencimiento) if edificio.dia_vencimiento else None


@dataclass
class ResultadoGeneracion:
    periodo: date
    creados: int = 0
    ya_existian: int = 0


def generar_administracion(edificio: Edificio, periodo: date) -> ResultadoGeneracion:
    """
    Crea el cargo de administración del período para cada unidad activa.

    Idempotente: si una unidad ya tiene su cargo de ese mes no se toca (la BD
    además lo garantiza con `cargo_admin_uno_por_mes`). El valor queda
    congelado con la tarifa vigente en ese mes.
    """
    periodo = primer_dia(periodo)
    tarifa = tarifa_vigente(edificio, periodo)
    if tarifa is None:
        raise ReglaDeNegocio(f"No hay tarifa de administración vigente para {nombre_periodo(periodo)}.", "periodo")

    with transaction.atomic():
        # Bloquea el edificio: dos generaciones simultáneas no se pisan.
        Edificio.objects.select_for_update().get(pk=edificio.pk)
        unidades = Unidad.objects.filter(edificio=edificio, activa=True)
        con_cargo = set(
            Cargo.objects.filter(edificio=edificio, periodo=periodo, tipo=TipoCargo.ADMIN)
            .values_list("unidad_id", flat=True)
        )
        nuevos = [
            Cargo(
                edificio=edificio,
                unidad=unidad,
                periodo=periodo,
                tipo=TipoCargo.ADMIN,
                concepto=f"Administración {nombre_periodo(periodo)}",
                valor=tarifa.valor,
                vence=_vencimiento(edificio, periodo),
            )
            for unidad in unidades
            if unidad.pk not in con_cargo
        ]
        Cargo.objects.bulk_create(nuevos)
    return ResultadoGeneracion(periodo=periodo, creados=len(nuevos), ya_existian=len(con_cargo))


MAX_MESES_POR_GENERACION = 120


def generar_administracion_rango(edificio: Edificio, desde: date, hasta: date) -> list[ResultadoGeneracion]:
    """R8: carga de histórico, un mes tras otro, todo o nada."""
    periodos = rango_de_meses(desde, hasta)
    if not periodos:
        raise ReglaDeNegocio("El mes inicial debe ser anterior o igual al final.", "desde")
    if len(periodos) > MAX_MESES_POR_GENERACION:
        raise ReglaDeNegocio(f"Máximo {MAX_MESES_POR_GENERACION} meses por generación.", "hasta")
    with transaction.atomic():
        return [generar_administracion(edificio, periodo) for periodo in periodos]


# --- Cuotas extraordinarias ---


def repartir(total: int, partes: int) -> list[int]:
    """
    Divide `total` pesos en `partes` enteras que suman exactamente `total`.
    Los pesos que sobran se reparten de a uno entre las primeras partes (R6).

    repartir(100, 3) → [34, 33, 33]
    """
    base, sobrante = divmod(total, partes)
    return [base + 1 if i < sobrante else base for i in range(partes)]


@dataclass
class CuotaDeUnidad:
    unidad: Unidad
    total: int
    cuotas: list[int] = field(default_factory=list)


def calcular_division(
    edificio: Edificio, valor_total: Decimal, num_cuotas: int
) -> list[CuotaDeUnidad]:
    """
    R6: el total se divide por igual entre las unidades activas y cada parte
    en `num_cuotas` mensuales. Todo en pesos enteros; la suma cuadra exacto.
    """
    if valor_total != valor_total.to_integral_value():
        raise ReglaDeNegocio("El valor total debe ser en pesos, sin centavos.", "valor_total")
    if num_cuotas < 1:
        raise ReglaDeNegocio("Debe haber al menos una cuota.", "num_cuotas")
    unidades = list(Unidad.objects.filter(edificio=edificio, activa=True).order_by("numero"))
    if not unidades:
        raise ReglaDeNegocio("El edificio no tiene unidades activas.")
    total = int(valor_total)
    if total < len(unidades) * num_cuotas:
        raise ReglaDeNegocio("El valor es muy pequeño para dividirlo en esas cuotas.", "valor_total")
    return [
        CuotaDeUnidad(unidad=unidad, total=parte, cuotas=repartir(parte, num_cuotas))
        for unidad, parte in zip(unidades, repartir(total, len(unidades)), strict=True)
    ]


def crear_cuota_extraordinaria(
    edificio: Edificio,
    *,
    descripcion: str,
    valor_total: Decimal,
    num_cuotas: int,
    fecha_inicio: date,
    usuario: Usuario,
) -> CuotaExtraordinaria:
    """Crea la cuota y sus cargos: uno por unidad activa y por mes."""
    fecha_inicio = primer_dia(fecha_inicio)
    division = calcular_division(edificio, valor_total, num_cuotas)
    with transaction.atomic():
        cuota = CuotaExtraordinaria.objects.create(
            edificio=edificio,
            descripcion=descripcion,
            valor_total=valor_total,
            num_cuotas=num_cuotas,
            fecha_inicio=fecha_inicio,
            creado_por=usuario,
        )
        cargos = [
            Cargo(
                edificio=edificio,
                unidad=parte.unidad,
                periodo=(periodo := sumar_meses(fecha_inicio, numero - 1)),
                tipo=TipoCargo.EXTRA,
                concepto=(
                    f"{descripcion} (cuota {numero} de {num_cuotas})" if num_cuotas > 1 else descripcion
                ),
                valor=Decimal(valor),
                vence=_vencimiento(edificio, periodo),
                cuota_extra=cuota,
                numero_cuota=numero,
            )
            for parte in division
            for numero, valor in enumerate(parte.cuotas, start=1)
        ]
        Cargo.objects.bulk_create(cargos)
    return cuota
