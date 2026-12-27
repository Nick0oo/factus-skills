"""Run repository checks with Python 3.11+ and the Rust release pinned here."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "examples/rust/Cargo.toml"
LOCK = MANIFEST.with_name("Cargo.lock")
RUST = tomllib.loads((ROOT / "rust-toolchain.toml").read_text("utf-8"))["quality"]["rust"]
AUDIT = "0.23.0"
SENSITIVE = re.compile(
    r"factus\.txt|\.env(?:\..*)?|\.envrc|\.pgpass|credentials.*\.json|secrets\..*|"
    r".*\.(?:pem|key|p12|pfx|jks|db|sqlite3?)(?:-.*)?", re.I
)
CREDENTIAL = re.compile(
    rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|(?:gh[pousr]_|github_pat_)[\w]{20,}|"
    rb"(?:AKIA|ASIA)[A-Z0-9]{16}|(?:sk-|xox[baprs]-)[\w-]{20,}|"
    rb"(?i:\bbearer\s+[\w.~+/-]{20,}|(?:postgres(?:ql)?|https?)://[^/\s:]+:[^@\s/]+@|"
    rb"\b(?:\w+_)?(?:api_?key|client_secret|access_token|refresh_token|password|token)"
    rb"""["']?\s*[:=]\s*(?:["'][\w.+/=-]{12,}|[\w.+/=-]{12,}\s*(?:#.*)?$))"""
)


def run(*args):
    print("+", *args, flush=True)
    subprocess.run(args, check=True)


def candidate_files():
    if (ROOT / ".git").exists():
        names = subprocess.check_output(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
        )
        for name in names.split(b"\0"):
            if name:
                yield Path(os.fsdecode(name))
    else:
        # Rencode exports the candidate tree without Git metadata.
        for path in ROOT.rglob("*"):
            if path.is_symlink() or not path.is_dir():
                yield path.relative_to(ROOT)


def scan():
    findings = []
    for path in candidate_files():
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            findings.append(f"{path!s} (link)")
        elif (SENSITIVE.fullmatch(path.name) and path.name != ".env.example") or (
            "secrets" in path.parts or path.as_posix() == ".cargo/credentials"
        ):
            findings.append(f"{path!s} (sensitive filename)")
        elif path.exists():
            with path.open("rb") as source:
                for number, line in enumerate(source, 1):
                    if CREDENTIAL.search(line):
                        findings.append(f"{path!s} line {number}")
    if findings:
        raise SystemExit("Potential secrets or unsafe paths\n" + "\n".join(findings))
    print("Secret scan passed.", flush=True)


def check_rust():
    os.environ["RUSTUP_AUTO_INSTALL"] = "0"
    actual = subprocess.check_output(["rustc", "--version"], text=True).split()[1]
    if actual != RUST:
        raise SystemExit(f"Expected rustc {RUST}, found {actual}. Set RUSTUP_TOOLCHAIN={RUST}.")


def unit():
    run(sys.executable, "-B", "scripts/check_boundaries.py")
    run(sys.executable, "-B", "scripts/test_quality.py")


def quality():
    os.environ["CARGO_NET_OFFLINE"] = "true"
    run(sys.executable, "scripts/verify.py")
    manifest = ["--manifest-path", MANIFEST]
    locked = [*manifest, "--locked", "--offline", "--workspace", "--all-features"]
    strict = ["-D", "warnings", "-D", "clippy::all", "-D", "clippy::pedantic", "-F", "unsafe_code"]
    run("cargo", "fmt", *manifest, "--all", "--check")
    run("cargo", "build", *locked)
    run("cargo", "clippy", *locked, "--no-deps", "--", *strict,
        "-F", "clippy::unwrap_used", "-F", "clippy::expect_used", "-F", "clippy::panic")
    run("cargo", "clippy", *locked, "--all-targets", "--no-deps", "--", *strict)
    run("cargo", "test", *locked)


def main():
    os.chdir(ROOT)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", nargs="?", default="quality",
                        choices=("quality", "unit", "secrets", "fetch", "audit", "rust-version", "audit-version"))
    task = parser.parse_args().task
    if task == "rust-version":
        return print(RUST)
    if task == "audit-version":
        return print(AUDIT)
    if task in ("quality", "secrets"):
        scan()
        if task == "secrets":
            return
    if not MANIFEST.is_file() or not LOCK.is_file():
        raise SystemExit(f"Both {MANIFEST} and {LOCK} are required.")
    check_rust()
    if task == "audit":
        version = subprocess.check_output(["cargo", "audit", "--version"], text=True)
        if AUDIT not in version.split():
            raise SystemExit(f"Install cargo-audit {AUDIT} with --locked.")
        run("cargo", "audit", "--file", LOCK, "--deny", "warnings")
        return
    if task == "fetch":
        run("cargo", "fetch", "--locked", "--manifest-path", MANIFEST)
    else:
        unit()
        if task == "quality":
            quality()


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode or 1)
    except OSError as error:
        sys.exit(str(error))
