"""Revisa una venta sintética estándar en COP. Sin red ni emisión."""
import argparse
from datetime import date, timedelta
from decimal import Decimal, localcontext
import json
from pathlib import Path
import re
import sys

EJEMPLO = Path(__file__).resolve().parents[1] / "references" / "venta.json"


def objeto(pares):
    if len(dict(pares)) != len(pares):
        raise ValueError("Clave JSON duplicada")
    return dict(pares)


def campos(valor, ruta, claves):
    if not isinstance(valor, dict):
        raise ValueError(f"{ruta}: se esperaba un objeto")
    esperados = set(claves.split())
    errores = []
    if faltan := esperados - valor.keys():
        errores.append("faltan " + ", ".join(sorted(faltan)))
    if sobran := valor.keys() - esperados:
        nombres = [nombre if re.fullmatch(r"[a-zA-Z_][a-zA-Z_0-9]{0,63}", nombre)
                   else "(nombre omitido)" for nombre in sorted(sobran)]
        errores.append("sobran campos fuera del ejemplo: " + ", ".join(nombres))
    if errores:
        raise ValueError(f"{ruta}: " + ". ".join(errores))


def unico(lista, ruta):
    if not isinstance(lista, list) or len(lista) != 1:
        raise ValueError(f"{ruta}: se espera exactamente un elemento")
    return lista[0]


def decimal(valor, ruta):
    if not isinstance(valor, str) or not re.fullmatch(r"[0-9]{1,16}(?:\.[0-9]{1,2})?", valor):
        raise ValueError(f"{ruta}: se espera texto decimal con hasta dos decimales")
    return Decimal(valor)


def validar(venta, fecha_base=None):
    campos(venta, "venta", "reference_code document operation_type send_email customer items payment_details")
    ref = venta["reference_code"]
    if not isinstance(ref, str) or not re.fullmatch(r"DEMO-[A-Z0-9-]+", ref):
        raise ValueError("reference_code: usa una referencia sintética DEMO-")
    if (venta["document"], venta["operation_type"]) != ("01", "10") or venta["send_email"] is not False:
        raise ValueError("Se espera factura estándar 01/10 con send_email desactivado")
    consumidor = {
        "identification_document_code": "13", "identification": "22222222222",
        "legal_organization_code": "2", "names": "Consumidor Final",
    }
    campos(venta["customer"], "customer", " ".join(consumidor))
    if venta["customer"] != consumidor:
        raise ValueError("customer: usa el consumidor final del ejemplo")
    item = unico(venta["items"], "items")
    campos(item, "items", "code_reference name quantity price discount_rate unit_measure_code standard_code taxes")
    for clave in ("code_reference", "name"):
        if not isinstance(item[clave], str) or not item[clave].strip():
            raise ValueError(f"items.{clave}: falta texto")
    if (item["unit_measure_code"], item["standard_code"]) != ("94", "999"):
        raise ValueError("Se espera unidad 94 y estándar 999")
    if decimal(item["discount_rate"], "discount_rate") != 0:
        raise ValueError("Este ejercicio no admite descuentos")
    impuesto = unico(item["taxes"], "taxes")
    campos(impuesto, "taxes", "code rate")
    tasa = decimal(impuesto["rate"], "taxes.rate")
    if impuesto["code"] != "01" or tasa != 19:
        raise ValueError("taxes: el ejercicio supone IVA 01 del 19 %")
    pago = unico(venta["payment_details"], "payment_details")
    claves = "payment_form payment_method_code amount"
    plazo = ""
    if fecha_base is None:
        campos(pago, "payment_details", claves)
        if (pago["payment_form"], pago["payment_method_code"]) != ("1", "10"):
            raise ValueError("Se espera contado en efectivo")
    else:
        campos(pago, "payment_details", claves + " due_date")
        if (pago["payment_form"], pago["payment_method_code"]) != ("2", "47"):
            raise ValueError("El ejercicio a crédito requiere forma 2 y transferencia 47")
        try:
            inicio = date.fromisoformat(fecha_base)
            if inicio.isoformat() != fecha_base:
                raise ValueError
            vence = (inicio + timedelta(days=30)).isoformat()
        except (ValueError, OverflowError):
            raise ValueError("Usa una fecha base válida YYYY-MM-DD que admita 30 días más") from None
        if pago["due_date"] != vence:
            raise ValueError(f"payment_details.due_date: se esperaba {vence}")
        plazo = f" | vence {vence} | sin correo"
    with localcontext() as contexto:
        contexto.prec = 48
        precio = decimal(item["price"], "items.price")
        if precio != 8000:
            raise ValueError("items.price: el ejercicio fija 8000.00 COP netos por unidad. "
                             "9520.00 ya incluye IVA en este caso. Revisa el precio antes de cambiar el pago.")
        base = decimal(item["quantity"], "quantity") * precio
        iva = base * tasa / 100
        if base <= 0 or any(n != n.quantize(Decimal("0.01")) for n in (base, iva)):
            raise ValueError("Base o IVA no positivo o con fracciones de centavo")
        total = base + iva
        if decimal(pago["amount"], "payment_details.amount") != total:
            raise ValueError(f"payment_details.amount: se esperaba {total:.2f} COP")
        return f"Borrador local COP | base {base:.2f} | IVA {iva:.2f} | total {total:.2f}{plazo} | sin emitir"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archivo", nargs="?", type=Path)
    parser.add_argument("--credito-desde", metavar="YYYY-MM-DD", help="Crédito a 30 días calendario")
    args = parser.parse_args()
    archivo = args.archivo or (EJEMPLO.with_name("venta-credito.json") if args.credito_desde is not None else EJEMPLO)
    try:
        venta = json.loads(archivo.read_text(encoding="utf-8-sig"), object_pairs_hook=objeto)
        print(validar(venta, args.credito_desde))
    except RecursionError:
        parser.error("JSON con anidamiento excesivo")
    except (OSError, UnicodeError, json.JSONDecodeError):
        parser.error("No se pudo leer un JSON local en UTF-8")
    except ValueError as error:
        parser.error(str(error))
