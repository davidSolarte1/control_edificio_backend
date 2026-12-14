"""Ayudas para las pruebas: crear edificios, usuarios y clientes autenticados."""

from datetime import date
from decimal import Decimal

from rest_framework.test import APIClient

from apps.cobros.models import Cargo, TipoCargo
from apps.core.models import Edificio, Rol, Usuario
from apps.pagos.models import MedioPago, Pago, PagoAplicacion
from apps.unidades.models import Unidad

CLAVE = "Clave-de-prueba-2026"


def crear_edificio(nombre: str = "Edificio de prueba") -> Edificio:
    return Edificio.objects.create(nombre=nombre)


def crear_usuario(edificio: Edificio | None, rol: str = Rol.TESORERO, username: str | None = None) -> Usuario:
    username = username or f"{rol}-{edificio.pk if edificio else 'global'}"
    usuario = Usuario(username=username, rol=rol, edificio=edificio)
    usuario.set_password(CLAVE)
    usuario.save()
    return usuario


def cliente(usuario: Usuario) -> APIClient:
    api = APIClient()
    api.force_authenticate(usuario)
    return api


def crear_cargo(unidad: Unidad, periodo: date, valor: str = "100000") -> Cargo:
    return Cargo.objects.create(
        edificio=unidad.edificio, unidad=unidad, periodo=periodo,
        tipo=TipoCargo.ADMIN, concepto=f"Administración {periodo:%Y-%m}", valor=Decimal(valor),
    )


def crear_pago(cargo: Cargo, valor: str, anulado: bool = False) -> Pago:
    pago = Pago.objects.create(
        edificio=cargo.edificio, unidad=cargo.unidad, fecha=date(2026, 1, 15),
        valor=Decimal(valor), medio=MedioPago.EFECTIVO,
        anulado=anulado, anulado_motivo="prueba" if anulado else "",
    )
    PagoAplicacion.objects.create(pago=pago, cargo=cargo, valor=Decimal(valor))
    return pago
