from rest_framework import mixins, viewsets

from apps.core import filtros
from apps.core.models import Rol
from apps.core.tenancy import VistaDeEdificio

from .models import Cargo, CuotaExtraordinaria, EstadoCargo, TarifaAdministracion, TipoCargo
from .serializers import CargoSerializer, CuotaExtraordinariaSerializer, TarifaSerializer


class TarifaViewSet(
    VistaDeEdificio,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    """R1: historial de tarifas. Solo se agregan; nunca se editan ni borran."""

    queryset = TarifaAdministracion.objects.all()
    serializer_class = TarifaSerializer
    rol_escritura = Rol.ADMIN

    def datos_extra_al_crear(self) -> dict:
        return {"creado_por": self.request.user}


class CuotaExtraordinariaViewSet(VistaDeEdificio, viewsets.ReadOnlyModelViewSet):
    """Consulta. La creación (con la división entre aptos) llega en el paso 3."""

    queryset = CuotaExtraordinaria.objects.all()
    serializer_class = CuotaExtraordinariaSerializer


class CargoViewSet(VistaDeEdificio, viewsets.ReadOnlyModelViewSet):
    """
    Consulta de cargos con su saldo. Se generan con los servicios del paso 3.
    Filtros: ?unidad= &tipo=ADMIN|EXTRA &periodo=AAAA-MM &desde=AAAA-MM
             &hasta=AAAA-MM &cuota_extra= &estado=pendiente|parcial|pagado
    """

    queryset = Cargo.objects.select_related("unidad")
    serializer_class = CargoSerializer

    def get_queryset(self):
        request = self.request
        queryset = super().get_queryset().con_saldo()
        if (unidad := filtros.entero(request, "unidad")) is not None:
            queryset = queryset.filter(unidad_id=unidad)
        if tipo := filtros.opcion(request, "tipo", TipoCargo):
            queryset = queryset.filter(tipo=tipo)
        if periodo := filtros.mes(request, "periodo"):
            queryset = queryset.filter(periodo=periodo)
        if desde := filtros.mes(request, "desde"):
            queryset = queryset.filter(periodo__gte=desde)
        if hasta := filtros.mes(request, "hasta"):
            queryset = queryset.filter(periodo__lte=hasta)
        if (cuota := filtros.entero(request, "cuota_extra")) is not None:
            queryset = queryset.filter(cuota_extra_id=cuota)
        match filtros.opcion(request, "estado", EstadoCargo):
            case EstadoCargo.PENDIENTE:
                queryset = queryset.filter(pagado=0)
            case EstadoCargo.PARCIAL:
                queryset = queryset.filter(pagado__gt=0, saldo__gt=0)
            case EstadoCargo.PAGADO:
                queryset = queryset.filter(saldo__lte=0)
        return queryset
