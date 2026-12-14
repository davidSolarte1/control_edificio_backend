from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import Edificio, Rol, Usuario


class EdificioSerializer(serializers.ModelSerializer):
    class Meta:
        model = Edificio
        fields = [
            "id", "nombre", "nit", "direccion", "ciudad", "telefono", "logo",
            "dia_vencimiento", "consecutivo_recibo", "activo",
        ]
        read_only_fields = ["id", "consecutivo_recibo", "activo"]


class EdificioResumenSerializer(serializers.ModelSerializer):
    class Meta:
        model = Edificio
        fields = ["id", "nombre", "nit"]


class MeSerializer(serializers.ModelSerializer):
    edificio = EdificioResumenSerializer(read_only=True)
    nombre_completo = serializers.CharField(source="get_full_name", read_only=True)

    class Meta:
        model = Usuario
        fields = [
            "id", "username", "first_name", "last_name", "nombre_completo",
            "email", "telefono", "rol", "edificio",
        ]
        read_only_fields = ["id", "username", "rol", "edificio"]


class CambiarClaveSerializer(serializers.Serializer):
    clave_actual = serializers.CharField(write_only=True)
    clave_nueva = serializers.CharField(write_only=True)

    def validate_clave_actual(self, valor: str) -> str:
        if not self.context["request"].user.check_password(valor):
            raise serializers.ValidationError("La clave actual no es correcta.")
        return valor

    def validate_clave_nueva(self, valor: str) -> str:
        validate_password(valor, self.context["request"].user)
        return valor


# Roles que un admin de edificio puede asignar. El superadmin nunca se crea por la API.
ROLES_ASIGNABLES = [Rol.ADMIN, Rol.TESORERO, Rol.RESIDENTE]


class UsuarioSerializer(serializers.ModelSerializer):
    rol = serializers.ChoiceField(choices=[(r.value, r.label) for r in ROLES_ASIGNABLES])
    password = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = Usuario
        fields = [
            "id", "username", "first_name", "last_name", "email", "telefono",
            "rol", "is_active", "last_login", "password",
        ]
        read_only_fields = ["id", "last_login"]

    def validate(self, datos: dict) -> dict:
        if self.instance is None and not datos.get("password"):
            raise serializers.ValidationError({"password": "La clave es obligatoria."})
        if datos.get("password"):
            usuario = self.instance or Usuario(**{k: v for k, v in datos.items() if k != "password"})
            validate_password(datos["password"], usuario)

        actual = self.context["request"].user
        if self.instance is not None and self.instance.pk == actual.pk:
            if datos.get("is_active") is False:
                raise serializers.ValidationError({"is_active": "No puede desactivarse a sí mismo."})
            if "rol" in datos and datos["rol"] != actual.rol:
                raise serializers.ValidationError({"rol": "No puede cambiar su propio rol."})
        return datos

    def create(self, datos: dict) -> Usuario:
        password = datos.pop("password")
        usuario = Usuario(**datos)
        usuario.set_password(password)
        usuario.save()
        return usuario

    def update(self, usuario: Usuario, datos: dict) -> Usuario:
        password = datos.pop("password", None)
        for campo, valor in datos.items():
            setattr(usuario, campo, valor)
        if password:
            usuario.set_password(password)
        usuario.save()
        return usuario
