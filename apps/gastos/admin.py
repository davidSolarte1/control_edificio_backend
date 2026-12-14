from django.contrib import admin

from .models import FacturaServicio, Gasto


@admin.register(FacturaServicio)
class FacturaServicioAdmin(admin.ModelAdmin):
    list_display = ["proveedor", "edificio", "periodo", "valor", "vence", "confirmada"]
    list_filter = ["edificio", "confirmada"]
    search_fields = ["proveedor", "numero"]
    readonly_fields = ["datos_ia", "registrado_por"]


@admin.register(Gasto)
class GastoAdmin(admin.ModelAdmin):
    list_display = ["fecha", "edificio", "categoria", "descripcion", "valor"]
    list_filter = ["edificio", "categoria"]
    search_fields = ["descripcion", "proveedor"]
    readonly_fields = ["registrado_por"]
