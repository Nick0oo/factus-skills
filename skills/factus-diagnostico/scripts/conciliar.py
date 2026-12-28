"""Simula decisiones locales con evidencia sintética. Nunca envía solicitudes."""


def diagnosticar(estado, coincidencia, habilitado=None):
    if estado == 402 or estado == 403 or habilitado is False:
        return "Detener. Revisar suscripción y permisos con el administrador."
    if coincidencia == "validada idéntica":
        return "Recuperar el comprobante propio sin repetir la emisión."
    if coincidencia == "pendiente propia":
        return "Bloquear la operación propia. Revisar su estado sin borrar ni reenviar."
    if estado == 409 and coincidencia == "ausente":
        return "Bloqueo sin coincidencia propia. Escalar sin consultar datos ajenos ni reenviar."
    if estado == "timeout" and coincidencia == "ausente" and habilitado is True:
        return "Revisar autorización de reintento, referencia y cuerpo originales. No enviar."
    return "Resultado indeterminado. Detener sin reenviar."


if __name__ == "__main__":
    for caso, evidencia in [
        ("Duplicado confirmado", (200, "validada idéntica")),
        ("Conflicto propio", (409, "pendiente propia")),
        ("Posible bloqueo ajeno", (409, "ausente")),
        ("Consulta fallida", (409, "incierta")),
        ("Sin habilitación", (403, "incierta", False)),
    ]:
        print(f"{caso} | {diagnosticar(*evidencia)}")
