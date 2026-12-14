from rest_framework import serializers

from .models import Pago, PagoAplicacion, PoliticaDatos


class PoliticaDatosSerializer(serializers.ModelSerializer):
    class Meta:
        model = PoliticaDatos
        fields = ["id", "version", "texto", "vigente_desde", "creado_en"]
        read_only_fields = ["id", "creado_en"]

    def validate_version(self, valor: str) -> str:
        valor = valor.strip()
        if PoliticaDatos.objects.filter(edificio=self.context["edificio"], version=valor).exists():
            raise serializers.ValidationError("Esa versión ya existe. Las políticas no se editan: cree una versión nueva.")
        return valor


class PagoAplicacionSerializer(serializers.ModelSerializer):
    concepto = serializers.CharField(source="cargo.concepto", read_only=True)
    periodo = serializers.DateField(source="cargo.periodo", read_only=True)

    class Meta:
        model = PagoAplicacion
        fields = ["cargo", "concepto", "periodo", "valor"]


class PagoSerializer(serializers.ModelSerializer):
    unidad_numero = serializers.CharField(source="unidad.numero", read_only=True)
    aplicaciones = PagoAplicacionSerializer(many=True, read_only=True)
    firmado_por = serializers.SerializerMethodField()

    class Meta:
        model = Pago
        fields = [
            "id", "unidad", "unidad_numero", "fecha", "valor", "medio", "referencia",
            "comprobante", "observaciones", "recibo_numero", "recibo_pdf", "recibo_hash",
            "anulado", "anulado_motivo", "anulado_en", "aplicaciones", "firmado_por", "creado_en",
        ]
        read_only_fields = fields

    def get_firmado_por(self, pago: Pago) -> str | None:
        # La cédula y la imagen de la firma no se exponen en listados (Ley 1581).
        firma = getattr(pago, "firma", None)
        return firma.nombre if firma else None
