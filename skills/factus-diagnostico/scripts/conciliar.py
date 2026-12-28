"""Simula decisiones locales con evidencia sintética. Nunca envía solicitudes."""
import argparse
import json
from pathlib import Path
import re
import sys


def diagnosticar(estado, coincidencia, habilitado=None):
    if estado == 402 or estado == 403 or habilitado is False:
        return "Detener. Revisar suscripción y permisos con el administrador."
    if coincidencia == "validada idéntica":
        return "Recuperar el comprobante propio sin repetir la emisión."
    if coincidencia == "pendiente propia":
        return "Esperar y reconsultar la referencia propia sin borrar ni reenviar."
    if coincidencia == "rechazo propio":
        return ("Revisar la causa y preparar la corrección de la pendiente propia. "
                "Proponer eliminar solo esa no validada con aprobación humana. "
                "Verificar la baja y pedir otra aprobación para emitir el borrador corregido.")
    if coincidencia == "otra empresa":
        return "Detener y aislar la sesión. Verificar empresa y ambiente antes de consultar."
    if coincidencia == "sin titularidad":
        return "Titularidad sin acreditar. Detener sin abrir detalles ni divulgar datos."
    if coincidencia == "diferente":
        return "Conflicto de contenido. Resultado indeterminado. Detener sin reenviar."
    if estado == 409 and coincidencia == "ajena":
        return "Pendiente ajena. Escalar sin abrir, borrar ni reenviar documentos."
    if estado == 409 and coincidencia == "ausente":
        return "409 sin coincidencia propia ni causa confirmada. Escalar sin consultar datos ajenos ni reenviar."
    if estado == "timeout" and coincidencia == "ausente" and habilitado is True:
        return "Revisar autorización de reintento, referencia y cuerpo originales. No enviar."
    return "Resultado indeterminado. Detener sin reenviar."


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
    rechazo = False
    for texto in errores.values():
        if not isinstance(texto, str):
            return "incierta"
        regla = re.fullmatch(r"Regla: [A-Z0-9]+, (Rechazo|Notificación)(?:: .+)?", texto, re.I)
        if not regla:
            return "incierta"
        rechazo |= regla[1].lower() == "rechazo"
    if previa.get("is_validated") is False:
        return "rechazo propio" if rechazo else "pendiente propia"
    if rechazo:
        return "incierta"
    if previa.get("is_validated") is True and previa.get("number") and previa.get("cufe"):
        return "validada idéntica"
    return "incierta"


CASOS = {
    "409": ("identica", "conflicto", "pendiente", "ausente", "ajena", "incierta",
            "otra-rechazada", "notificacion", "otra-empresa", "sin-titularidad"),
    "403": ("sin-permiso",),
    "402": ("sin-habilitacion",),
    "200": ("identica",),
}


def simular(estado, caso):
    evidencia = caso
    if caso in ("identica", "conflicto", "pendiente", "otra-rechazada", "notificacion",
                "otra-empresa", "sin-titularidad"):
        ruta = Path(__file__).resolve().parents[1] / "references" / "conciliacion.json"
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        reserva, previa = datos["reserva"], datos["previa"]
        if caso == "conflicto":
            previa["linea"]["code_reference"] = "DEMO-B"
        elif caso in ("pendiente", "otra-rechazada", "notificacion", "sin-titularidad"):
            previa["is_validated"] = False
            previa.pop("number")
            previa.pop("cufe")
            if caso == "notificacion":
                previa["errors"] = {"DEMO1": "Regla: DEMO1, Notificación: aviso informativo"}
            elif caso in ("otra-rechazada", "sin-titularidad"):
                # La referencia inicial está ausente. La candidata tiene su propia reserva.
                reserva = dict(reserva, reference_code="DEMO-V-16")
                previa["reference_code"] = "DEMO-V-16"
                previa["errors"] = {"DEMO2": "Regla: DEMO2, Rechazo: dato sintético inválido"}
        evidencia = comparar(reserva, previa, titularidad=caso != "sin-titularidad",
                             empresa="OTRA" if caso == "otra-empresa" else "DEMO", ambiente="sandbox")
    return f"{estado} {caso} | {diagnosticar(int(estado), evidencia)}"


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
