from datetime import date

from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.cobros.models import Cargo
from apps.core.models import Rol
from apps.core.tests.utils import cliente, crear_cargo, crear_edificio, crear_pago, crear_usuario
from apps.unidades.models import Unidad


class SaldosTests(TestCase):
    def setUp(self):
        self.edificio = crear_edificio()
        self.unidad = Unidad.objects.create(edificio=self.edificio, numero="101")
        self.enero = crear_cargo(self.unidad, date(2026, 1, 1))
        self.febrero = crear_cargo(self.unidad, date(2026, 2, 1))
        crear_pago(self.enero, "100000")  # enero pagado
        crear_pago(self.febrero, "40000")  # febrero abonado
        crear_pago(self.febrero, "60000", anulado=True)  # no cuenta
        self.api = cliente(crear_usuario(self.edificio, Rol.TESORERO))

    def test_saldo_de_la_unidad_ignora_pagos_anulados_y_no_duplica(self):
        datos = self.api.get(f"/api/unidades/{self.unidad.pk}/").data
        self.assertEqual(datos["total_cargado"], "200000.00")
        self.assertEqual(datos["total_pagado"], "140000.00")
        self.assertEqual(datos["saldo"], "60000.00")

    def test_estado_derivado_de_cada_cargo(self):
        datos = self.api.get("/api/cargos/").data["results"]
        self.assertEqual([(c["periodo"], c["estado"], c["saldo"]) for c in datos], [
            ("2026-01-01", "pagado", "0.00"),
            ("2026-02-01", "parcial", "60000.00"),
        ])

    def test_filtros_de_cargos(self):
        self.assertEqual(len(self.api.get("/api/cargos/?estado=parcial").data["results"]), 1)
        self.assertEqual(len(self.api.get("/api/cargos/?periodo=2026-01").data["results"]), 1)
        self.assertEqual(self.api.get("/api/cargos/?periodo=enero").status_code, 400)
        self.assertEqual(self.api.get("/api/cargos/?estado=raro").status_code, 400)

    def test_estado_de_cuenta(self):
        datos = self.api.get(f"/api/unidades/{self.unidad.pk}/estado-cuenta/").data
        self.assertEqual(len(datos["cargos"]), 2)
        self.assertEqual(len(datos["pagos"]), 3)
        self.assertEqual(datos["unidad"]["saldo"], "60000.00")

    def test_un_solo_cargo_de_administracion_por_mes(self):
        with transaction.atomic(), self.assertRaises(IntegrityError):
            crear_cargo(self.unidad, date(2026, 1, 1))

    def test_periodo_siempre_el_dia_1(self):
        with transaction.atomic(), self.assertRaises(IntegrityError):
            crear_cargo(self.unidad, date(2026, 3, 15))

    def test_cargo_extra_exige_cuota(self):
        with transaction.atomic(), self.assertRaises(IntegrityError):
            Cargo.objects.create(
                edificio=self.edificio, unidad=self.unidad, periodo=date(2026, 3, 1),
                tipo="EXTRA", concepto="Sin cuota", valor=1000,
            )
