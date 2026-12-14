from django.test import TestCase
from rest_framework.test import APIClient

from apps.core.models import Rol

from .utils import CLAVE, cliente, crear_edificio, crear_usuario


class AutenticacionTests(TestCase):
    def setUp(self):
        self.edificio = crear_edificio()
        self.usuario = crear_usuario(self.edificio, Rol.TESORERO, "tesorero")

    def login(self, clave: str = CLAVE):
        return APIClient().post("/api/auth/login/", {"username": "tesorero", "password": clave})

    def test_login_entrega_tokens_y_me_devuelve_rol_y_edificio(self):
        respuesta = self.login()
        self.assertEqual(respuesta.status_code, 200)
        api = APIClient()
        api.credentials(HTTP_AUTHORIZATION=f"Bearer {respuesta.data['access']}")
        me = api.get("/api/auth/me/")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.data["rol"], "tesorero")
        self.assertEqual(me.data["edificio"]["id"], self.edificio.pk)

    def test_clave_incorrecta(self):
        self.assertEqual(self.login("mala").status_code, 401)

    def test_sin_token_no_hay_acceso(self):
        self.assertEqual(APIClient().get("/api/unidades/").status_code, 401)

    def test_logout_invalida_el_refresh(self):
        tokens = self.login().data
        api = cliente(self.usuario)
        self.assertEqual(api.post("/api/auth/logout/", {"refresh": tokens["refresh"]}).status_code, 205)
        reuso = APIClient().post("/api/auth/refresh/", {"refresh": tokens["refresh"]})
        self.assertEqual(reuso.status_code, 401)

    def test_refresh_rota_y_el_anterior_deja_de_servir(self):
        tokens = self.login().data
        nuevo = APIClient().post("/api/auth/refresh/", {"refresh": tokens["refresh"]})
        self.assertEqual(nuevo.status_code, 200)
        reuso = APIClient().post("/api/auth/refresh/", {"refresh": tokens["refresh"]})
        self.assertEqual(reuso.status_code, 401)

    def test_me_no_permite_cambiar_rol(self):
        api = cliente(self.usuario)
        api.patch("/api/auth/me/", {"rol": "admin", "first_name": "Ana"})
        self.usuario.refresh_from_db()
        self.assertEqual(self.usuario.rol, Rol.TESORERO)
        self.assertEqual(self.usuario.first_name, "Ana")

    def test_cambiar_clave(self):
        api = cliente(self.usuario)
        mala = api.post("/api/auth/cambiar-clave/", {"clave_actual": "x", "clave_nueva": "Otra-clave-2026"})
        self.assertEqual(mala.status_code, 400)
        buena = api.post("/api/auth/cambiar-clave/", {"clave_actual": CLAVE, "clave_nueva": "Otra-clave-2026"})
        self.assertEqual(buena.status_code, 204)
        self.usuario.refresh_from_db()
        self.assertTrue(self.usuario.check_password("Otra-clave-2026"))
