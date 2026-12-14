from rest_framework import serializers

from apps.core.filtros import validar_primer_dia

from .models import Cargo, CuotaExtraordinaria, EstadoCargo, TarifaAdministracion


class TarifaSerializer(serializers.ModelSerializer):
    class Meta:
        model = TarifaAdministracion
        fields = ["id", "valor", "vigente_desde", "creado_en"]
        read_only_fields = ["id", "creado_en"]

    def validate_vigente_desde(self, valor):
        validar_primer_dia(valor, "vigente_desde")
        if TarifaAdministracion.objects.filter(edificio=self.context["edificio"], vigente_desde=valor).exists():
            raise serializers.ValidationError("Ya hay una tarifa desde ese mes.")
        return valor


class CuotaExtraordinariaSerializer(serializers.ModelSerializer):
    class Meta:
        model = CuotaExtraordinaria
        fields = ["id", "descripcion", "valor_total", "num_cuotas", "fecha_inicio", "creado_en"]
        read_only_fields = fields


class CargoSerializer(serializers.ModelSerializer):
    unidad_numero = serializers.CharField(source="unidad.numero", read_only=True)
    # Calculados en CargoQuerySet.con_saldo(); no se guardan.
    pagado = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    saldo = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    estado = serializers.SerializerMethodField()

    class Meta:
        model = Cargo
        fields = [
            "id", "unidad", "unidad_numero", "periodo", "tipo", "concepto", "valor", "vence",
            "cuota_extra", "numero_cuota", "pagado", "saldo", "estado",
        ]
        read_only_fields = fields

    def get_estado(self, cargo: Cargo) -> str:
        if cargo.saldo <= 0:
            return EstadoCargo.PAGADO
        if cargo.pagado > 0:
            return EstadoCargo.PARCIAL
        return EstadoCargo.PENDIENTE
