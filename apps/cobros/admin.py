from django.contrib import admin

from apps.core.admin import SoloLecturaAdmin

from .models import Cargo, CuotaExtraordinaria, TarifaAdministracion


@admin.register(TarifaAdministracion)
class TarifaAdmin(admin.ModelAdmin):
    list_display = ["edificio", "valor", "vigente_desde", "creado_por"]
    list_filter = ["edificio"]
    readonly_fields = ["creado_por"]

    def has_change_permission(self, request, obj=None) -> bool:
        return False  # R1: un cambio de tarifa es un registro nuevo.


@admin.register(CuotaExtraordinaria)
class CuotaExtraordinariaAdmin(SoloLecturaAdmin):
    list_display = ["descripcion", "edificio", "valor_total", "num_cuotas", "fecha_inicio"]
    list_filter = ["edificio"]


@admin.register(Cargo)
class CargoAdmin(SoloLecturaAdmin):
    list_display = ["unidad", "periodo", "tipo", "concepto", "valor"]
    list_filter = ["edificio", "tipo", "periodo"]
    search_fields = ["unidad__numero", "concepto"]
