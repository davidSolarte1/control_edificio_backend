"""Validación y limpieza de la imagen de la firma dibujada (R9)."""

from io import BytesIO

from django.core.files.base import ContentFile
from PIL import Image, UnidentifiedImageError

from apps.core.errores import ReglaDeNegocio

MAX_BYTES_FIRMA = 1024 * 1024  # Un trazo en PNG pesa decenas de KB.
MAX_LADO_FIRMA = 2000


def _tiene_trazo(imagen: Image.Image) -> bool:
    """Hay tinta si, sobre fondo blanco, algún píxel no es casi blanco."""
    fondo = Image.new("RGBA", imagen.size, (255, 255, 255, 255))
    gris = Image.alpha_composite(fondo, imagen).convert("L")
    tinta = gris.point(lambda valor: 255 if valor < 200 else 0)
    return tinta.getbbox() is not None


def limpiar_firma(archivo) -> ContentFile:
    """
    Acepta solo un PNG real y razonable, y lo vuelve a codificar desde los
    píxeles: así se descarta cualquier contenido o metadato escondido.
    """
    if archivo.size > MAX_BYTES_FIRMA:
        raise ReglaDeNegocio("La imagen de la firma es demasiado grande.", "firma_imagen")
    datos = archivo.read()
    try:
        with Image.open(BytesIO(datos)) as imagen:
            if imagen.format != "PNG":
                raise ReglaDeNegocio("La firma debe ser una imagen PNG.", "firma_imagen")
            if max(imagen.size) > MAX_LADO_FIRMA:
                raise ReglaDeNegocio("La imagen de la firma es demasiado grande.", "firma_imagen")
            imagen.load()
            limpia = Image.new("RGBA", imagen.size)
            limpia.paste(imagen.convert("RGBA"))
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ReglaDeNegocio("La imagen de la firma no es válida.", "firma_imagen") from None

    if not _tiene_trazo(limpia):
        raise ReglaDeNegocio("La firma está en blanco.", "firma_imagen")

    salida = BytesIO()
    limpia.save(salida, format="PNG", optimize=True)
    return ContentFile(salida.getvalue(), name="firma.png")
