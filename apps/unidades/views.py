from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.cobros.models import Cargo
from apps.cobros.serializers import CargoSerializer
from apps.core import filtros
from apps.core.models import Rol
from apps.core.tenancy import VistaDeEdificio
from apps.pagos.models import Pago
from apps.pagos.serializers import PagoSerializer

from .models import Unidad
from .serializers import UnidadSerializer


class UnidadViewSet(
    VistaDeEdificio,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """
    Unidades del edificio con su saldo. No se borran: se desactivan.
    Filtros: ?activa=true|false
    """

    queryset = Unidad.objects.all()
    serializer_class = UnidadSerializer
    rol_escritura = Rol.ADMIN

    def get_queryset(self):
        queryset = super().get_queryset().con_saldo()
        activa = filtros.booleano(self.request, "activa")
        if activa is not None:
            queryset = queryset.filter(activa=activa)
        return queryset

    @action(detail=True, url_path="estado-cuenta")
    def estado_cuenta(self, request, pk=None):
        """Cargos con su saldo y pagos de la unidad, del más antiguo al más reciente."""
        unidad = self.get_object()
        cargos = Cargo.objects.filter(unidad=unidad).con_saldo().select_related("cuota_extra")
        pagos = (
            Pago.objects.filter(unidad=unidad)
            .select_related("unidad", "firma")
            .prefetch_related("aplicaciones__cargo")
        )
        return Response({
            "unidad": UnidadSerializer(unidad, context=self.get_serializer_context()).data,
            "cargos": CargoSerializer(cargos, many=True).data,
            "pagos": PagoSerializer(pagos, many=True, context=self.get_serializer_context()).data,
        })
