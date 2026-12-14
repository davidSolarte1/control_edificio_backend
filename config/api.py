"""Rutas REST de la API. Un solo router para todas las apps."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.cobros.views import CargoViewSet, CuotaExtraordinariaViewSet, TarifaViewSet
from apps.core.views import UsuarioViewSet
from apps.gastos.views import FacturaServicioViewSet, GastoViewSet
from apps.pagos.views import PagoViewSet, PoliticaDatosViewSet
from apps.unidades.views import UnidadViewSet

router = DefaultRouter(trailing_slash=True)
router.register("usuarios", UsuarioViewSet, basename="usuario")
router.register("unidades", UnidadViewSet, basename="unidad")
router.register("tarifas", TarifaViewSet, basename="tarifa")
router.register("cuotas-extra", CuotaExtraordinariaViewSet, basename="cuota-extra")
router.register("cargos", CargoViewSet, basename="cargo")
router.register("politicas", PoliticaDatosViewSet, basename="politica")
router.register("pagos", PagoViewSet, basename="pago")
router.register("facturas", FacturaServicioViewSet, basename="factura")
router.register("gastos", GastoViewSet, basename="gasto")

urlpatterns = [
    path("", include("apps.core.urls")),
    path("", include(router.urls)),
]
