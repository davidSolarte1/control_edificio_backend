"""
Aislamiento por edificio (R12).

Toda vista de datos de un edificio hereda `VistaDeEdificio`: el queryset se
filtra por el edificio del usuario y lo que se crea queda en ese edificio.
Nunca se acepta `edificio` desde el cuerpo de la petición.
"""

from rest_framework import serializers
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.request import Request

from .models import Edificio
from .permissions import PermisoPorRol

CABECERA_EDIFICIO = "X-Edificio"


def edificio_de(request: Request) -> Edificio:
    """
    Edificio sobre el que actúa la petición.

    Los usuarios normales solo ven el suyo. El superadmin usa el suyo o elige
    otro con la cabecera `X-Edificio: <id>`.
    """
    if hasattr(request, "_edificio"):
        return request._edificio

    usuario = request.user
    edificio = usuario.edificio
    elegido = request.headers.get(CABECERA_EDIFICIO)
    if elegido and usuario.es_superadmin:
        if not elegido.isdigit():
            raise NotFound("Edificio no encontrado.")
        edificio = Edificio.objects.filter(pk=int(elegido)).first()
        if edificio is None:
            raise NotFound("Edificio no encontrado.")

    if edificio is None:
        raise PermissionDenied("El usuario no tiene un edificio asignado.")
    if not edificio.activo and not usuario.es_superadmin:
        raise PermissionDenied("El edificio está inactivo.")

    request._edificio = edificio
    return edificio


class VistaDeEdificio:
    """Mixin para ViewSets de DRF con datos de un solo edificio."""

    permission_classes = [PermisoPorRol]

    @property
    def edificio(self) -> Edificio:
        return edificio_de(self.request)

    def get_queryset(self):
        return super().get_queryset().filter(edificio=self.edificio)

    def get_serializer_context(self):
        contexto = super().get_serializer_context()
        if getattr(self.request, "user", None) and self.request.user.is_authenticated:
            contexto["edificio"] = self.edificio
        return contexto

    def perform_create(self, serializer) -> None:
        serializer.save(edificio=self.edificio, **self.datos_extra_al_crear())

    def datos_extra_al_crear(self) -> dict:
        return {}


class RelacionDelEdificio(serializers.PrimaryKeyRelatedField):
    """
    Llave foránea que solo acepta objetos del edificio de la petición.

    Así nadie puede, por ejemplo, registrar un gasto contra la cuota
    extraordinaria de otro edificio adivinando su id.
    """

    def get_queryset(self):
        queryset = super().get_queryset()
        edificio = self.context.get("edificio")
        if edificio is None:
            return queryset.none()
        return queryset.filter(edificio=edificio)
