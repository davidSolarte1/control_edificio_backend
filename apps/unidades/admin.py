from django.contrib import admin

from .models import Unidad


@admin.register(Unidad)
class UnidadAdmin(admin.ModelAdmin):
    list_display = ["numero", "edificio", "propietario", "telefono", "activa"]
    list_filter = ["edificio", "activa"]
    search_fields = ["numero", "propietario"]
