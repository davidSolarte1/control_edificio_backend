from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Edificio, Usuario

admin.site.site_header = "App Apto · Administración"
admin.site.site_title = "App Apto"


class SoloLecturaAdmin(admin.ModelAdmin):
    """
    Para modelos que solo cambian por los servicios de negocio (pagos, cargos,
    firmas): el admin permite consultarlos, no crearlos, editarlos ni borrarlos.
    """

    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False


@admin.register(Edificio)
class EdificioAdmin(admin.ModelAdmin):
    list_display = ["nombre", "nit", "ciudad", "consecutivo_recibo", "activo"]
    list_filter = ["activo"]
    search_fields = ["nombre", "nit"]
    readonly_fields = ["consecutivo_recibo", "creado_en", "actualizado_en"]

    def has_delete_permission(self, request, obj=None) -> bool:
        return False


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    list_display = ["username", "get_full_name", "rol", "edificio", "is_active", "last_login"]
    list_filter = ["rol", "edificio", "is_active"]
    fieldsets = [
        *UserAdmin.fieldsets,
        ("App Apto", {"fields": ["rol", "edificio", "telefono"]}),
    ]
    add_fieldsets = [
        *UserAdmin.add_fieldsets,
        ("App Apto", {"fields": ["rol", "edificio"]}),
    ]
