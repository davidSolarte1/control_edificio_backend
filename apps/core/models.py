from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from .fields import VALIDADORES_IMAGEN, RutaPorEdificio


class Edificio(models.Model):
    """Copropiedad. Todo lo demás cuelga de aquí (R12: multi-edificio)."""

    nombre = models.CharField(max_length=120)
    nit = models.CharField("NIT", max_length=20, blank=True)  # R10: opcional.
    direccion = models.CharField("dirección", max_length=200, blank=True)
    ciudad = models.CharField(max_length=80, blank=True)
    telefono = models.CharField("teléfono", max_length=30, blank=True)
    logo = models.FileField(
        upload_to=RutaPorEdificio("logo"), validators=VALIDADORES_IMAGEN, blank=True
    )
    # Último número de recibo emitido. Se incrementa con bloqueo de fila (paso 3).
    consecutivo_recibo = models.PositiveIntegerField(default=0, editable=False)
    # R3: hoy no hay vencimiento; si se configura, los cargos lo toman.
    dia_vencimiento = models.PositiveSmallIntegerField(
        "día de vencimiento",
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(28)],
    )
    activo = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["nombre"]

    def __str__(self) -> str:
        return self.nombre

    @property
    def edificio_id(self) -> int | None:
        # Para que RutaPorEdificio funcione también con el propio edificio.
        return self.pk


class Rol(models.TextChoices):
    SUPERADMIN = "superadmin", "Superadministrador"
    ADMIN = "admin", "Administrador"
    TESORERO = "tesorero", "Tesorero"
    RESIDENTE = "residente", "Residente"


# Jerarquía: cada rol puede todo lo del rol inferior.
NIVEL_ROL = {Rol.RESIDENTE: 1, Rol.TESORERO: 2, Rol.ADMIN: 3, Rol.SUPERADMIN: 4}


class Usuario(AbstractUser):
    rol = models.CharField(max_length=20, choices=Rol.choices, default=Rol.TESORERO)
    # El superadmin puede no tener edificio; los demás roles siempre tienen uno.
    edificio = models.ForeignKey(
        Edificio, on_delete=models.PROTECT, related_name="usuarios", null=True, blank=True
    )
    telefono = models.CharField("teléfono", max_length=30, blank=True)

    class Meta:
        ordering = ["first_name", "last_name", "username"]
        constraints = [
            models.CheckConstraint(
                condition=Q(rol="superadmin") | Q(edificio__isnull=False),
                name="usuario_con_edificio_salvo_superadmin",
            ),
        ]

    def tiene_rol(self, minimo: str) -> bool:
        return self.is_active and NIVEL_ROL[Rol(self.rol)] >= NIVEL_ROL[Rol(minimo)]

    @property
    def es_superadmin(self) -> bool:
        return self.rol == Rol.SUPERADMIN


class ModeloDeEdificio(models.Model):
    """Base de todo modelo que pertenece a un edificio, con fechas de auditoría."""

    edificio = models.ForeignKey(Edificio, on_delete=models.PROTECT, related_name="+")
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
