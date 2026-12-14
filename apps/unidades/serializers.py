from rest_framework import serializers

from .models import Unidad


class UnidadSerializer(serializers.ModelSerializer):
    # Calculados en UnidadQuerySet.con_saldo(); no se guardan.
    total_cargado = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    total_pagado = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    saldo = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = Unidad
        fields = [
            "id", "numero", "propietario", "telefono", "email", "activa", "notas",
            "total_cargado", "total_pagado", "saldo",
        ]

    def validate_numero(self, valor: str) -> str:
        valor = valor.strip()
        repetida = Unidad.objects.filter(edificio=self.context["edificio"], numero__iexact=valor)
        if self.instance is not None:
            repetida = repetida.exclude(pk=self.instance.pk)
        if repetida.exists():
            raise serializers.ValidationError("Ya existe una unidad con ese número.")
        return valor
