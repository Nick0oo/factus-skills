"""Clasifica una página sin recibir documentos ni hacer solicitudes."""


def diagnostico(*, ok, solicitada, recibida, total, filas, procesadas):
    """Compara conteos antes de aplicar filtros locales o deduplicar."""
    valores = (solicitada, recibida, total, filas, procesadas)
    if ok is not True or any(type(n) is not int or n < 0 for n in valores):
        return "indeterminado"
    if solicitada < 1 or recibida != solicitada or filas != procesadas or filas > total:
        return "indeterminado"
    if filas:
        return "con filas"
    if solicitada != 1 or total:
        return "revisar paginación"
    return "sin coincidencias para estos filtros"
