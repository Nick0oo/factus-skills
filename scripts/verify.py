"""Pruebas locales de la colección, con Python 3.11+ y sin red."""
import json
from decimal import Decimal
from pathlib import Path
import re
import runpy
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
