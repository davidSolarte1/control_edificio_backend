"""Valores en letras para el recibo: 150000 → 'CIENTO CINCUENTA MIL PESOS M/CTE'."""

from decimal import ROUND_HALF_UP, Decimal

_UNIDADES = [
    "cero", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve",
    "diez", "once", "doce", "trece", "catorce", "quince", "dieciséis", "diecisiete",
    "dieciocho", "diecinueve", "veinte", "veintiuno", "veintidós", "veintitrés",
    "veinticuatro", "veinticinco", "veintiséis", "veintisiete", "veintiocho", "veintinueve",
]
_DECENAS = ["", "", "", "treinta", "cuarenta", "cincuenta", "sesenta", "setenta", "ochenta", "noventa"]
_CENTENAS = [
    "", "ciento", "doscientos", "trescientos", "cuatrocientos", "quinientos",
    "seiscientos", "setecientos", "ochocientos", "novecientos",
]


def _apocopar(texto: str) -> str:
    """'uno' → 'un' y 'veintiuno' → 'veintiún' delante de mil, millón o pesos."""
    if texto.endswith("veintiuno"):
        return texto[:-9] + "veintiún"
    if texto.endswith("uno"):
        return texto[:-3] + "un"
    return texto


def _hasta_999(n: int) -> str:
    if n == 100:
        return "cien"
    centenas, resto = divmod(n, 100)
    partes = [_CENTENAS[centenas]] if centenas else []
    if resto:
        if resto < 30:
            partes.append(_UNIDADES[resto])
        else:
            decenas, unidades = divmod(resto, 10)
            partes.append(_DECENAS[decenas] + (f" y {_UNIDADES[unidades]}" if unidades else ""))
    return " ".join(partes)


def entero_a_letras(n: int) -> str:
    if n < 0:
        raise ValueError("Solo valores positivos.")
    if n == 0:
        return "cero"
    partes = []
    millones, resto = divmod(n, 1_000_000)
    miles, unidades = divmod(resto, 1000)
    if millones:
        if millones == 1:
            partes.append("un millón")
        else:
            partes.append(f"{_apocopar(entero_a_letras(millones))} millones")
    if miles:
        partes.append("mil" if miles == 1 else f"{_apocopar(_hasta_999(miles))} mil")
    if unidades:
        partes.append(_hasta_999(unidades))
    return " ".join(partes)


def pesos_en_letras(valor: Decimal) -> str:
    valor = Decimal(valor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    pesos = int(valor)
    centavos = int((valor - pesos) * 100)
    texto = _apocopar(entero_a_letras(pesos))
    # "un millón de pesos", pero "un millón cien mil pesos".
    if pesos and pesos % 1_000_000 == 0:
        texto += " de"
    texto += " peso" if pesos == 1 else " pesos"
    if centavos:
        texto += f" con {_apocopar(entero_a_letras(centavos))} centavo{'s' if centavos != 1 else ''}"
    return f"{texto} m/cte".upper()
