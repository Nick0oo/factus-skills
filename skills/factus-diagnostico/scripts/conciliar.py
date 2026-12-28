"""Simula decisiones locales con evidencia sintética. Nunca envía solicitudes."""
import argparse
import json
from pathlib import Path
import re
import sys

RESPUESTA_DUDOSA = ("timeout", 500, 503)


def diagnosticar(estado, coincidencia, habilitado=None):
    if estado == 402 or estado == 403 or habilitado is False:
        return "Detener. Revisar suscripción y permisos con el administrador."
    if coincidencia == "validada idéntica":
        return "Recuperar el comprobante propio sin repetir la emisión."
    if coincidencia == "pendiente propia":
        return ("Esperar y reconsultar con límite sin borrar ni reenviar. Solo ante demora confirmada "
                "y sin indicios de duplicado, si la integración lo permite y ninguna reserva lo bloquea, "
                "plantear como máximo un reintento con la misma referencia y cuerpo originales "
                "y aprobación humana específica. Nunca reintentar automáticamente.")
    if coincidencia in ("incierta", "diferente"):
        aviso = "Conflicto de contenido. " if coincidencia == "diferente" else ""
        return aviso + ("Resultado indeterminado. Conservar evidencia privada, comprobar CUFE y estado "
                "ante la DIAN por vía autorizada y escalar a Factus sin borrar ni reemitir.")
    if estado == 409 and coincidencia == "error de datos confirmado":
        return ("Revisar la causa y preparar la corrección de la pendiente propia. "
                "Proponer eliminar solo esa no validada con aprobación humana. "
                "Verificar la baja y pedir otra aprobación para emitir el borrador corregido.")
    if coincidencia == "otra empresa":
        return "Detener y aislar la sesión. Verificar empresa y ambiente antes de consultar."
    if coincidencia == "sin titularidad":
        return "Titularidad sin acreditar. Detener sin abrir detalles ni divulgar datos."
    if estado == 409 and coincidencia == "ajena":
        return "Pendiente ajena. Escalar sin abrir, borrar ni reenviar documentos."
    if estado == 409 and coincidencia == "ausente":
        return "409 sin coincidencia propia ni causa confirmada. Escalar sin consultar datos ajenos ni reenviar."
    if estado in RESPUESTA_DUDOSA and coincidencia == "ausente" and habilitado is True:
        return ("Simulación con consulta concluyente sin registro. Revisar autorización humana vigente "
                "y específica. Solo si la integración lo permite, sin conflicto, indicios de duplicado "
                "ni reserva bloqueante, evaluar como máximo un reintento con la misma referencia "
                "y los mismos bytes. No enviar automáticamente.")
    return "Resultado indeterminado. Detener sin reenviar."


def identificadores_del_ejemplo(previa):
    """Comprueba los marcadores de la simulación, sin validar documentos reales."""
    return previa.get("number") == "DEMO-FV17" and previa.get("cufe") == "MARCADOR-SINTETICO"


def comparar(reserva, previa, *, titularidad, empresa, ambiente):
    if not empresa or not ambiente or (empresa, ambiente) != (reserva.get("empresa"), reserva.get("ambiente")):
        return "otra empresa"
    if titularidad is not True:
        return "sin titularidad"
    if not reserva.get("reference_code") or previa.get("reference_code") != reserva["reference_code"]:
        return "incierta"
    detalle = {k: v for k, v in previa.items() if k not in {"is_validated", "number", "cufe", "errors"}}
    if detalle != reserva:
        return "diferente"
    # Solo se interpretan los formatos sintéticos del ejercicio.
    errores = previa.get("errors", {})
    if not isinstance(errores, dict):
        return "incierta"
    if previa.get("is_validated") is False and ("number" in previa or "cufe" in previa):
        return "incierta"
    rechazo = False
    for texto in errores.values():
        if not isinstance(texto, str):
            return "incierta"
        regla = re.fullmatch(r"Regla: [A-Z0-9]+, (Rechazo|Notificación)(?:: (.+))?", texto, re.I)
        if not regla:
            return "incierta"
        # Lista cerrada de ejemplos. Ningún otro texto autoriza inferir una causa.
        motivo = (regla[2] or "").casefold()
        if regla[1].casefold() == "rechazo":
            if motivo != "dato sintético inválido":
                return "incierta"
            rechazo = True
        elif motivo not in ("", "aviso informativo", "sin rechazo"):
            return "incierta"
    if previa.get("is_validated") is False:
        return "error de datos confirmado" if rechazo else "pendiente propia"
    if rechazo:
        return "incierta"
    if previa.get("is_validated") is True and identificadores_del_ejemplo(previa):
        return "validada idéntica"
    return "incierta"


