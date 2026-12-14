"""
Recibo de Caja Menor en PDF (R5) con WeasyPrint.

Seguridad: el HTML se arma con plantillas de Django (todo escapado) y el
cargador de recursos de WeasyPrint solo acepta `data:` URIs. Así un dato
manipulado nunca puede hacer que el servidor lea archivos ni pida URLs.
"""

import base64
import hashlib
import mimetypes

from django.core.files.base import ContentFile
from django.template.loader import render_to_string
from django.utils import timezone
from weasyprint import HTML, default_url_fetcher

from apps.core.letras import pesos_en_letras

from .models import Pago


def _solo_data_uris(url: str, *args, **kwargs):
    if not url.startswith("data:"):
        raise ValueError(f"Recurso externo bloqueado en el recibo: {url[:40]}")
    return default_url_fetcher(url, *args, **kwargs)


def _data_uri(archivo) -> str | None:
    if not archivo:
        return None
    tipo = mimetypes.guess_type(archivo.name)[0] or "application/octet-stream"
    with archivo.open("rb") as abierto:
        return f"data:{tipo};base64,{base64.b64encode(abierto.read()).decode()}"


def generar_pdf(pago: Pago) -> bytes:
    firma = getattr(pago, "firma", None)
    edificio = pago.edificio
    contexto = {
        "pago": pago,
        "edificio": edificio,
        "logo": _data_uri(edificio.logo),
        "aplicaciones": pago.aplicaciones.select_related("cargo").order_by("cargo__periodo", "cargo__id"),
        "valor_en_letras": pesos_en_letras(pago.valor),
        "firma": firma,
        "firma_imagen": _data_uri(firma.imagen) if firma else None,
        "generado_en": timezone.localtime(),
    }
    html = render_to_string("pagos/recibo.html", contexto)
    return HTML(string=html, url_fetcher=_solo_data_uris).write_pdf()


def adjuntar_recibo(pago: Pago) -> None:
    """Genera el PDF, guarda su SHA-256 (R9) y lo asocia al pago."""
    pdf = generar_pdf(pago)
    pago.recibo_hash = hashlib.sha256(pdf).hexdigest()
    pago.recibo_pdf.save(f"recibo-{pago.recibo_numero:05d}.pdf", ContentFile(pdf), save=False)
    pago.save(update_fields=["recibo_pdf", "recibo_hash"])
