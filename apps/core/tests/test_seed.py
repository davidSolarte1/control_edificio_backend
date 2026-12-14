from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from apps.cobros.models import TarifaAdministracion
from apps.core.models import Edificio, Rol, Usuario
from apps.pagos.models import PoliticaDatos
from apps.unidades.models import Unidad


class SeedTests(TestCase):
    def test_crea_datos_y_es_idempotente(self):
        call_command("seed", stdout=StringIO())
        admin = Usuario.objects.get(username="admin")
        clave_original = admin.password
        call_command("seed", stdout=StringIO())

        edificio = Edificio.objects.get(nombre="Portón de Oriente")
        self.assertEqual(Edificio.objects.count(), 1)
        self.assertEqual(Unidad.objects.filter(edificio=edificio).count(), 8)
        self.assertEqual(TarifaAdministracion.objects.filter(edificio=edificio).count(), 1)
        self.assertEqual(PoliticaDatos.objects.filter(edificio=edificio).count(), 1)
        self.assertEqual(admin.rol, Rol.SUPERADMIN)
        self.assertEqual(Usuario.objects.get(username="tesorero").rol, Rol.TESORERO)
        admin.refresh_from_db()
        self.assertEqual(admin.password, clave_original)  # no cambia la clave
