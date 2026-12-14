"""
Datos iniciales: Edificio Portón de Oriente, 8 aptos, tarifa, política
de datos (borrador) y usuarios de prueba.

Es idempotente: correrlo dos veces no duplica nada ni cambia las claves.
Las claves se generan al azar y se muestran una sola vez (o se toman de
SEED_ADMIN_PASSWORD / SEED_TESORERO_PASSWORD si existen).
"""

import os
import secrets
from datetime import date
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.cobros.models import TarifaAdministracion
from apps.core.models import Edificio, Rol, Usuario
from apps.pagos.models import PoliticaDatos
from apps.unidades.models import Unidad

APTOS = ["101", "102", "201", "202", "301", "302", "401", "402"]

POLITICA_BORRADOR = """\
BORRADOR — pendiente de revisión legal (Ley 1581 de 2012 y Decreto 1377 de 2013).

El Edificio Portón de Oriente, como responsable del tratamiento, recoge el nombre,
la cédula, la firma y los datos de contacto de quien realiza pagos de administración,
con la única finalidad de emitir y soportar los recibos de caja y llevar la
contabilidad de la copropiedad.

El titular puede conocer, actualizar, rectificar y suprimir sus datos, y revocar
esta autorización, escribiendo a la administración del edificio.
"""


class Command(BaseCommand):
    help = "Crea el edificio Portón de Oriente con sus aptos y usuarios de prueba."

    def add_arguments(self, parser):
        parser.add_argument(
            "--tarifa", type=Decimal, default=Decimal("150000"),
            help="Cuota de administración inicial (por defecto 150000, valor de prueba).",
        )

    @transaction.atomic
    def handle(self, *args, tarifa: Decimal, **options):
        edificio, creado = Edificio.objects.get_or_create(
            nombre="Portón de Oriente", defaults={"ciudad": "Bogotá"}
        )
        self._informar("Edificio", edificio.nombre, creado)

        for numero in APTOS:
            _, creada = Unidad.objects.get_or_create(edificio=edificio, numero=numero)
            if creada:
                self._informar("Unidad", f"Apto {numero}", True)

        if not TarifaAdministracion.objects.filter(edificio=edificio).exists():
            inicio = date.today().replace(day=1)
            TarifaAdministracion.objects.create(edificio=edificio, valor=tarifa, vigente_desde=inicio)
            self._informar("Tarifa", f"{tarifa:,.0f} desde {inicio:%Y-%m}", True)

        _, creada = PoliticaDatos.objects.get_or_create(
            edificio=edificio,
            version="0.1-borrador",
            defaults={"texto": POLITICA_BORRADOR, "vigente_desde": date.today()},
        )
        self._informar("Política de datos", "v0.1-borrador", creada)

        claves = {}
        for username, rol, nombre, variable in [
            ("admin", Rol.SUPERADMIN, "Administrador", "SEED_ADMIN_PASSWORD"),
            ("tesorero", Rol.TESORERO, "Tesorero", "SEED_TESORERO_PASSWORD"),
        ]:
            if Usuario.objects.filter(username=username).exists():
                self._informar("Usuario", username, False)
                continue
            clave = os.environ.get(variable) or secrets.token_urlsafe(12)
            usuario = Usuario(
                username=username,
                first_name=nombre,
                rol=rol,
                edificio=edificio,
                is_staff=rol == Rol.SUPERADMIN,
                is_superuser=rol == Rol.SUPERADMIN,
            )
            usuario.set_password(clave)
            usuario.save()
            claves[username] = clave
            self._informar("Usuario", f"{username} ({rol.label})", True)

        if claves:
            self.stdout.write(self.style.WARNING(
                "\nClaves generadas (se muestran solo esta vez; cámbielas al entrar):"
            ))
            for username, clave in claves.items():
                self.stdout.write(f"  {username}: {clave}")

    def _informar(self, tipo: str, nombre: str, creado: bool) -> None:
        estado = self.style.SUCCESS("creado") if creado else "ya existía"
        self.stdout.write(f"{tipo}: {nombre} — {estado}")
