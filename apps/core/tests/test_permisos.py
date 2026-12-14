from django.test import TestCase

from apps.cobros.models import CuotaExtraordinaria
from apps.core.models import Rol, Usuario
from apps.unidades.models import Unidad

from .utils import cliente, crear_edificio, crear_usuario


class AislamientoPorEdificioTests(TestCase):
    """R12: nadie ve ni toca datos de otro edificio."""

    def setUp(self):
        self.a = crear_edificio("A")
        self.b = crear_edificio("B")
        self.unidad_b = Unidad.objects.create(edificio=self.b, numero="101")
        Unidad.objects.create(edificio=self.a, numero="201")
        self.admin_a = crear_usuario(self.a, Rol.ADMIN)

    def test_lista_solo_las_unidades_propias(self):
        datos = cliente(self.admin_a).get("/api/unidades/").data["results"]
        self.assertEqual([u["numero"] for u in datos], ["201"])

    def test_detalle_de_otro_edificio_es_404(self):
        api = cliente(self.admin_a)
        self.assertEqual(api.get(f"/api/unidades/{self.unidad_b.pk}/").status_code, 404)
        self.assertEqual(api.patch(f"/api/unidades/{self.unidad_b.pk}/", {"propietario": "x"}).status_code, 404)

    def test_lo_creado_queda_en_el_edificio_propio_aunque_se_envie_otro(self):
        respuesta = cliente(self.admin_a).post("/api/unidades/", {"numero": "301", "edificio": self.b.pk})
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(Unidad.objects.get(pk=respuesta.data["id"]).edificio, self.a)

    def test_gasto_no_puede_apuntar_a_cuota_de_otro_edificio(self):
        cuota_b = CuotaExtraordinaria.objects.create(
            edificio=self.b, descripcion="Fachada", valor_total=800000, num_cuotas=2,
            fecha_inicio="2026-01-01",
        )
        respuesta = cliente(self.admin_a).post("/api/gastos/", {
            "categoria": "mantenimiento", "descripcion": "Pintura", "fecha": "2026-01-10",
            "valor": "50000", "cuota_extra": cuota_b.pk,
        })
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn("cuota_extra", respuesta.data)

    def test_superadmin_elige_edificio_con_cabecera(self):
        superadmin = crear_usuario(None, Rol.SUPERADMIN, "root")
        api = cliente(superadmin)
        self.assertEqual(api.get("/api/unidades/").status_code, 403)  # sin edificio propio
        datos = api.get("/api/unidades/", HTTP_X_EDIFICIO=str(self.b.pk)).data["results"]
        self.assertEqual([u["numero"] for u in datos], ["101"])
        self.assertEqual(api.get("/api/unidades/", HTTP_X_EDIFICIO="999").status_code, 404)

    def test_cabecera_ignorada_si_no_es_superadmin(self):
        datos = cliente(self.admin_a).get("/api/unidades/", HTTP_X_EDIFICIO=str(self.b.pk)).data["results"]
        self.assertEqual([u["numero"] for u in datos], ["201"])


class PermisosPorRolTests(TestCase):
    def setUp(self):
        self.edificio = crear_edificio()
        self.admin = crear_usuario(self.edificio, Rol.ADMIN)
        self.tesorero = crear_usuario(self.edificio, Rol.TESORERO)
        self.residente = crear_usuario(self.edificio, Rol.RESIDENTE)

    def test_tesorero_lee_pero_no_crea_unidades(self):
        api = cliente(self.tesorero)
        self.assertEqual(api.get("/api/unidades/").status_code, 200)
        self.assertEqual(api.post("/api/unidades/", {"numero": "101"}).status_code, 403)

    def test_tesorero_registra_gastos_pero_solo_admin_los_borra(self):
        gasto = {"categoria": "aseo", "descripcion": "Escobas", "fecha": "2026-01-10", "valor": "20000"}
        creado = cliente(self.tesorero).post("/api/gastos/", gasto)
        self.assertEqual(creado.status_code, 201)
        url = f"/api/gastos/{creado.data['id']}/"
        self.assertEqual(cliente(self.tesorero).delete(url).status_code, 403)
        self.assertEqual(cliente(self.admin).delete(url).status_code, 204)

    def test_residente_aun_no_tiene_acceso(self):
        api = cliente(self.residente)
        self.assertEqual(api.get("/api/unidades/").status_code, 403)
        self.assertEqual(api.get("/api/auth/me/").status_code, 200)

    def test_usuario_inactivo_no_entra(self):
        self.tesorero.is_active = False
        self.tesorero.save()
        self.assertEqual(cliente(self.tesorero).get("/api/unidades/").status_code, 403)

    def test_tarifas_no_se_editan_ni_borran(self):
        api = cliente(self.admin)
        creada = api.post("/api/tarifas/", {"valor": "150000", "vigente_desde": "2026-01-01"})
        self.assertEqual(creada.status_code, 201)
        url = f"/api/tarifas/{creada.data['id']}/"
        self.assertEqual(api.patch(url, {"valor": "1"}).status_code, 405)
        self.assertEqual(api.delete(url).status_code, 405)

    def test_tarifa_debe_iniciar_el_dia_1(self):
        respuesta = cliente(self.admin).post("/api/tarifas/", {"valor": "150000", "vigente_desde": "2026-01-15"})
        self.assertEqual(respuesta.status_code, 400)


class GestionUsuariosTests(TestCase):
    def setUp(self):
        self.edificio = crear_edificio()
        self.admin = crear_usuario(self.edificio, Rol.ADMIN)
        self.superadmin = crear_usuario(self.edificio, Rol.SUPERADMIN, "root")

    def test_solo_admin_gestiona_usuarios(self):
        tesorero = crear_usuario(self.edificio, Rol.TESORERO)
        self.assertEqual(cliente(tesorero).get("/api/usuarios/").status_code, 403)

    def test_superadmin_no_aparece_ni_se_puede_crear(self):
        api = cliente(self.admin)
        nombres = [u["username"] for u in api.get("/api/usuarios/").data["results"]]
        self.assertNotIn("root", nombres)
        self.assertEqual(api.get(f"/api/usuarios/{self.superadmin.pk}/").status_code, 404)
        creado = api.post("/api/usuarios/", {"username": "x", "rol": "superadmin", "password": "Clave-larga-2026"})
        self.assertEqual(creado.status_code, 400)

    def test_crea_usuario_con_clave_cifrada_en_su_edificio(self):
        creado = cliente(self.admin).post(
            "/api/usuarios/", {"username": "teso2", "rol": "tesorero", "password": "Clave-larga-2026"}
        )
        self.assertEqual(creado.status_code, 201)
        self.assertNotIn("password", creado.data)
        usuario = Usuario.objects.get(username="teso2")
        self.assertEqual(usuario.edificio, self.edificio)
        self.assertTrue(usuario.check_password("Clave-larga-2026"))

    def test_clave_debil_rechazada(self):
        creado = cliente(self.admin).post("/api/usuarios/", {"username": "t3", "rol": "tesorero", "password": "123"})
        self.assertEqual(creado.status_code, 400)

    def test_admin_no_puede_desactivarse_ni_cambiarse_el_rol(self):
        api = cliente(self.admin)
        url = f"/api/usuarios/{self.admin.pk}/"
        self.assertEqual(api.patch(url, {"is_active": False}).status_code, 400)
        self.assertEqual(api.patch(url, {"rol": "tesorero"}).status_code, 400)