CASOS = {
    **{str(estado): ("ausente", "incierta", "identica", "conflicto", "pendiente", "procesada")
       for estado in RESPUESTA_DUDOSA},
    "409": ("identica", "conflicto", "pendiente", "ausente", "ajena", "incierta",
            "otra-rechazada", "procesada", "notificacion", "otra-empresa", "sin-titularidad"),
    "403": ("sin-permiso",),
    "402": ("sin-habilitacion",),
    "200": ("identica",),
}


def simular(estado, caso):
    codigo = estado if estado == "timeout" else int(estado)
    evidencia = caso
    if caso in ("identica", "conflicto", "pendiente", "otra-rechazada", "procesada", "notificacion",
                "otra-empresa", "sin-titularidad"):
        ruta = Path(__file__).resolve().parents[1] / "references" / "conciliacion.json"
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        reserva, previa = datos["reserva"], datos["previa"]
        if caso == "conflicto":
            previa["linea"]["code_reference"] = "DEMO-B"
        elif caso in ("pendiente", "otra-rechazada", "procesada", "notificacion", "sin-titularidad"):
            if not identificadores_del_ejemplo(previa):
                return f"{estado} {caso} | {diagnosticar(codigo, 'incierta')}"
            previa["is_validated"] = False
            previa.pop("number")
            previa.pop("cufe")
            if caso == "notificacion":
                previa["errors"] = {"DEMO1": "Regla: DEMO1, Notificación: aviso informativo"}
            elif caso == "procesada":
                previa["errors"] = {
                    "DEMO2": "Regla: DEMO2, Rechazo: dato sintético inválido",
                    "DEMO3": "Regla: DEMO3, Rechazo: Documento procesado anteriormente.",
                }
            elif caso in ("otra-rechazada", "sin-titularidad"):
                # La referencia inicial está ausente. La candidata tiene su propia reserva.
                reserva = dict(reserva, reference_code="DEMO-V-16")
                previa["reference_code"] = "DEMO-V-16"
                previa["errors"] = {"DEMO2": "Regla: DEMO2, Rechazo: dato sintético inválido"}
        evidencia = comparar(reserva, previa, titularidad=caso != "sin-titularidad",
                             empresa="OTRA" if caso == "otra-empresa" else "DEMO", ambiente="sandbox")
    # Solo este escenario presupone servicio habilitado. No concede autorización.
    habilitado = True if codigo in RESPUESTA_DUDOSA and caso == "ausente" else None
    decision = diagnosticar(codigo, evidencia, habilitado)
    if caso == "otra-rechazada" and evidencia == "error de datos confirmado":
        decision = ("Simulación: DEMO-V-17 no aparece. Se presupone que el titular acreditó "
                    "la reserva propia de DEMO-V-16, su rechazo definitivo y su estado sin validar, "
                    "y descartó procesamiento previo. Corregir solo DEMO-V-16. "
                    f"{decision} Conciliar DEMO-V-17 por separado.")
    return f"{estado} {caso} | {decision}"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, epilog="Sin argumentos muestra todos los casos.")
    parser.add_argument("estado", nargs="?", choices=CASOS)
    parser.add_argument("caso", nargs="?", help=" / ".join(f"{s}: {', '.join(c)}" for s, c in CASOS.items()))
    args = parser.parse_args()
    if args.estado and args.caso not in CASOS[args.estado]:
        parser.error("Para ese estado elige " + ", ".join(CASOS[args.estado]))
    try:
        if args.estado:
            print(simular(args.estado, args.caso))
        else:
            for estado, casos in CASOS.items():
                for caso in casos:
                    print(simular(estado, caso))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        parser.error("Evidencia sintética ilegible. Detener sin reenviar.")
