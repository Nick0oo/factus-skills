"""Simula decisiones locales con evidencia sintética. Nunca envía solicitudes."""
import argparse
import json
from pathlib import Path
import sys


def diagnosticar(estado, coincidencia, habilitado=None):
    if estado == 402 or estado == 403 or habilitado is False:
        return "Detener. Revisar suscripción y permisos con el administrador."
    if coincidencia == "validada idéntica":
        return "Recuperar el comprobante propio sin repetir la emisión."
    if coincidencia == "pendiente propia":
        return "Bloquear la operación propia. Revisar su estado sin borrar ni reenviar."
    if coincidencia == "diferente":
        return "Conflicto de contenido. Resultado indeterminado. Detener sin reenviar."
    if estado == 409 and coincidencia == "ajena":
        return "Pendiente ajena. Escalar sin abrir, borrar ni reenviar documentos."
    if estado == 409 and coincidencia == "ausente":
        return "Bloqueo sin coincidencia propia. Escalar sin consultar datos ajenos ni reenviar."
    if estado == "timeout" and coincidencia == "ausente" and habilitado is True:
        return "Revisar autorización de reintento, referencia y cuerpo originales. No enviar."
    return "Resultado indeterminado. Detener sin reenviar."


def comparar(reserva, previa):
    if not reserva.get("reference_code") or previa.get("reference_code") != reserva["reference_code"]:
        return "incierta"
    detalle = {k: v for k, v in previa.items() if k not in {"is_validated", "number", "cufe"}}
    if detalle != reserva:
        return "diferente"
    if previa.get("is_validated") is False:
        return "pendiente propia"
    if previa.get("is_validated") is True and previa.get("number") and previa.get("cufe"):
        return "validada idéntica"
    return "incierta"


CASOS = {
    "409": ("identica", "conflicto", "pendiente", "ausente", "ajena", "incierta"),
    "403": ("sin-permiso",),
    "402": ("sin-habilitacion",),
    "200": ("identica",),
}


def simular(estado, caso):
    evidencia = caso
    if caso in ("identica", "conflicto", "pendiente"):
        ruta = Path(__file__).resolve().parents[1] / "references" / "conciliacion.json"
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        previa = datos["previa"]
        if caso == "conflicto":
            previa["linea"]["code_reference"] = "DEMO-B"
        elif caso == "pendiente":
            previa["is_validated"] = False
            previa.pop("number")
            previa.pop("cufe")
        evidencia = comparar(datos["reserva"], previa)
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
