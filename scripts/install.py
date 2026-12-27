"""Copia skills locales en el directorio que elija el usuario."""
import argparse
from pathlib import Path
import shutil

SOURCE = Path(__file__).resolve().parents[1] / "skills"


def install(destination, names):
    available = {p.name: p for p in SOURCE.glob("factus-*") if p.is_dir()}
    if not names or len(set(names)) != len(names) or set(names) - available.keys():
        raise ValueError("Indica nombres existentes y sin repeticiones")
    for name in names:
        target = destination / name
        if target.exists() or target.is_symlink():
            raise FileExistsError(f"Destino ocupado: {target}")
        source = available[name]
        if source.is_symlink() or any(p.is_symlink() for p in source.rglob("*")):
            raise ValueError("No se instalan enlaces simbólicos")
        if target.resolve().is_relative_to(SOURCE):
            raise ValueError("Elige un destino fuera de la colección")
    for name in names:
        shutil.copytree(available[name], destination / name)


if __name__ == "__main__":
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
