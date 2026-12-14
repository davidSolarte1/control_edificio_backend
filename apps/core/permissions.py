from rest_framework.permissions import SAFE_METHODS, BasePermission

from .models import Rol


class PermisoPorRol(BasePermission):
    """
    Permiso según el rol mínimo que declara la vista.

    - `rol_lectura`: rol mínimo para GET/HEAD/OPTIONS (por defecto, tesorero).
    - `rol_escritura`: rol mínimo para el resto (por defecto, admin).
    - `rol_por_accion`: excepciones por acción, p. ej. {"destroy": Rol.ADMIN}.

    El rol `residente` (fase 3) aún no tiene acceso a los datos del edificio.
    """

    def has_permission(self, request, view) -> bool:
        usuario = request.user
        if not (usuario and usuario.is_authenticated):
            return False
        accion = getattr(view, "action", None)
        excepciones = getattr(view, "rol_por_accion", {})
        if accion in excepciones:
            minimo = excepciones[accion]
        elif request.method in SAFE_METHODS:
            minimo = getattr(view, "rol_lectura", Rol.TESORERO)
        else:
            minimo = getattr(view, "rol_escritura", Rol.ADMIN)
        return usuario.tiene_rol(minimo)
