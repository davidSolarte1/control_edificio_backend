"""
Pagos: registro con aplicación a cargos (R7), firma (R9), recibo (R5) y anulación.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.cobros.models import Cargo
from apps.core.errores import ReglaDeNegocio
from apps.core.models import Edificio, Rol, Usuario
from apps.unidades.models import Unidad

from .firmas import limpiar_firma
from .models import FirmaRecibo, MedioPago, Pago, PagoAplicacion, PoliticaDatos
from .recibos import adjuntar_recibo


@dataclass
class DatosFirma:
    nombre: str
    cedula: str
    imagen: object  # Archivo subido (PNG).
    acepta_politica: bool
    ip: str
    user_agent: str


@dataclass
class Aplicacion:
    cargo_id: int
    valor: Decimal


def politica_vigente(edificio: Edificio) -> PoliticaDatos | None:
    return (
        PoliticaDatos.objects.filter(edificio=edificio, vigente_desde__lte=timezone.localdate())
        .order_by("-vigente_desde", "-id")
        .first()
    )


def _repartir_fifo(cargos: list[Cargo], valor: Decimal) -> list[tuple[Cargo, Decimal]]:
    """R7: cubre primero el cargo más antiguo; el último puede quedar abonado."""
    restante, reparto = valor, []
    for cargo in cargos:
        if restante <= 0:
            break
        parte = min(cargo.saldo, restante)
        reparto.append((cargo, parte))
        restante -= parte
    return reparto


def _repartir_manual(
    cargos: list[Cargo], aplicaciones: list[Aplicacion], valor: Decimal
) -> list[tuple[Cargo, Decimal]]:
    por_id = {cargo.pk: cargo for cargo in cargos}
    reparto, vistos = [], set()
    for aplicacion in aplicaciones:
        cargo = por_id.get(aplicacion.cargo_id)
        if cargo is None:
            raise ReglaDeNegocio(f"El cargo {aplicacion.cargo_id} no es un pendiente de esta unidad.", "aplicaciones")
        if aplicacion.cargo_id in vistos:
            raise ReglaDeNegocio("Un cargo aparece dos veces.", "aplicaciones")
        if aplicacion.valor <= 0:
            raise ReglaDeNegocio("Cada valor aplicado debe ser mayor que cero.", "aplicaciones")
        if aplicacion.valor > cargo.saldo:
            raise ReglaDeNegocio(f"A «{cargo.concepto}» le faltan {cargo.saldo:,.0f}; no se puede aplicar más.", "aplicaciones")
        vistos.add(aplicacion.cargo_id)
        reparto.append((cargo, aplicacion.valor))
    if sum((parte for _, parte in reparto), Decimal(0)) != valor:
        raise ReglaDeNegocio("La suma de lo aplicado debe ser igual al valor del pago.", "aplicaciones")
    return reparto


def _validar_firma(
    edificio: Edificio, medio: str, firma: DatosFirma | None, historico: bool
) -> PoliticaDatos | None:
    """R9: obligatoria en efectivo (salvo histórico); exige aceptar la política vigente."""
    if firma is None:
        if medio == MedioPago.EFECTIVO and not historico:
            raise ReglaDeNegocio("En pagos en efectivo la firma es obligatoria.", "firma_imagen")
        return None
    if not firma.nombre.strip() or not firma.cedula.strip():
        raise ReglaDeNegocio("La firma requiere nombre y cédula.", "firma_nombre")
    if not firma.cedula.strip().isdigit():
        raise ReglaDeNegocio("La cédula solo debe tener números.", "firma_cedula")
    if not firma.acepta_politica:
        raise ReglaDeNegocio("Debe aceptar la política de tratamiento de datos.", "acepta_politica")
    politica = politica_vigente(edificio)
    if politica is None:
        raise ReglaDeNegocio("El edificio no tiene una política de datos vigente.", "acepta_politica")
    return politica


def registrar_pago(
    edificio: Edificio,
    *,
    unidad: Unidad,
    valor: Decimal,
    fecha: date,
    medio: str,
    usuario: Usuario,
    referencia: str = "",
    observaciones: str = "",
    comprobante=None,
    aplicaciones: list[Aplicacion] | None = None,
    firma: DatosFirma | None = None,
    historico: bool = False,
) -> Pago:
    """
    Registra un pago, lo aplica a los cargos pendientes, guarda la firma y
    emite el recibo con el siguiente consecutivo del edificio. Todo o nada.
    """
    if unidad.edificio_id != edificio.pk:
        raise ReglaDeNegocio("La unidad no pertenece al edificio.", "unidad")
    if valor <= 0:
        raise ReglaDeNegocio("El valor debe ser mayor que cero.", "valor")
    if fecha > timezone.localdate():
        raise ReglaDeNegocio("La fecha del pago no puede ser futura.", "fecha")
    if historico:
        # R8: solo el admin carga pagos pasados sin firma.
        if not usuario.tiene_rol(Rol.ADMIN):
            raise ReglaDeNegocio("Solo un administrador registra pagos históricos.", "historico")
        if fecha >= timezone.localdate():
            raise ReglaDeNegocio("Un pago histórico debe tener fecha anterior a hoy.", "fecha")
    politica = _validar_firma(edificio, medio, firma, historico)
    imagen_firma = limpiar_firma(firma.imagen) if firma else None

    with transaction.atomic():
        # Bloquea el edificio: serializa el consecutivo y evita que dos pagos
        # simultáneos cubran el mismo saldo.
        edificio = Edificio.objects.select_for_update().get(pk=edificio.pk)
        pendientes = list(Cargo.objects.filter(unidad=unidad).pendientes())
        deuda = sum((cargo.saldo for cargo in pendientes), Decimal(0))
        if valor > deuda:
            raise ReglaDeNegocio(f"El valor supera la deuda pendiente de la unidad ({deuda:,.0f}).", "valor")
        reparto = (
            _repartir_manual(pendientes, aplicaciones, valor)
            if aplicaciones
            else _repartir_fifo(pendientes, valor)
        )

        edificio.consecutivo_recibo += 1
        edificio.save(update_fields=["consecutivo_recibo"])
        pago = Pago(
            edificio=edificio,
            unidad=unidad,
            fecha=fecha,
            valor=valor,
            medio=medio,
            referencia=referencia,
            observaciones=observaciones,
            recibo_numero=edificio.consecutivo_recibo,
            historico=historico,
            registrado_por=usuario,
        )
        if comprobante:
            pago.comprobante = comprobante
        pago.full_clean(exclude=["recibo_pdf"])
        pago.save()
        PagoAplicacion.objects.bulk_create(
            PagoAplicacion(pago=pago, cargo=cargo, valor=parte) for cargo, parte in reparto
        )
        if firma:
            FirmaRecibo.objects.create(
                pago=pago,
                nombre=firma.nombre.strip(),
                cedula=firma.cedula.strip(),
                imagen=imagen_firma,
                politica=politica,
                ip=firma.ip,
                user_agent=firma.user_agent[:400],
            )
        adjuntar_recibo(pago)
    return pago


def anular_pago(pago: Pago, *, motivo: str, usuario: Usuario) -> Pago:
    """
    R5: el pago no se borra. Queda anulado con su motivo y conserva su número
    de recibo; sus aplicaciones dejan de contar, así que los cargos vuelven a
    quedar pendientes.
    """
    if not motivo.strip():
        raise ReglaDeNegocio("Indique el motivo de la anulación.", "motivo")
    with transaction.atomic():
        pago = Pago.objects.select_for_update().get(pk=pago.pk)
        if pago.anulado:
            raise ReglaDeNegocio("El pago ya estaba anulado.")
        pago.anulado = True
        pago.anulado_motivo = motivo.strip()[:300]
        pago.anulado_en = timezone.now()
        pago.anulado_por = usuario
        pago.save(update_fields=["anulado", "anulado_motivo", "anulado_en", "anulado_por"])
    return pago
