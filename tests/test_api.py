import os
import secrets
import shutil
import socket
import subprocess
import time
from pathlib import Path

import httpx
import pytest
from rdflib import Graph, Literal, XSD
from rdflib.compare import isomorphic
from semantic.service.public_model import public_data
from semantic.service.vocabulary import ROOT, S
from .conftest import fixture_graph, TEST_PASSWORD, user_data


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture
def running_app(tmp_path):
    data = tmp_path / "knowledge.ttl"
    fixture_graph().serialize(data, format="turtle")
    web_port, semantic_port = free_port(), free_port()
    token = secrets.token_hex(32)
    env = {**os.environ, "KNOWLEDGE_FILE": str(data), "PORT": str(web_port), "SEMANTIC_PORT": str(semantic_port), "SEMANTIC_TOKEN": token}
    log = open(tmp_path / "services.log", "w", encoding="utf-8")
    process = subprocess.Popen([shutil.which("node"), str(ROOT / "scripts" / "start.js")], cwd=ROOT, env=env,
                               stdout=log, stderr=subprocess.STDOUT,
                               creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    base = f"http://127.0.0.1:{web_port}"
    try:
        with httpx.Client(base_url=base, timeout=120, trust_env=False) as client:
            deadline = time.monotonic() + 90
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    log.flush()
                    pytest.fail("Falló el arranque: " + (tmp_path / "services.log").read_text(encoding="utf-8"))
                try:
                    if client.get("/api/conciertos").status_code == 200:
                        break
                except httpx.TransportError:
                    pass
                time.sleep(.25)
            else:
                pytest.fail("Los servicios no estuvieron listos en 90 segundos")
            yield client, semantic_port, token, data
    finally:
        try:
            httpx.post(f"http://127.0.0.1:{semantic_port}/shutdown", headers={"X-Sonora-Token": token}, timeout=10, trust_env=False)
        except httpx.TransportError:
            pass
        try:
            process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)
            else:
                process.terminate()
            process.wait(timeout=10)
        log.close()


