"""Inicialización explícita del clon limpio y primer administrador sin clave fija."""
import argparse
import getpass
import hashlib
import os
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from semantic.service.vocabulary import ROOT
from semantic.service.graph_store import GraphStore, atomic_write, WriterLock
from semantic.service.repository import Repository
from semantic.service.validation import DomainError


def initialize_demo(target):
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    writer = WriterLock(target)
    try:
        if target.exists():
            raise DomainError("La base RDF ya existe. Se conserva sin cambios.")
        atomic_write(target, (ROOT / "data" / "seed" / "demo.ttl").read_text(encoding="utf-8"))
    finally:
        writer.close()


def initialize_admin(target):
    store = GraphStore(target)
    try:
        repo = Repository(store)
        from semantic.service.queries import run
        from semantic.service.vocabulary import S
        from rdflib import Literal
        # Se comprueba el rol explícito; no se conceden privilegios por inferencia.
        if bool(run(store.snapshot.data, "administrador_existe")):
            raise DomainError("Ya existe un administrador. Usa el registro administrativo autenticado.")
        username = os.getenv("BOOTSTRAP_ADMIN_USERNAME") or input("Nombre del primer administrador: ").strip()
        password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD") or getpass.getpass("Contraseña (mínimo 12 caracteres): ")
        if not re.fullmatch(r"[A-Za-z0-9_.-]{3,30}", username) or not 12 <= len(password) <= 128:
            raise DomainError("Usuario o contraseña de inicialización inválidos.")
        salt = os.urandom(16).hex()
        password_hash = hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1, dklen=64).hex()
        repo.save_user({"username": username, "password": f"{salt}:{password_hash}", "rol": "admin"}, bootstrap=True)
        print("Administrador creado. Completa su perfil después de iniciar sesión.")
    finally:
        store.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--admin", action="store_true")
    parser.add_argument("--output", type=Path, default=Path(os.getenv("KNOWLEDGE_FILE", ROOT / "data" / "knowledge.ttl")))
    args = parser.parse_args()
    try:
        if args.demo:
            initialize_demo(args.output)
            print("Base sintética creada; no contiene contraseñas predeterminadas.")
        if args.admin:
            initialize_admin(args.output)
        if not args.demo and not args.admin:
            parser.error("Selecciona --demo o --admin")
    except Exception as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
