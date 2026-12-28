"""Copia skills locales en el directorio que elija el usuario."""
import argparse
from pathlib import Path
import shutil
import stat
import sys

SOURCE = Path(__file__).resolve().parents[1] / "skills"


def linked(path):
    """Incluye uniones de Windows, también con Python 3.11."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def install(destination, names):
    if any(linked(path) for path in (SOURCE, destination, *destination.parents)):
        raise ValueError("Verifica el origen y elige un destino sin enlaces")
    available = {p.name: p for p in SOURCE.glob("factus-*") if p.is_dir()}
    if not names or len(set(names)) != len(names) or set(names) - available.keys():
        raise ValueError("Indica nombres existentes y sin repeticiones")
    for name in names:
        target = destination / name
        if target.exists() or linked(target):
            raise FileExistsError(f"Destino ocupado: {target}")
        source = available[name]
        if linked(source) or any(linked(p) for p in source.rglob("*")):
            raise ValueError("No se instalan enlaces simbólicos")
        if not (source / "SKILL.md").is_file():
            raise ValueError(f"Falta SKILL.md en {name}")
        if target.resolve().is_relative_to(SOURCE):
            raise ValueError("Elige un destino fuera de la colección")
    for name in names:
        shutil.copytree(available[name], destination / name)


if __name__ == "__main__":
    # Una ruta Unicode debe poder imprimirse también con salida redirigida.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destino", type=Path)
    parser.add_argument("skills", nargs="*")
    parser.add_argument("--all", action="store_true", help="Instalar todas")
    args = parser.parse_args()
    if bool(args.skills) == args.all:
        parser.error("Elige nombres o --all")
    selected = sorted(p.name for p in SOURCE.glob("factus-*")) if args.all else args.skills
    try:
        install(args.destino, selected)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(f"Instaladas {len(selected)} skills en {args.destino}")
