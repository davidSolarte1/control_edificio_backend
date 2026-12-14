from django.db.models import ProtectedError
from rest_framework import status, viewsets
from rest_framework.response import Response

from apps.core import filtros
from apps.core.models import Rol
from apps.core.tenancy import VistaDeEdificio

from .models import CategoriaGasto, FacturaServicio, Gasto
from .serializers import FacturaServicioSerializer, GastoSerializer


class _ConRegistrador:
    def datos_extra_al_crear(self) -> dict:
        return {"registrado_por": self.request.user}


class FacturaServicioViewSet(_ConRegistrador, VistaDeEdificio, viewsets.ModelViewSet):
    """
    Facturas de servicios. El tesorero las registra; solo el admin las borra,
    y solo si no tienen un gasto asociado.
    Filtros: ?confirmada= &pagada= &desde=AAAA-MM &hasta=AAAA-MM
    """

    queryset = FacturaServicio.objects.select_related("gasto")
    serializer_class = FacturaServicioSerializer
    rol_escritura = Rol.TESORERO
    rol_por_accion = {"destroy": Rol.ADMIN}

    def get_queryset(self):
        request = self.request
        queryset = super().get_queryset()
        if (confirmada := filtros.booleano(request, "confirmada")) is not None:
            queryset = queryset.filter(confirmada=confirmada)
        if (pagada := filtros.booleano(request, "pagada")) is not None:
            queryset = queryset.filter(gasto__isnull=not pagada)
        if desde := filtros.mes(request, "desde"):
            queryset = queryset.filter(periodo__gte=desde)
        if hasta := filtros.mes(request, "hasta"):
            queryset = queryset.filter(periodo__lte=hasta)
        return queryset

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {"detail": "La factura tiene un gasto asociado; borre primero el gasto."},
                status=status.HTTP_409_CONFLICT,
            )


class GastoViewSet(_ConRegistrador, VistaDeEdificio, viewsets.ModelViewSet):
    """
    Gastos del edificio. El tesorero registra y corrige; solo el admin borra.
    Filtros: ?categoria= &desde=AAAA-MM-DD &hasta=AAAA-MM-DD &cuota_extra=
    """

    queryset = Gasto.objects.all()
    serializer_class = GastoSerializer
    rol_escritura = Rol.TESORERO
    rol_por_accion = {"destroy": Rol.ADMIN}

    def get_queryset(self):
        request = self.request
        queryset = super().get_queryset()
        if categoria := filtros.opcion(request, "categoria", CategoriaGasto):
            queryset = queryset.filter(categoria=categoria)
        if desde := filtros.fecha(request, "desde"):
            queryset = queryset.filter(fecha__gte=desde)
        if hasta := filtros.fecha(request, "hasta"):
            queryset = queryset.filter(fecha__lte=hasta)
        if (cuota := filtros.entero(request, "cuota_extra")) is not None:
            queryset = queryset.filter(cuota_extra_id=cuota)
        return queryset
