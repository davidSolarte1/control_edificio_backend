from rest_framework import mixins, viewsets

from apps.core import filtros
from apps.core.models import Rol
from apps.core.tenancy import VistaDeEdificio

from .models import MedioPago, Pago, PoliticaDatos
from .serializers import PagoSerializer, PoliticaDatosSerializer


class PoliticaDatosViewSet(
    VistaDeEdificio,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    """Versiones de la política de datos. Inmutables: solo se agregan."""

    queryset = PoliticaDatos.objects.all()
    serializer_class = PoliticaDatosSerializer
    rol_escritura = Rol.ADMIN


class PagoViewSet(VistaDeEdificio, viewsets.ReadOnlyModelViewSet):
    """
    Consulta de pagos. Registrar y anular llega en el paso 3 (services).
    Filtros: ?unidad= &medio=efectivo|transferencia &desde= &hasta= &anulado=
    """

    queryset = Pago.objects.select_related("unidad", "firma").prefetch_related("aplicaciones__cargo")
    serializer_class = PagoSerializer

    def get_queryset(self):
        request = self.request
        queryset = super().get_queryset()
        if (unidad := filtros.entero(request, "unidad")) is not None:
            queryset = queryset.filter(unidad_id=unidad)
        if medio := filtros.opcion(request, "medio", MedioPago):
            queryset = queryset.filter(medio=medio)
        if desde := filtros.fecha(request, "desde"):
            queryset = queryset.filter(fecha__gte=desde)
        if hasta := filtros.fecha(request, "hasta"):
            queryset = queryset.filter(fecha__lte=hasta)
        if (anulado := filtros.booleano(request, "anulado")) is not None:
            queryset = queryset.filter(anulado=anulado)
        return queryset
