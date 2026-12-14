from django.contrib import admin

from apps.core.admin import SoloLecturaAdmin

from .models import FirmaRecibo, Pago, PagoAplicacion, PoliticaDatos


@admin.register(PoliticaDatos)
class PoliticaDatosAdmin(admin.ModelAdmin):
    list_display = ["version", "edificio", "vigente_desde"]
    list_filter = ["edificio"]

    def has_change_permission(self, request, obj=None) -> bool:
        return False  # Inmutable: una firma apunta a la versión que se aceptó.

    def has_delete_permission(self, request, obj=None) -> bool:
        return False


class AplicacionInline(admin.TabularInline):
    model = PagoAplicacion
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False


@admin.register(Pago)
class PagoAdmin(SoloLecturaAdmin):
    list_display = ["recibo_numero", "unidad", "fecha", "valor", "medio", "anulado"]
    list_filter = ["edificio", "medio", "anulado"]
    search_fields = ["unidad__numero", "referencia", "recibo_numero"]
    inlines = [AplicacionInline]


@admin.register(FirmaRecibo)
class FirmaReciboAdmin(SoloLecturaAdmin):
    list_display = ["pago", "nombre", "firmado_en", "politica"]
