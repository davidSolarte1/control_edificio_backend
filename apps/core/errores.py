class ReglaDeNegocio(Exception):
    """
    Una operación viola una regla de negocio (p. ej. pagar más de lo que se
    debe). Las vistas la convierten en un 400 con el mensaje tal cual.
    """

    def __init__(self, mensaje: str, campo: str | None = None) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.campo = campo