@pytest.mark.integration
def test_full_original_rest_auth_crud_inventory_catalog_and_rdf(running_app):
    client, semantic_port, token, private_file = running_app
    assert client.get("/api/auth/me").json() is None
    assert client.get("/api/admin/usuarios").status_code == 401
    assert client.get("/api/semantica/summary").status_code == 404
    assert client.get("/catalogo").status_code == 302
    assert client.get("/semantic/conciertos.rdf").status_code == 401
    assert client.get("/data/knowledge.ttl").status_code == 404
    assert client.get("/data/database.xml").status_code == 404
    assert httpx.get(f"http://127.0.0.1:{semantic_port}/health", trust_env=False).status_code == 401
    assert client.post("/api/auth/login", json={"username": "admin", "password": "incorrecta"}).status_code == 401
    login = client.post("/api/auth/login", json={"username": "admin", "password": TEST_PASSWORD})
    assert login.status_code == 200
    assert "HttpOnly" in login.headers["set-cookie"]
    assert client.get("/api/auth/me").json()["perfilCompleto"] is True
    assert "password" not in client.get("/api/auth/me").json()
    for removed in ("/semantica.html", "/semantica.js", "/semantica.css", "/api/semantica/summary",
                    "/api/semantica/explorer", "/api/semantica/questions", "/api/semantica/demo/pc13",
                    "/api/semantica/export/owl"):
        assert client.get(removed).status_code == 404
    assert client.post("/api/semantica/query", json={"query": "ASK {}"}).status_code == 404
    headers = {"X-Sonora-Token": token, "X-Sonora-Actor": "admin"}
    assert httpx.get(f"http://127.0.0.1:{semantic_port}/academic/summary", headers=headers, trust_env=False).status_code == 404
    catalog = client.get("/catalogo")
    assert catalog.status_code == 200
    assert catalog.headers["content-type"].startswith("text/html")
    assert "Noches de Aurora" in catalog.text and "Próxima temporada" in catalog.text
    assert "xml-stylesheet" not in catalog.text and "SPARQL" not in catalog.text
    rdf = client.get("/semantic/conciertos.rdf")
    assert rdf.status_code == 200
    graph = Graph().parse(data=rdf.text, format="xml")
    expected = Graph().parse(ROOT / "semantic/sonora.owl", format="xml")
    expected += public_data(Graph().parse(private_file, format="turtle"))
    assert isomorphic(expected, graph)
    assert '<!-- 8. Instancias agrupadas por clase -->' in rdf.text
    assert (S.concierto_demo, None, None) in graph
    assert not list(graph.triples((None, S.password, None)))
    assert "@example.invalid" not in rdf.text and "usuario_cliente" not in rdf.text
    assert client.post("/api/compras", json={"conciertoId": "demo", "tipoBoleto": "General", "cantidad": 1}).status_code == 403
    assert len(client.get("/api/admin/usuarios", params={"q": "cliente"}).json()) == 1
    assert len(client.get("/api/conciertos", params={"q": "Noches"}).json()) == 1
    assert len(client.get("/api/conciertos", params={"q": "Ensamble"}).json()) == 2
    assert client.get("/api/conciertos", params={"q": '" } UNION { ?s ?p ?o } #'}).json() == []
    new_concert = {"nombre": "Nuevo concierto", "artista": "Grupo nuevo", "lugar": "Foro nuevo", "fecha": "2099-10-20",
                   "hora": "20:00", "proximamente": False, "boletos": [{"tipo": "General", "precio": "120.50", "disponibles": 10}]}
    response = client.post("/api/conciertos", json=new_concert)
    assert response.status_code == 201, response.text
    concert = response.json()
    cid = concert["id"]
    concert["nombre"] = "Concierto editado"
    assert client.put("/api/conciertos/" + cid, json=concert).status_code == 200
    updated_rdf = Graph().parse(data=client.get("/semantic/conciertos.rdf").text, format="xml")
    assert (S["concierto_" + cid], S.nombre, Literal("Concierto editado", datatype=XSD.string)) in updated_rdf
    profile = user_data("registrado")
    profile.update(password=TEST_PASSWORD, confirmPassword=TEST_PASSWORD, rol="admin")
    assert client.post("/api/auth/register", json=profile).status_code == 201
    created = client.get("/api/admin/usuarios", params={"q": "registrado"}).json()[0]
    assert created["rol"] == "usuario"
    assert client.post("/api/auth/admins", json={**profile, "username": "nuevoadmin", "correo": "nuevoadmin@example.invalid"}).status_code == 201
    uid = created["id"]
    created["nombre"] = "Editado"
    assert client.put("/api/admin/usuarios/" + uid, json=created).status_code == 200
    assert client.post("/api/auth/logout").status_code == 204
    assert client.post("/api/auth/login", json={"username": "registrado", "password": TEST_PASSWORD}).status_code == 200
    assert client.get("/api/admin/usuarios").status_code == 403
    assert client.get("/api/semantica/summary").status_code == 404
    assert client.get("/catalogo").status_code == 403
    assert client.get("/semantic/conciertos.rdf").status_code == 403
    assert client.post("/api/semantica/query", json={"query": "ASK {}"}).status_code == 404
    assert client.post("/api/conciertos", json=new_concert).status_code == 403
    current = client.get("/api/auth/me").json()
    current.update(rol="admin", nombre="Perfil")
    assert client.put("/api/auth/profile", json=current).status_code == 200
    assert client.get("/api/auth/me").json()["rol"] == "usuario"
    purchase_body = {"conciertoId": cid, "tipoBoleto": "General", "cantidad": 2}
    response = client.post("/api/compras", json=purchase_body)
    assert response.status_code == 201, response.text
    purchase = response.json()
    assert purchase["total"] == 241
    assert len(client.get("/api/compras", params={"conciertoId": cid}).json()) == 1
    assert client.put("/api/compras/" + purchase["id"], json={**purchase_body, "cantidad": 3}).status_code == 200
    assert client.get("/api/conciertos/" + cid).json()["boletos"][0]["disponibles"] == 7
    assert client.delete("/api/compras/" + purchase["id"]).status_code == 204
    assert client.get("/api/conciertos/" + cid).json()["boletos"][0]["disponibles"] == 10
    client.post("/api/auth/logout")
    client.post("/api/auth/login", json={"username": "admin", "password": TEST_PASSWORD})
    assert client.get("/api/reportes/conciertos/" + cid).json()["totalVentas"] == 0
    assert client.delete("/api/admin/usuarios/" + uid).status_code == 204
    assert client.delete("/api/conciertos/" + cid).status_code == 204
    assert private_file.exists()


@pytest.mark.integration
def test_second_launch_does_not_stop_existing_services(running_app):
    client, semantic_port, token, private_file = running_app
    internal_url = f"http://127.0.0.1:{semantic_port}/health"
    headers = {"X-Sonora-Token": token}
    original = httpx.get(internal_url, headers=headers, trust_env=False).json()
    env = {**os.environ, "KNOWLEDGE_FILE": str(private_file), "PORT": str(free_port()),
           "SEMANTIC_PORT": str(semantic_port), "SEMANTIC_TOKEN": token}
    duplicate = subprocess.run([shutil.which("node"), str(ROOT / "scripts" / "start.js")],
                               cwd=ROOT, env=env, capture_output=True, timeout=30)
    assert duplicate.returncode != 0
    assert httpx.get(internal_url, headers=headers, trust_env=False).json() == original
    assert client.get("/api/conciertos").status_code == 200
