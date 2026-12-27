"""Planifica un lote CUFE en memoria. No envía solicitudes ni escribe documentos."""
from collections import Counter
import re


def plan(scope, rows, verified):
    """scope es el par (ambiente, empresa). verified contiene claves ya comprobadas."""
    seen = set()
    requests = []
    counts = Counter()
    for row_scope, raw in rows:
        if row_scope != scope:
            counts["otra_empresa_o_ambiente"] += 1
            continue
        if not isinstance(raw, str) or not re.fullmatch(r"[a-fA-F0-9]{96}", raw):
            counts["inválidos"] += 1
            continue
        key = (scope, raw.lower())
        if key in seen:
            counts["duplicados"] += 1
            continue
        seen.add(key)
        if key in verified:
            counts["verificados"] += 1
            continue
        requests.append(f"/v2/documents/{key[1]}/download-xml")
        counts["pendientes"] += 1
    return requests, dict(counts)


if __name__ == "__main__":
    company = ("sandbox", "Alfa")
    rows = [(company, letter * 96) for letter in ("a", "A", "b")]
    _, counts = plan(company, rows, {(company, "b" * 96)})
    print(counts)
