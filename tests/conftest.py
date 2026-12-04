import hashlib
import os
from pathlib import Path

import pytest
from rdflib import RDF
from semantic.service.vocabulary import ROOT, S, graph, individual
from semantic.service.validation import set_literal
from semantic.service.graph_store import GraphStore
from semantic.service.repository import Repository

TEST_PASSWORD = "PruebaSegura2026!"


def password_hash(password=TEST_PASSWORD):
    salt = "0123456789abcdef0123456789abcdef"
    return salt + ":" + hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1, dklen=64).hex()


def user_data(username="cliente", role="usuario"):
    return {"username": username, "password": password_hash(), "rol": role,
            "nombre": "Persona", "apellidoPaterno": "Sintetica", "apellidoMaterno": "Prueba",
            "diaNacimiento": 1, "mesNacimiento": 1, "anioNacimiento": 1990,
            "genero": "Prefiero no decirlo", "correo": username + "@example.invalid", "telefono": "2220000000"}


def fixture_graph():
    data = graph().parse(ROOT / "data" / "seed" / "demo.ttl", format="turtle")
    for uid, role in (("admin", "admin"), ("cliente", "usuario"), ("otro", "usuario")):
        node = individual(data, "usuario", uid, S.Administrador if role == "admin" else S.Cliente)
        for field, value in user_data(uid, role).items():
            set_literal(data, node, field, value)
    return data


@pytest.fixture
def store(tmp_path):
    path = tmp_path / "knowledge.ttl"
    fixture_graph().serialize(path, format="turtle")
    result = GraphStore(path)
    yield result
    result.close()


@pytest.fixture
def repo(store):
    return Repository(store)


@pytest.fixture
def purchase_payload():
    return {"conciertoId": "demo", "tipoBoleto": "General", "cantidad": 2}
