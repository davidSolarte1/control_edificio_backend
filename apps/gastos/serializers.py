from rest_framework import serializers

from apps.cobros.models import CuotaExtraordinaria
from apps.core.tenancy import RelacionDelEdificio

from .models import FacturaServicio, Gasto


class FacturaServicioSerializer(serializers.ModelSerializer):
    pagada = serializers.SerializerMethodField()

    class Meta:
        model = FacturaServicio
        fields = [
            "id", "proveedor", "numero", "periodo", "valor", "vence", "imagen",
            "datos_ia", "confirmada", "pagada", "creado_en",
        ]
        read_only_fields = ["id", "datos_ia", "pagada", "creado_en"]

    def get_pagada(self, factura: FacturaServicio) -> bool:
        return hasattr(factura, "gasto")


class GastoSerializer(serializers.ModelSerializer):
    factura_servicio = RelacionDelEdificio(
        queryset=FacturaServicio.objects.all(), required=False, allow_null=True
    )
    cuota_extra = RelacionDelEdificio(
        queryset=CuotaExtraordinaria.objects.all(), required=False, allow_null=True
    )

    class Meta:
        model = Gasto
        fields = [
            "id", "categoria", "descripcion", "proveedor", "fecha", "valor", "medio",
            "soporte", "factura_servicio", "cuota_extra", "creado_en",
        ]
        read_only_fields = ["id", "creado_en"]

    def validate_factura_servicio(self, factura: FacturaServicio | None) -> FacturaServicio | None:
        if factura is None:
            return None
        if not factura.confirmada:
            # R11: los datos de la factura deben estar confirmados por una persona.
            raise serializers.ValidationError("La factura aún no está confirmada.")
        otro = Gasto.objects.filter(factura_servicio=factura)
        if self.instance is not None:
            otro = otro.exclude(pk=self.instance.pk)
        if otro.exists():
            raise serializers.ValidationError("Esa factura ya tiene un gasto registrado.")
        return factura
