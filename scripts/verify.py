"""Pruebas locales de la colección, con Python 3.11+ y sin red."""
import json
import os
from decimal import Decimal
from pathlib import Path
import re
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from install import SOURCE, install

ROOT = SOURCE.parent


def read(path):
    return path.read_text(encoding="utf-8")


def amount(value):
    """Perfil monetario del ejemplo en COP. No redondea en silencio."""
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,16}(?:\.[0-9]{1,2})?", value):
        raise ValueError("Importe inválido")
    return Decimal(value)


class Collection(unittest.TestCase):
    def test_http_contracts(self):
        requests = {
            "acceso": "POST /oauth/token",
            "listados": "GET /v2/bills",
            "ventas": "POST /v2/bills/validate",
            "notas": "GET /v2/credit-notes",
            "diagnostico": "GET /v2/companies",
            "descargas": "GET /v2/documents/{trackId}/download-xml",
            "radian": "GET /v2/receptions/bills",
            "soporte": "GET /v2/adjustment-notes",
            "nomina": "GET /v2/payrolls/DEMO7/download-application-response",
            "rangos": "GET /v2/numbering-ranges",
            "pay": "POST /v1/collections",
        }
        for key, expected in requests.items():
            with self.subTest(module=key):
                doc = read(SOURCE / f"factus-{key}/SKILL.md")
                example, = re.findall(r"```http\n(.*?)\n```", doc, re.S)
                lines = example.splitlines()
                method, target, version = lines[0].split()
                self.assertEqual(version, "HTTP/1.1")
                self.assertEqual(f"{method} {urlsplit(target).path}", expected)
                prefix = "pay-" if key == "pay" else ""
                self.assertEqual(lines[1], f"Host: {prefix}api-sandbox.factus.com.co")
                self.assertIn("Accept: application/json", lines)
                if key == "acceso":
                    fields = re.findall('name="([a-z_]+)"', example)
                    self.assertCountEqual(fields, [
                        "grant_type", "client_id", "client_secret", "username", "password",
                    ])
                    self.assertNotIn("Authorization:", example)
                else:
                    self.assertIn("Authorization: Bearer <token>", lines)

    def test_pay(self):
        doc = read(SOURCE / "factus-pay/SKILL.md")
        request = re.search(r"POST /v1/collections HTTP/1.1\nHost: pay-api-sandbox\.factus\.com\.co\n.*?\n\n(\{.*?\})\n", doc, re.S)
        self.assertIsNotNone(request)
        payload = json.loads(request[1])
        self.assertEqual(payload["reference_code"], "DEMO-P-17")
        for field, value in (("expiration", 1200), ("amount", 19040)):
            self.assertIs(type(payload[field]), int)
            self.assertEqual(payload[field], value)

    def test_resume(self):
        plan = runpy.run_path(str(SOURCE / "factus-descargas/scripts/plan.py"))["plan"]
        scope = ("sandbox", "Alfa")
        other = ("sandbox", "Beta")
        rows = [(scope, value) for value in ("a"*96, "A"*96, "b"*96, "../", "")]
        rows.extend([(other, "c"*96), (("prod", "Alfa"), "c"*96)])
        verified = {(scope, "b"*96), (other, "a"*96)}
        routes, counts = plan(scope, rows, verified)
        self.assertEqual(routes, [f"/v2/documents/{'a'*96}/download-xml"])
        self.assertEqual(counts, {"duplicados": 1, "inválidos": 2, "verificados": 1,
                                  "pendientes": 1, "otra_empresa_o_ambiente": 2})
        verified.add((scope, "a"*96))
        self.assertEqual(plan(scope, rows, verified)[0], [])

    def test_invoice_draft_instructions(self):
        doc = read(SOURCE / "factus-ventas/SKILL.md")
        instructions = doc.split("```http", 1)[0]
        self.assertRegex(instructions, r"(?i)borrador[^\n]*`payment_details\[\]\.amount`")
        self.assertIn("aprobación humana", instructions)
        for phrase in ("booleano JSON explícito", "send_email=false", "send_email=true",
                       "Aprobar la emisión no autoriza el correo inicial",
                       "titular autoriza expresamente y por separado", "destinatario verificado"):
            self.assertIn(phrase, instructions)
        skill = SOURCE / "factus-ventas"
        validate = runpy.run_path(str(skill / "scripts/validar.py"))["validar"]
        for name, start in (("venta", None), ("venta-credito", "2026-12-27")):
            invoice = json.loads(read(skill / f"references/{name}.json"))
            self.assertIs(invoice.pop("send_email"), False)
            for override in [{}, *({"send_email": v} for v in (True, 0, None, "false", [], {}))]:
                with self.subTest(name=name, override=override), self.assertRaisesRegex(ValueError, "send_email"):
                    validate(invoice | override, start)

    def test_credit_note_with_reference(self):
        skill = SOURCE / "factus-notas"
        doc = read(skill / "SKILL.md")
        example = "references/credito-con-referencia.json"
        note = json.loads(read(skill / example))
        self.assertIn(f"]({example})", doc)
        self.assertEqual(note["customization_id"], "20")
        self.assertEqual(note["correction_concept_code"], "1")
        self.assertEqual(note["bill_number"], "FV7")
        self.assertNotIn("billing_period", note)
        self.assertEqual(note["reference_code"], "DEMO-NC-7")
        query = re.search(r"GET /v2/credit-notes\?(\S+) HTTP/1.1", doc)
        self.assertIsNotNone(query)
        self.assertEqual(parse_qs(query[1], strict_parsing=True),
                         {"filter[reference_code]": [note["reference_code"]]})
        customer = note["customer"]
        self.assertEqual(customer["identification_document_code"], "13")
        self.assertEqual(customer["identification"], "22222222222")
        self.assertEqual(customer["legal_organization_code"], "2")
        self.assertEqual(customer["names"], "Consumidor Final")
        item, = note["items"]
        tax, = item["taxes"]
        payment, = note["payment_details"]
        for key in ("code_reference", "name", "note"):
            self.assertIsInstance(item[key], str)
            self.assertTrue(item[key].strip())
        self.assertEqual(item["unit_measure_code"], "94")
        self.assertEqual(item["standard_code"], "999")
        self.assertEqual(amount(item["quantity"]), 1)
        self.assertEqual(amount(item["discount_rate"]), 0)
        self.assertNotIn("discount_amount", item)
        self.assertEqual(tax["code"], "01")
        base = amount(item["quantity"]) * amount(item["price"])
        vat = base * amount(tax["rate"]) / 100
        self.assertEqual((base, vat, base + vat), (3000, 570, 3570))
        self.assertEqual(payment["payment_form"], "1")
        self.assertEqual(payment["payment_method_code"], "10")
        self.assertEqual(amount(payment["amount"]), base + vat)

    def test_invoice(self):
        invoice = json.loads(read(SOURCE / "factus-ventas/references/venta.json"))
        self.assertIs(invoice["send_email"], False)
        self.assertEqual(invoice["reference_code"], "DEMO-V-17")
        item, = invoice["items"]
        tax, = item["taxes"]
        payment, = invoice["payment_details"]
        self.assertEqual(tax["code"], "01")
        self.assertEqual(amount(item["discount_rate"]), 0)
        base = amount(item["quantity"]) * amount(item["price"])
        self.assertEqual(base, 16000)
        total = base + base * amount(tax["rate"]) / 100
        self.assertEqual(total, 19040)
        self.assertEqual(amount(payment["amount"]), total)
        for invalid in ("", "1e2", "NaN", "2.001", "1,00", "-4", " 3", "1.", 3.1):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                amount(invalid)

    def test_credit_sale(self):
        skill = SOURCE / "factus-ventas"
        script = skill / "scripts/validar.py"
        validate = runpy.run_path(str(script))["validar"]
        invoice = json.loads(read(skill / "references/venta-credito.json"))
        cash = json.loads(read(skill / "references/venta.json"))
        self.assertEqual(invoice["reference_code"], "DEMO-CREDITO-30")
        self.assertEqual(invoice, cash | {"reference_code": "DEMO-CREDITO-30", "payment_details": [{
            "payment_form": "2", "payment_method_code": "47", "amount": "19040.00", "due_date": "2027-01-26",
        }]})
        result = subprocess.run([sys.executable, "-I", "-B", script, "--credito-desde", "2026-12-27"],
                                capture_output=True, text=True, encoding="utf-8", timeout=10, check=True)
        self.assertEqual(result.stdout.strip(), "Borrador local COP | base 16000.00 | IVA 3040.00 | "
                         "total 19040.00 | vence 2027-01-26 | sin correo | sin emitir")
        for start in (None, "2026-12-26", "20261227", "2026-02-29", "9999-12-31"):
            with self.subTest(start=start), self.assertRaises(ValueError):
                validate(invoice, start)
        payment, = invoice["payment_details"]
        for bad in (payment | {"due_date": "2027-01-25"}, payment | {"payment_form": 2},
                    payment | {"payment_method_code": "10"}, payment | {"amount": "19039.99"},
                    {key: value for key, value in payment.items() if key != "due_date"}):
            with self.subTest(payment=bad), self.assertRaises(ValueError):
                validate(invoice | {"payment_details": [bad]}, "2026-12-27")
        with self.assertRaises(ValueError):
            validate(invoice | {"send_email": True}, "2026-12-27")
        leap = invoice | {"payment_details": [payment | {"due_date": "2028-02-29"}]}
        self.assertIn("vence 2028-02-29", validate(leap, "2028-01-30"))

    def test_first_use_guidance(self):
        guide = read(ROOT / "README.md")
        for term in ("git clone", "resolve(strict=True)", "/skills", "/factus-notas", "cd ../tienda"):
            self.assertIn(term, guide)
        for name in ("ventas", "diagnostico"):
            doc = read(SOURCE / f"factus-{name}/SKILL.md")
            for term in ("2026-12-27", "2027-01-26", "payment_form", "payment_method_code", "due_date",
                         "Un «sí» por chat no acredita", "canal privado", "aprobación administrativa"):
                self.assertIn(term, doc)
        self.assertIn("factus-diagnostico", read(SOURCE / "factus-soporte/SKILL.md"))

    def test_installed_invoice_tools(self):
        with TemporaryDirectory(dir=ROOT) as temp:
            dest = Path(temp) / "proyecto de prueba" / ".agents" / "skills"
            install(dest, ["factus-ventas", "factus-diagnostico"])

            def execute(tool, *args):
                return subprocess.run(
                    [sys.executable, "-I", "-X", "utf8=0", dest / tool, *args],
                    cwd=temp, capture_output=True, text=True, encoding="utf-8", timeout=10,
                )

            tool = "factus-ventas/scripts/validar.py"
            result = execute(tool)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(),
                             "Borrador local COP | base 16000.00 | IVA 3040.00 | total 19040.00 | sin correo | sin emitir")
            self.assertIn(result.stdout.strip(), read(dest / "factus-ventas/SKILL.md"))
            copy = Path(temp) / "copia.json"
            example = read(dest / "factus-ventas/references/venta.json")
            for path, value, diagnostic in [
                (("payment_details", 0, "amount"), "19039.99", "19040.00"),
                (("items", 0, "price"), "9520.00", "8000.00 COP netos"),
                (("items", 0, "price"), "0.01", "items.price"),
                (("reference_code",), "TIENDA-1", "sintética DEMO-"),
                (("numbering_range_id",), 7, "numbering_range_id"),
                (("customer", "identification"), "222222222222", "customer"),
                (("items", 0, "price"), "8e3", "decimal"),
                (("items", 0, "taxes", 0, "rate"), "0.00", "IVA"),
                (("items", 0, "taxes", 0, "code"), "04", "IVA"),
                (("items", 0, "taxes"), [], "taxes"),
                (("send_email",), True, "send_email"),
                (("prepayment_details",), [], "fuera del ejemplo"),
                (("customer", "names"), "DATO-OCULTO", "customer"),
            ]:
                with self.subTest(path=path, value=value):
                    invoice = json.loads(example)
                    target = invoice
                    for key in path[:-1]:
                        target = target[key]
                    target[path[-1]] = value
                    copy.write_text(json.dumps(invoice), encoding="utf-8")
                    result = execute(tool, copy)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn(diagnostic, result.stderr)
                    self.assertNotIn("DATO-OCULTO", result.stderr)
                    self.assertNotIn("22657.60", result.stderr)
            invoice = json.loads(example)
            invoice["items"][0]["price"] = "9520.00"
            invoice["payment_details"][0]["amount"] = "22657.60"
            copy.write_text(json.dumps(invoice), encoding="utf-8-sig")
            result = execute(tool, copy)
            self.assertEqual(result.returncode, 2)
            self.assertIn("ya incluye IVA", result.stderr)
            self.assertNotIn("22657.60", result.stderr)
            for group, key in [
                ((), "document"), (("customer",), "names"), (("items", 0), "price"),
                (("items", 0, "taxes", 0), "rate"), (("payment_details", 0), "amount"),
            ]:
                with self.subTest(missing=key):
                    record = json.loads(example)
                    target = record
                    for part in group:
                        target = target[part]
                    target["extra"] = target.pop(key)
                    copy.write_text(json.dumps(record), encoding="utf-8")
                    result = execute(tool, copy)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("faltan " + key, result.stderr)
                    self.assertIn("sobran campos fuera del ejemplo: extra", result.stderr)
            copy.write_text("[" * 200000 + "]" * 200000, encoding="utf-8")
            result = execute(tool, copy)
            self.assertEqual(result.returncode, 2)
            self.assertIn("anidamiento excesivo", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            copy.write_text('{"document":"01","document":"01"}', encoding="utf-8")
            self.assertIn("duplicada", execute(tool, copy).stderr)
            invoice = json.loads(example)
            invoice["items"][0]["quantity"] = "1"
            invoice["payment_details"][0]["amount"] = "9520.00"
            copy.write_text(json.dumps(invoice), encoding="utf-8")
            self.assertIn("total 9520.00", execute(tool, copy).stdout)
            simulator = "factus-diagnostico/scripts/conciliar.py"
            cases = execute(simulator)
            self.assertEqual(cases.returncode, 0, cases.stderr)
            decisions = dict(line.split(" | ", 1) for line in cases.stdout.splitlines())
            self.assertEqual(len(decisions), 32)
            diagnosis = read(dest / "factus-diagnostico/SKILL.md")
            for status in ("timeout", "500", "503"):
                for case, expected in [
                    ("ausente", "consulta concluyente sin registro"),
                    ("incierta", "indeterminado"),
                    ("identica", "sin repetir la emisión"),
                    ("conflicto", "Conflicto de contenido"),
                    ("pendiente", "Esperar y reconsultar"),
                    ("procesada", "sin borrar ni reemitir"),
                ]:
                    with self.subTest(status=status, case=case):
                        decision = decisions[f"{status} {case}"]
                        self.assertIn(expected, decision)
                        self.assertNotIn("Proponer eliminar", decision)
                        if case == "ausente":
                            for condition in ("autorización humana vigente", "integración lo permite",
                                              "reserva bloqueante", "máximo un reintento",
                                              "misma referencia y los mismos bytes", "No enviar automáticamente"):
                                self.assertIn(condition, decision)
                self.assertEqual(execute(simulator, status, "otra-rechazada").returncode, 2)
            for status, case in (("timeout", "ausente"), ("500", "incierta"), ("503", "identica")):
                self.assertIn(f"python scripts/conciliar.py {status} {case}", diagnosis)
                single = execute(simulator, status, case)
                self.assertEqual(single.returncode, 0, single.stderr)
                key = f"{status} {case}"
                self.assertEqual(single.stdout.strip(), f"{key} | {decisions[key]}")
            for status, case, expected in [
                ("409", "identica", "sin repetir la emisión"),
                ("409", "conflicto", "Conflicto de contenido"),
                ("409", "pendiente", "sin borrar ni reenviar"),
                ("409", "ausente", "sin coincidencia propia"),
                ("409", "ajena", "sin abrir, borrar ni reenviar"),
                ("409", "incierta", "indeterminado"),
                ("409", "otra-rechazada", "otra aprobación"),
                ("409", "procesada", "sin borrar ni reemitir"),
                ("409", "notificacion", "Esperar y reconsultar"),
                ("409", "otra-empresa", "aislar la sesión"),
                ("409", "sin-titularidad", "sin abrir detalles"),
                ("403", "sin-permiso", "permisos"),
                ("402", "sin-habilitacion", "suscripción"),
            ]:
                with self.subTest(case=case):
                    result = execute(simulator, status, case)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(len(result.stdout.splitlines()), 1)
                    self.assertTrue(result.stdout.startswith(f"{status} {case} | "))
                    self.assertIn(expected, result.stdout)
                    self.assertNotIn("Regla:", result.stdout)
                    if case == "otra-rechazada":
                        for part in ("DEMO-V-17 no aparece", "Se presupone que el titular",
                                     "reserva propia", "rechazo definitivo", "sin validar",
                                     "Corregir solo DEMO-V-16", "Conciliar DEMO-V-17 por separado"):
                            self.assertIn(part, result.stdout)
                    else:
                        self.assertNotIn("DEMO-", result.stdout)
                        self.assertNotIn("Proponer eliminar", result.stdout)
            self.assertIn("identica", execute(simulator, "--help").stdout)
            for args in [("409",), ("409", "otro"), ("403", "identica"), ("409", "ajena", "extra")]:
                self.assertEqual(execute(simulator, *args).returncode, 2)
            evidence = dest / "factus-diagnostico/references/conciliacion.json"
            records = json.loads(read(evidence))
            for field, value in (("number", True), ("cufe", " "), ("number", []), ("cufe", False)):
                invalid = records | {"previa": records["previa"] | {field: value}}
                evidence.write_text(json.dumps(invalid), encoding="utf-8")
                for case in ("identica", "otra-rechazada"):
                    with self.subTest(field=field, value=value, case=case):
                        result = execute(simulator, "409", case)
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertIn("indeterminado", result.stdout)
                        self.assertNotIn("Recuperar", result.stdout)
                        self.assertNotIn("Proponer eliminar", result.stdout)
            del records["previa"]["cufe"]
            evidence.write_text(json.dumps(records), encoding="utf-8")
            self.assertIn("indeterminado", execute(simulator, "409", "identica").stdout)

    def test_invoice_reconciliation(self):
        diagnose = runpy.run_path(str(SOURCE / "factus-diagnostico/scripts/conciliar.py"))["diagnosticar"]
        for evidence, expected in [
            ((200, "validada idéntica"), "Recuperar"),
            ((409, "pendiente propia"), "sin borrar ni reenviar"),
            ((409, "ausente", True), "sin consultar datos ajenos ni reenviar"),
            ((409, "incierta"), "indeterminado"),
            ((200, "diferente"), "indeterminado"),
            ((402, "ausente"), "suscripción"),
            ((403, "ausente"), "permisos"),
        ]:
            with self.subTest(evidence=evidence):
                self.assertIn(expected, diagnose(*evidence))
        for status in ("timeout", 500, 503):
            self.assertIn("Revisar autorización", diagnose(status, "ausente", True))
            for enabled in (False, None, 1):
                with self.subTest(status=status, enabled=enabled):
                    self.assertIn("Detener", diagnose(status, "ausente", enabled))

    def test_pending_invoice_evidence(self):
        skill = SOURCE / "factus-diagnostico"
        compare = runpy.run_path(str(skill / "scripts/conciliar.py"))["comparar"]
        data = json.loads(read(skill / "references/conciliacion.json"))
        reserved, previous = data["reserva"], data["previa"]
        scope = dict(titularidad=True, empresa="DEMO", ambiente="sandbox")
        notice = {"A": "Regla: A, Notificación: sin rechazo"}
        rejected = {"B": "Regla: B, Rechazo: dato sintético inválido"}
        for key in ("number", "cufe"):
            for value in (True, False, None, 0, 17, [], ["x"], {}, "", " ", "\t", "\u200b",
                          "false", "otro", previous[key] + " "):
                for source in (previous, dict(reserved, is_validated=False, errors=rejected)):
                    with self.subTest(key=key, value=value, validated=source["is_validated"]):
                        self.assertEqual(compare(reserved, source | {key: value}, **scope), "incierta")
        for validated, errors, expected in [
            (True, notice, "validada idéntica"),
            (True, rejected, "incierta"),
            (False, notice, "pendiente propia"),
            (False, {}, "pendiente propia"),
            (False, notice | rejected, "error de datos confirmado"),
            (False, {"B": "sin rechazo"}, "incierta"),
            (False, {"B": ["Rechazo"]}, "incierta"),
            ("false", rejected, "incierta"),
        ]:
            with self.subTest(validated=validated, errors=errors):
                record = dict(previous if validated else reserved, is_validated=validated, errors=errors)
                self.assertEqual(compare(reserved, record, **scope), expected)
        for change, expected in [
            (dict(empresa="OTRA"), "otra empresa"),
            (dict(ambiente="produccion"), "otra empresa"),
            (dict(titularidad=None), "sin titularidad"),
        ]:
            self.assertEqual(compare(reserved, None, **(scope | change)), expected)
        other = dict(reserved, reference_code="DEMO-V-16")
        candidate = dict(other, is_validated=False, errors=rejected)
        self.assertEqual(compare(reserved, candidate, **scope), "incierta")
        self.assertEqual(compare(other, candidate, **scope), "error de datos confirmado")

    def test_external_invoice_guidance(self):
        for skill, heading in [
            ("ventas", "### Pendiente creada fuera de la integración"),
            ("diagnostico", "### Ejemplo sintético de una pendiente externa"),
        ]:
            with self.subTest(skill=skill):
                guide = read(SOURCE / f"factus-{skill}/SKILL.md")
                self.assertIn(heading, guide)
                section = guide.split(heading, 1)[1].split("\n##", 1)[0]
                for term in ("titular autenticado", "constancia privada", "por el chat",
                             "soporte independiente", "emisor", "cliente", "número", "referencia",
                             "importe", "rechazo definitivo", "aceptación previa", "sin validar",
                             "aprobar por separado la eliminación exacta", "Reconsulta justo antes",
                             "reserva", "detente y concilia", "resultado por la misma referencia"):
                    self.assertIn(term, section)

        skill = SOURCE / "factus-diagnostico"
        compare = runpy.run_path(str(skill / "scripts/conciliar.py"))["comparar"]
        record = json.loads(read(skill / "references/conciliacion.json"))["reserva"]
        record["reference_code"] = "DEMO-EXT-8"
        candidate = dict(record, total_cop="19039.99", is_validated=False,
                         errors={"A": "Regla: A, Rechazo: dato sintético inválido"})
        scope = dict(empresa="DEMO", ambiente="sandbox")
        self.assertEqual(compare(record, candidate, titularidad=False, **scope), "sin titularidad")
        self.assertEqual(compare(record, candidate, titularidad=True, **scope), "diferente")

    def test_prior_processing_blocks_correction(self):
        skill = SOURCE / "factus-diagnostico"
        module = runpy.run_path(str(skill / "scripts/conciliar.py"))
        data = json.loads(read(skill / "references/conciliacion.json"))
        scope = dict(titularidad=True, empresa="DEMO", ambiente="sandbox")
        correction = {"A": "Regla: A, Rechazo: dato sintético inválido"}
        for text in [
            "Regla: 90, Rechazo: Documento procesado anteriormente.",
            "REGLA: DEMO, RECHAZO: YA PROCESADA", "Regla: B, Rechazo: Duplicado",
            "Regla: B, Rechazo: factura ya registrada", "Regla: B, Notificación: YA VALIDADO",
            "Regla: B, Rechazo: dato sintético inválido y documento duplicado",
            "Regla: B, Rechazo: ninguno", "Regla: B, Rechazo", "Regla: B, Rechazo: causa desconocida",
        ]:
            signal = {"B": text}
            for errors in (signal, signal | correction, correction | signal):
                for source in (data["reserva"], data["previa"]):
                    with self.subTest(text=text, order=list(errors), cufe="cufe" in source):
                        record = dict(source, is_validated=False, errors=errors)
                        result = module["comparar"](data["reserva"], record, **scope)
                        decision = module["diagnosticar"](409, result)
                        self.assertIn("CUFE y estado", decision)
                        self.assertIn("escalar a Factus sin borrar ni reemitir", decision)
                        self.assertNotIn("Proponer eliminar", decision)
                        self.assertNotIn(text, decision)
        decision = module["diagnosticar"](409, "pendiente propia")
        for part in ("demora confirmada", "misma referencia y cuerpo", "aprobación humana específica",
                     "máximo un reintento", "integración lo permite", "ninguna reserva lo bloquea",
                     "Nunca reintentar automáticamente"):
            self.assertIn(part, decision)

    def test_invoice_guidance(self):
        diagnosis = read(SOURCE / "factus-diagnostico/SKILL.md")
        for term in ("409", "factura pendiente", "rechazo"):
            self.assertIn(term, diagnosis.splitlines()[2])
        self.assertIn("factus-diagnostico", read(SOURCE / "factus-listados/SKILL.md"))
        self.assertIn("correo", diagnosis)
        sales = read(SOURCE / "factus-ventas/SKILL.md")
        self.assertIn("reenvío por correo", sales.splitlines()[2])
        delay = next(line for line in sales.splitlines() if "demora confirmada" in line).split("|")[2].strip()
        self.assertIn(delay, diagnosis)
        for term in ("reconsulta", "sin indicios de duplicado", "integración lo permite",
                     "ninguna reserva", "máximo un reintento", "misma referencia", "cuerpo idéntico",
                     "aprobación humana específica", "Nunca reintentes automáticamente"):
            self.assertIn(term, delay)
        for doc in (diagnosis, sales):
            for term in ("procesado anteriormente", "CUFE", "escala a Factus",
                         "GET /v2/bills?filter%5Breference_code%5D=",
                         "GET /v2/bills?filter%5Bstatus%5D=0",
                         "DELETE /v2/bills/destroy/reference/{reference_code}",
                         "POST /v2/bills/validate"):
                self.assertIn(term, doc)

    def test_provider_contract_guidance(self):
        for name in ("nomina", "rangos"):
            doc = read(SOURCE / f"factus-{name}/SKILL.md")
            for term in ("tipo JSON", "entero", "cadena", "numbering_range_id",
                         "/nomina/crear-y-validar/", "/nota-ajuste-nomina/crear-y-validar/"):
                self.assertIn(term, doc)
        payroll = read(SOURCE / "factus-nomina/SKILL.md")
        for term in ("403", "no demuestra falta de paquete", "GET /v2/subscriptions", "permisos de emisión"):
            self.assertIn(term, payroll)
        ranges = read(SOURCE / "factus-rangos/SKILL.md")
        for term in ("404", "no demuestra que falten rangos activos", "asociados al software",
                     "GET /v2/numbering-ranges/dian", "filter[is_active]=1"):
            self.assertIn(term, ranges)
        for name in ("ventas", "diagnostico"):
            doc = read(SOURCE / f"factus-{name}/SKILL.md")
            self.assertIn("no descarta validación previa ni autoriza una baja", doc)
            self.assertIn("validated_at", doc)
        support = read(SOURCE / "factus-soporte/SKILL.md")
        self.assertIn("Nunca pruebes versiones ejecutando borrados", support)

    def test_inventory(self):
        guide = read(ROOT / "README.md")
        groups = {p.stem for p in (ROOT / "evals").glob("*.json")}
        self.assertEqual(groups, {p.name for p in SOURCE.iterdir()})
        self.assertGreaterEqual(len(groups), 11)
        prompts = set()
        for name in sorted(groups):
            with self.subTest(skill=name):
                path = SOURCE / name / "SKILL.md"
                self.assertIn(path.relative_to(ROOT).as_posix(), guide)
                self.assertRegex(name, r"^factus-[a-z]+(?:-[a-z]+)*$")
                self.assertLessEqual(len(name), 64)
                doc = read(path)
                self.assertRegex(doc, rf"^---\nname: {name}\ndescription: [^:\n]{{30,1024}}\nlicense: MIT\n---\n")
                self.assertLess(len(doc.splitlines()), 500)
                self.assertIn("aprobación humana", doc)
                self.assertIn("```http\n", doc)
                self.assertIn("developers.factus.com.co/", doc)
                group = json.loads(read(ROOT / "evals" / f"{name}.json"))
                self.assertEqual(group["skill_name"], name)
                self.assertGreaterEqual(len(group["evals"]), 2)
                for index, case in enumerate(group["evals"], 1):
                    self.assertEqual(index, case["id"])
                    self.assertGreater(len(case["expected_output"]), 25)
                    self.assertGreater(len(case["prompt"]), 15)
                    self.assertNotIn(case["prompt"], prompts)
                    prompts.add(case["prompt"])
                    self.assertEqual(case["files"], [])
        self.assertGreaterEqual(len(prompts), 20)

    def test_links_and_json(self):
        for path in [ROOT / "README.md", *SOURCE.rglob("*.md")]:
            doc = read(path)
            for link in re.findall(r"\]\(([^)]+)\)", doc):
                url = urlsplit(link)
                if url.scheme:
                    self.assertEqual(url.scheme, "https", link)
                    self.assertTrue(url.hostname and not url.username, link)
                    if path.is_relative_to(SOURCE):
                        self.assertIn(url.hostname, {"developers.factus.com.co", "pay-developers.factus.com.co"})
                else:
                    dest = (path.parent / url.path).resolve()
                    base = SOURCE / path.relative_to(SOURCE).parts[0] if path.is_relative_to(SOURCE) else ROOT
                    self.assertTrue(dest.is_relative_to(base) and dest.exists(), link)
            for obj in re.findall(r"```json\n(.*?)\n```", doc, re.S):
                json.loads(obj)

    def test_install_unicode_destination(self):
        with TemporaryDirectory(dir=ROOT) as temp:
            dest = Path(temp) / "Tienda 東京" / ".claude" / "skills"
            foreign = dest / "otra-guia" / "SKILL.md"
            foreign.parent.mkdir(parents=True)
            foreign.write_bytes(b"local")

            def run(*names):
                return subprocess.run(
                    [sys.executable, "-B", "-s", ROOT / "scripts/install.py", dest, *names],
                    cwd=temp, capture_output=True, text=True, encoding="utf-8", timeout=10,
                    env={**os.environ, "PYTHONIOENCODING": "cp1252"},
                )

            self.assertEqual(run("factus-venta").returncode, 2)
            self.assertEqual(list(dest.iterdir()), [foreign.parent])
            result = run("--all")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(str(dest), result.stdout)
            collision = run("--all")
            self.assertEqual(collision.returncode, 2)
            self.assertIn("Destino ocupado", collision.stderr)
            self.assertIn(str(dest), collision.stderr)
            self.assertEqual(foreign.read_bytes(), b"local")
            for path in SOURCE.rglob("*"):
                if path.is_file():
                    self.assertEqual((dest / path.relative_to(SOURCE)).read_bytes(), path.read_bytes())

    def test_install_cli_first_use(self):
        guide = read(ROOT / "README.md")
        initial = {"factus-acceso", "factus-listados", "factus-notas"}
        extra = ["factus-ventas", "factus-diagnostico"]
        with TemporaryDirectory(dir=ROOT) as temp:
            def run(dest, *names, expected=0):
                result = subprocess.run(
                    [sys.executable, "-I", "-X", "utf8", ROOT / "scripts/install.py", dest, *names],
                    cwd=temp, capture_output=True, text=True, encoding="utf-8", timeout=10,
                )
                self.assertEqual(result.returncode, expected, result.stderr)

            for client in (".agents", ".claude"):
                self.assertIn(f"python scripts/install.py ../tienda/{client}/skills --all", guide)
                full = Path(temp) / "tienda" / client / "skills"
                full.mkdir(parents=True)
                run(full, "--all")
                self.assertEqual({p.name for p in full.iterdir()}, {p.name for p in SOURCE.glob("factus-*")})

            self.assertIn("python scripts/install.py ../tienda/.agents/skills " + " ".join(extra), guide)
            partial = Path(temp) / "tienda parcial" / ".agents" / "skills"
            run(partial, *sorted(initial))
            marker = partial / "factus-notas/SKILL.md"
            marker.write_text("edición local", encoding="utf-8")
            run(partial, "--all", expected=2)
            self.assertEqual({p.name for p in partial.iterdir()}, initial)
            run(partial, *extra)
            self.assertEqual({p.name for p in partial.iterdir()}, initial | set(extra))
            self.assertEqual(read(marker), "edición local")

    def test_install(self):
        names = sorted(p.name for p in SOURCE.iterdir())
        with TemporaryDirectory(dir=ROOT) as temp:
            dest = Path(temp) / "prueba con espacios"
            install(dest, names)
            for name in names:
                single = Path(temp) / f"copia-{name}"
                install(single, [name])
                self.assertEqual(list(single.iterdir()), [single / name])
                for path in (SOURCE / name).rglob("*"):
                    if path.is_file():
                        rel = path.relative_to(SOURCE)
                        self.assertEqual(path.read_bytes(), (single / rel).read_bytes())
                        self.assertEqual(path.read_bytes(), (dest / rel).read_bytes())
            marker = dest / names[-1] / "SKILL.md"
            marker.write_text("edición local", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                install(dest, [names[-1]])
            self.assertEqual(read(marker), "edición local")
            with self.assertRaises(ValueError):
                install(dest, ["../ajena"])
            with self.assertRaises(ValueError):
                install(SOURCE / names[0] / "otra", [names[0]])
            with patch("install.linked", side_effect=lambda p: p == dest):
                with self.assertRaises(ValueError):
                    install(dest / "subdirectorio", [names[0]])
            self.assertFalse((dest / "subdirectorio").exists())

    def test_payroll_range_page(self):
        doc = read(SOURCE / "factus-rangos/SKILL.md")
        query, = re.findall(r"`GET /v2/numbering-ranges/payrolls\?([^`]+)`", doc)
        self.assertEqual(parse_qs(query, keep_blank_values=True, strict_parsing=True), {
            "page": ["2"], "filter[is_enabled]": ["true"],
        })

    def test_sales_page_example(self):
        skill = SOURCE / "factus-listados"
        command = ("from scripts.diagnostico import diagnostico; "
                   "print(diagnostico(ok=True, solicitada=1, recibida=1, total=3, filas=3, procesadas=3))")
        self.assertIn(f'python -B -c "{command}"', read(skill / "SKILL.md"))
        result = subprocess.run([sys.executable, "-B", "-c", command], cwd=skill,
                                check=True, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.stdout.strip(), "con filas")

    def test_sales_page_diagnosis(self):
        diagnose = runpy.run_path(SOURCE / "factus-listados/scripts/diagnostico.py")["diagnostico"]
        empty = dict(ok=True, solicitada=1, recibida=1, total=0, filas=0, procesadas=0)
        cases = [
            ({}, "sin coincidencias para estos filtros"),
            (dict(total=1, filas=1, procesadas=1), "con filas"),
            (dict(solicitada=2, recibida=2, total=1), "revisar paginación"),
            (dict(total=1), "revisar paginación"),
            (dict(ok=False), "indeterminado"),
            (dict(total=1, filas=1), "indeterminado"),
            (dict(filas=None), "indeterminado"),
            (dict(total=None), "indeterminado"),
            (dict(recibida=2), "indeterminado"),
            (dict(total=False), "indeterminado"),
        ]
        for changes, expected in cases:
            with self.subTest(changes=changes):
                self.assertEqual(diagnose(**(empty | changes)), expected)

    def test_sales_query(self):
        doc = read(SOURCE / "factus-listados/SKILL.md")
        query = re.search(r"GET /v2/bills\?(\S+) HTTP/1.1", doc)
        self.assertIsNotNone(query)
        self.assertEqual(parse_qs(query[1], strict_parsing=True), {
            "page": ["1"], "filter[status]": ["1"], "filter[per_page]": ["10"],
            "filter[created_at][start_date]": ["2026-04-01"],
            "filter[created_at][end_date]": ["2026-04-30"],
        })


if __name__ == "__main__":
    unittest.main(verbosity=2)
