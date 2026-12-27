"""Check direct Cargo dependencies, including optional, build, dev and target edges."""
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1] / "examples/rust"
MEMBERS = {"factus-demo"}


def packages(root):
    # Cargo expands workspace inheritance and exposes the package name separately
    # from its local rename. No resolution, downloads or compilation are needed.
    return json.loads(subprocess.check_output([
        "cargo", "metadata", "--format-version", "1", "--no-deps", "--offline", "--locked",
        "--manifest-path", root / "Cargo.toml",
    ]))["packages"]


def violations(root, crates):
    if {crate["name"] for crate in crates} != MEMBERS:
        yield "Unexpected workspace membership. Review scripts/check_boundaries.py."
        return
    for crate in crates:
        owner = crate["name"]
        if Path(crate["manifest_path"]).parent.resolve() != root.resolve():
            yield f"Unexpected manifest location for {owner}"
        for dep in crate["dependencies"]:
            name = dep["name"]
            path = dep.get("path")
            if path or name.lower().replace("_", "-").startswith(("factus", "ia-os", "pro-")):
                yield f"Forbidden dependency: {owner} -> {name}"


if __name__ == "__main__":
    errors = list(violations(ROOT, packages(ROOT)))
    if errors:
        raise SystemExit("\n".join(errors))
    print("Cargo boundaries passed.")
