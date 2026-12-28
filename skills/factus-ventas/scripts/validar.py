"""Revisa una venta sintética estándar en COP. Sin red ni emisión."""
import argparse
from decimal import Decimal, localcontext
import json
from pathlib import Path
import re

EJEMPLO = Path(__file__).resolve().parents[1] / "references" / "venta.json"


def objeto(pares):
    if len(dict(pares)) != len(pares):
        raise ValueError("Clave JSON duplicada")
    return dict(pares)


def campos(valor, ruta, claves):
    if not isinstance(valor, dict) or set(valor) != set(claves.split()):
        raise ValueError(f"{ruta}: faltan campos o hay conceptos fuera del ejemplo")


def unico(lista, ruta):
    if not isinstance(lista, list) or len(lista) != 1:
        raise ValueError(f"{ruta}: se espera exactamente un elemento")
    return lista[0]


def decimal(valor, ruta):
    if not isinstance(valor, str) or not re.fullmatch(r"[0-9]{1,16}(?:\.[0-9]{1,2})?", valor):
        raise ValueError(f"{ruta}: se espera texto decimal con hasta dos decimales")
    return Decimal(valor)


def validar(venta):
    campos(venta, "venta", "reference_code document operation_type send_email customer items payment_details")
    ref = venta["reference_code"]
    if not isinstance(ref, str) or not re.fullmatch(r"DEMO-[A-Z0-9-]+", ref):
        raise ValueError("reference_code: usa una referencia sintética DEMO-")
    if (venta["document"], venta["operation_type"]) != ("01", "10") or venta["send_email"] is not False:
        raise ValueError("Se espera factura estándar 01/10 con send_email desactivado")
    if venta["customer"] != {
        "identification_document_code": "13", "identification": "22222222222",
        "legal_organization_code": "2", "names": "Consumidor Final",
    }:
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
    campos(pago, "payment_details", "payment_form payment_method_code amount")
    if (pago["payment_form"], pago["payment_method_code"]) != ("1", "10"):
        raise ValueError("Se espera contado en efectivo")
    with localcontext() as contexto:
        contexto.prec = 48
        base = decimal(item["quantity"], "quantity") * decimal(item["price"], "price")
        iva = base * tasa / 100
        if base <= 0 or any(n != n.quantize(Decimal("0.01")) for n in (base, iva)):
            raise ValueError("Base o IVA no positivo o con fracciones de centavo")
        total = base + iva
        if decimal(pago["amount"], "payment_details.amount") != total:
            raise ValueError(f"payment_details.amount: se esperaba {total:.2f} COP")
        return f"Borrador local COP | base {base:.2f} | IVA {iva:.2f} | total {total:.2f} | sin emitir"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archivo", nargs="?", type=Path, default=EJEMPLO)
    args = parser.parse_args()
    try:
        print(validar(json.loads(args.archivo.read_text(encoding="utf-8-sig"), object_pairs_hook=objeto)))
    except (OSError, UnicodeError, json.JSONDecodeError):
        parser.error("No se pudo leer un JSON local en UTF-8")
    except ValueError as error:
        parser.error(str(error))
