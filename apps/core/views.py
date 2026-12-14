from django.db import connection
from django.db.utils import OperationalError
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .models import Rol, Usuario
from .permissions import PermisoPorRol
from .serializers import (
    CambiarClaveSerializer,
    EdificioSerializer,
    MeSerializer,
    UsuarioSerializer,
)
from .tenancy import VistaDeEdificio, edificio_de


@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    """Estado del servicio y de la conexión a la base de datos."""
    try:
        connection.ensure_connection()
        db_ok = True
    except OperationalError:
        db_ok = False
    return Response(
        {"status": "ok" if db_ok else "degraded", "db": db_ok},
        status=200 if db_ok else 503,
    )


# --- Autenticación ---


class LoginView(TokenObtainPairView):
    """Usuario y clave → par de tokens JWT. Limitado contra fuerza bruta."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"


class RefreshView(TokenRefreshView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout(request):
    """Invalida el refresh token (queda en la lista negra)."""
    try:
        RefreshToken(request.data.get("refresh", "")).blacklist()
    except TokenError:
        return Response({"detail": "Token inválido."}, status=status.HTTP_400_BAD_REQUEST)
    return Response(status=status.HTTP_205_RESET_CONTENT)


class MeView(APIView):
    """Datos del usuario autenticado; puede editar su nombre y contacto."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(MeSerializer(request.user).data)

    def patch(self, request):
        serializer = MeSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class CambiarClaveView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        serializer = CambiarClaveSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["clave_nueva"])
        request.user.save(update_fields=["password"])
        return Response(status=status.HTTP_204_NO_CONTENT)


# --- Edificio y usuarios ---


class EdificioActualView(APIView):
    """GET: cualquier rol del edificio. PATCH: admin."""

    permission_classes = [PermisoPorRol]
    rol_lectura = Rol.TESORERO
    rol_escritura = Rol.ADMIN

    def get(self, request):
        return Response(EdificioSerializer(edificio_de(request)).data)

    def patch(self, request):
        serializer = EdificioSerializer(edificio_de(request), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class UsuarioViewSet(
    VistaDeEdificio,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """
    Usuarios del edificio (solo admin). No se borran: se desactivan.
    Los superadmin no aparecen ni se pueden tocar desde aquí.
    """

    queryset = Usuario.objects.exclude(rol=Rol.SUPERADMIN)
    serializer_class = UsuarioSerializer
    rol_lectura = Rol.ADMIN
    rol_escritura = Rol.ADMIN
