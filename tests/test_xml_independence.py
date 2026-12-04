"""Prueba de extremo a extremo con código y datos aislados, sin database.xml."""
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from rdflib import RDF
from semantic.service.vocabulary import ROOT, S, graph, individual, resource
from semantic.service.validation import set_literal
from .conftest import TEST_PASSWORD, fixture_graph, user_data
from .test_api import free_port


class CopiedRuntime:
    def __init__(self, app):
        self.app = app
        self.web_port, self.semantic_port = free_port(), free_port()
        while self.web_port == self.semantic_port:
            self.semantic_port = free_port()
        self.token = secrets.token_hex(32)
        self.env = {**os.environ, "PORT": str(self.web_port), "SEMANTIC_PORT": str(self.semantic_port),
                    "SEMANTIC_URL": f"http://127.0.0.1:{self.semantic_port}", "SEMANTIC_TOKEN": self.token,
                    "KNOWLEDGE_FILE": str(app / "data/knowledge.ttl"), "PYTHONPATH": str(app),
                    "NODE_PATH": str(ROOT / "node_modules")}
        self.client = None
        self.python = None
        self.node = None
        self.log = open(app.parent / "services.log", "w", encoding="utf-8")
        self.starts = 0

    def assert_no_xml(self):
        assert not list(self.app.rglob("database.xml")), "La aplicación recreó el XML retirado."

    def start(self):
        self.assert_no_xml()
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        # Confirma que Python carga el código de la copia y no el del proyecto original.
        entry = "from pathlib import Path; from semantic.service.vocabulary import ROOT; assert ROOT == Path.cwd(); from semantic.service.run import main; main()"
        self.python = subprocess.Popen([sys.executable, "-c", entry], cwd=self.app, env=self.env,
                                       stdout=self.log, stderr=subprocess.STDOUT, creationflags=flags)
        health = f"http://127.0.0.1:{self.semantic_port}/health"
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            assert self.python.poll() is None, "El servicio semántico de la copia terminó durante el arranque."
            try:
                response = httpx.get(health, headers={"X-Sonora-Token": self.token}, timeout=2, trust_env=False)
                if response.status_code == 200:
                    assert response.json()["storage"] == "RDF/Turtle"
                    break
            except httpx.TransportError:
                pass
            time.sleep(.15)
        else:
            pytest.fail("El servicio semántico aislado no estuvo listo.")
        self.node = subprocess.Popen([shutil.which("node"), str(self.app / "server.js")], cwd=self.app, env=self.env,
                                    stdout=self.log, stderr=subprocess.STDOUT, creationflags=flags)
        self.client = httpx.Client(base_url=f"http://127.0.0.1:{self.web_port}", timeout=120, trust_env=False)
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            assert self.node.poll() is None, "Express de la copia terminó durante el arranque."
            try:
                if self.client.get("/api/auth/me").status_code == 200:
                    self.starts += 1
                    self.assert_no_xml()
                    return
            except httpx.TransportError:
                pass
            time.sleep(.1)
        pytest.fail("Express aislado no estuvo listo.")

    def stop(self):
        if self.client:
            self.client.close()
            self.client = None
        if self.node and self.node.poll() is None:
            self.node.terminate()
        if self.python and self.python.poll() is None:
            try:
                httpx.post(f"http://127.0.0.1:{self.semantic_port}/shutdown",
                           headers={"X-Sonora-Token": self.token}, timeout=10, trust_env=False)
            except httpx.TransportError:
                pass
        for process in (self.node, self.python):
            if process:
                try:
                    process.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=10)

    def restart(self):
        self.stop()
        self.start()

    def login(self, username):
        response = self.client.post("/api/auth/login", json={"username": username, "password": TEST_PASSWORD})
        assert response.status_code == 200, "No se pudo iniciar sesión después del reinicio."


@pytest.mark.integration
def test_every_write_survives_restart_in_copied_application_without_xml(tmp_path):
    app = tmp_path / "application"
    app.mkdir()
    for directory in ("src", "scripts", "semantic", "views", "public"):
        shutil.copytree(ROOT / directory, app / directory, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for filename in ("server.js", "package.json", "package-lock.json"):
        shutil.copy2(ROOT / filename, app / filename)
    (app / "data").mkdir()
    active = ROOT / "data/knowledge.ttl"
    real_copy = active.exists()
    active_hash = hashlib.sha256(active.read_bytes()).hexdigest() if real_copy else None
    baseline = graph().parse(active, format="turtle") if real_copy else fixture_graph()
    data = graph()
    data += baseline
    nonce = uuid4().hex[:8]
    admin_name = "verificador_" + nonce
    admin = individual(data, "usuario", "verificador_" + nonce, S.Administrador)
    for field, value in user_data(admin_name, "admin").items():
        set_literal(data, admin, field, value)
    knowledge = app / "data/knowledge.ttl"
    data.serialize(knowledge, format="turtle")

    # Retira explícitamente el XML de esta copia antes de iniciar cualquier servicio.
    source_xml = ROOT / "data/database.xml"
    manifest = ROOT / ".private/xml-archive/manifest.json"
    if not source_xml.exists() and manifest.exists():
        source_xml = ROOT / json.loads(manifest.read_text(encoding="utf-8"))["primary_xml"]
    candidate = app / "data/database.xml"
    if source_xml.exists():
        shutil.copy2(source_xml, candidate)
    else:
        candidate.write_text("<eventos/>", encoding="utf-8")
    xml_backup = tmp_path / "historical-xml-backup.xml"
    shutil.copy2(candidate, xml_backup)
    xml_hash = hashlib.sha256(candidate.read_bytes()).hexdigest()
    assert hashlib.sha256(xml_backup.read_bytes()).hexdigest() == xml_hash
    assert candidate.resolve().is_relative_to(app.resolve())
    candidate.unlink()

    runtime = CopiedRuntime(app)
    evidence = []

    def digest():
        return hashlib.sha256(knowledge.read_bytes()).hexdigest()

    def persisted(operation, before, username, verify):
        assert digest() != before, "La escritura no modificó el archivo RDF."
        runtime.assert_no_xml()
        runtime.restart()
        runtime.login(username)
        verify()
        after = graph().parse(knowledge, format="turtle")
        assert len(baseline - after) == 0, "Se alteraron hechos originales durante la prueba aislada."
        assert hashlib.sha256(xml_backup.read_bytes()).hexdigest() == xml_hash
        runtime.assert_no_xml()
        evidence.append({"operation": operation, "rdf_changed": True, "restart_verified": True, "xml_absent": True})

    def json_get(path):
        response = runtime.client.get(path)
        assert response.status_code == 200
        return response.json()

    def assert_value(actual, expected):
        assert actual == expected

    try:
        runtime.start()
        runtime.login(admin_name)
        assert runtime.client.get("/").status_code == 200
        assert runtime.client.get("/catalogo").status_code == 200
        assert runtime.client.get("/semantica.html").status_code == 404
        assert runtime.client.get("/api/conciertos", params={"q": "__sin_resultados_" + nonce}).json() == []
        catalog_opened = True
        client_name, second_admin = "cliente_" + nonce, "admin_" + nonce
        details = {**user_data(client_name), "password": TEST_PASSWORD, "confirmPassword": TEST_PASSWORD}
        before = digest()
        assert runtime.client.post("/api/auth/register", json=details).status_code == 201
        persisted("registrar_usuario", before, client_name,
                  lambda: assert_value(json_get("/api/auth/me")["username"], client_name))
        uid = json_get("/api/auth/me")["id"]

        runtime.login(admin_name)
        before = digest()
        assert runtime.client.post("/api/auth/admins", json={**details, "username": second_admin,
                                                           "correo": second_admin + "@example.invalid"}).status_code == 201
        persisted("registrar_administrador", before, second_admin,
                  lambda: assert_value(json_get("/api/auth/me")["rol"], "admin"))

        runtime.login(client_name)
        profile = json_get("/api/auth/me")
        before = digest()
        assert runtime.client.put("/api/auth/profile", json={**profile, "nombre": "Perfil Modificado"}).status_code == 200
        persisted("modificar_perfil", before, client_name,
                  lambda: assert_value(json_get("/api/auth/me")["nombre"], "Perfil Modificado"))

        runtime.login(admin_name)
        event_body = {"nombre": "Concierto de verificacion " + nonce, "artista": "Artista " + nonce,
                      "lugar": "Recinto " + nonce, "fecha": "2099-12-10", "hora": "20:00", "proximamente": False,
                      "imagen": "/images/header.jfif", "boletos": [{"tipo": "General", "precio": 123.45, "disponibles": 10}]}
        before = digest()
        created = runtime.client.post("/api/conciertos", json=event_body)
        assert created.status_code == 201
        cid = created.json()["id"]
        persisted("crear_concierto", before, admin_name,
                  lambda: assert_value(json_get("/api/conciertos/" + cid)["nombre"], event_body["nombre"]))

        event = json_get("/api/conciertos/" + cid)
        event.update(nombre="Concierto editado " + nonce)
        event["boletos"][0].update(precio=125.5, disponibles=15)
        before = digest()
        assert runtime.client.put("/api/conciertos/" + cid, json=event).status_code == 200
        persisted("modificar_concierto", before, admin_name,
                  lambda: assert_value(json_get("/api/conciertos/" + cid)["boletos"][0]["disponibles"], 15))

        runtime.login(client_name)
        purchase_body = {"conciertoId": cid, "tipoBoleto": "General", "cantidad": 2}
        before = digest()
        purchase = runtime.client.post("/api/compras", json=purchase_body)
        assert purchase.status_code == 201
        pid = purchase.json()["id"]
        persisted("comprar_boletos", before, client_name,
                  lambda: assert_value(json_get("/api/compras/" + pid)["cantidad"], 2))
        assert json_get("/api/conciertos/" + cid)["boletos"][0]["disponibles"] == 13
        facts = graph().parse(knowledge, format="turtle")
        node = resource("compra", pid)
        assert (node, RDF.type, S.Compra) in facts
        assert (node, S.realizadaPor, resource("usuario", uid)) in facts
        assert (node, S.correspondeAConcierto, resource("concierto", cid)) in facts

        before = digest()
        assert runtime.client.put("/api/compras/" + pid, json={**purchase_body, "cantidad": 3}).status_code == 200
        persisted("modificar_compra", before, client_name,
                  lambda: assert_value(json_get("/api/compras/" + pid)["cantidad"], 3))
        assert json_get("/api/conciertos/" + cid)["boletos"][0]["disponibles"] == 12
        runtime.login(admin_name)
        report = json_get("/api/reportes/conciertos/" + cid)
        assert report["totalVentas"] == 3 and report["ingresos"] == 376.5

        runtime.login(client_name)
        before = digest()
        assert runtime.client.delete("/api/compras/" + pid).status_code == 204
        persisted("cancelar_compra", before, client_name,
                  lambda: assert_value(runtime.client.get("/api/compras/" + pid).status_code, 404))
        assert json_get("/api/conciertos/" + cid)["boletos"][0]["disponibles"] == 15

        runtime.login(admin_name)
        before = digest()
        assert runtime.client.delete("/api/conciertos/" + cid).status_code == 204
        persisted("eliminar_concierto", before, admin_name,
                  lambda: assert_value(runtime.client.get("/api/conciertos/" + cid).status_code, 404))

        before = digest()
        assert runtime.client.delete("/api/admin/usuarios/" + uid).status_code == 204
        persisted("eliminar_usuario", before, admin_name,
                  lambda: assert_value(runtime.client.get("/api/admin/usuarios/" + uid).status_code, 404))
        assert len(evidence) == 10 and runtime.starts == 11
        if real_copy:
            assert hashlib.sha256(active.read_bytes()).hexdigest() == active_hash
        result = {"copied_real_knowledge": real_copy, "original_explicit_triples": len(baseline),
                  "original_triples_preserved": True, "catalog_http_200": catalog_opened,
                  "xml_regenerated": False, "service_starts": runtime.starts, "operations": evidence}
        (tmp_path / "independence-report.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    finally:
        runtime.stop()
        runtime.log.close()
