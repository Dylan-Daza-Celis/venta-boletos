from pathlib import Path
import json
import xml.etree.ElementTree as ET
import pytest
from rdflib import RDF, Literal
from scripts.migrate_xml_to_rdf import migrate
from scripts.verify_migration import verify
from semantic.service.vocabulary import S, ROOT, graph, resource
from semantic.service.graph_store import GraphStore
from semantic.service.repository import Repository
from semantic.service.validation import DomainError
from .conftest import password_hash


def xml_source(tmp_path, invalid=False):
    source = tmp_path / "source.xml"
    source.write_text(f'''<eventos><conciertos><concierto id="c1">
      <nombre>Concierto sintético</nombre><artista>Artista sintético</artista><lugar>Foro sintético</lugar>
      <fecha>2099-12-10</fecha><hora>20:00</hora><proximamente>false</proximamente>
      <descripcion>Datos de prueba</descripcion><imagen>/images/camila.jpg</imagen>
      <ticketTipo>General</ticketTipo><ticketPrecio>999</ticketPrecio><ticketDisponibles>999</ticketDisponibles>
      <boletos><boleto><tipo>General</tipo><precio>500</precio><disponibles>7</disponibles></boleto></boletos>
      </concierto></conciertos><usuarios><usuario id="u1"><username>sintetico</username>
      <password>{password_hash()}</password><rol>usuario</rol><nombre>Ejemplo</nombre>
      <telefono>2220000000</telefono></usuario></usuarios><compras><compra id="p1">
      <conciertoId>{'missing' if invalid else 'c1'}</conciertoId><usuarioId>u1</usuarioId><tipoBoleto>General</tipoBoleto>
      <cantidad>3</cantidad><fechaCompra>2026-11-01T12:00:00Z</fechaCompra></compra></compras></eventos>''', encoding="utf-8")
    return source


def test_migration_preserves_ids_hashes_stock_and_legacy_evidence(tmp_path):
    source = xml_source(tmp_path)
    target = tmp_path / "knowledge.ttl"
    report = migrate(source, target)
    assert report["migrated"] == {"conciertos": 1, "categorias": 1, "compras": 1, "usuarios": 1, "artistas": 1, "recintos": 1}
    assert report["invalid_references"] == []
    assert report["warnings"]
    g = graph().parse(target, format="turtle")
    assert str(g.value(resource("usuario", "u1"), S.password)) == password_hash()
    assert str(g.value(resource("concierto", "c1"), S.ticketDisponibles)) == "999"
    store = GraphStore(target)
    try:
        repo = Repository(store)
        assert repo.concert("c1")["boletos"][0]["disponibles"] == 7
        assert repo.purchases("u1")[0]["id"] == "p1"
    finally:
        store.close()
    assert list((tmp_path / "backups").glob("*.xml"))[0].read_bytes() == source.read_bytes()
    content = target.read_bytes()
    assert migrate(source, target)["status"] == "already_migrated"
    assert content == target.read_bytes()
    target.write_bytes(content + b"\n# cambio operativo\n")
    with pytest.raises(DomainError):
        migrate(source, target)


def test_invalid_references_fail_without_partial_output(tmp_path):
    source = xml_source(tmp_path, invalid=True)
    target = tmp_path / "knowledge.ttl"
    with pytest.raises(DomainError):
        migrate(source, target)
    assert not target.exists()
    report = json.loads((tmp_path / "migration-report.json").read_text(encoding="utf-8"))
    assert report["status"] == "failed"
    assert len(report["invalid_references"]) == 1


def test_local_migration_read_only_verification():
    source, target = ROOT / "data" / "database.xml", ROOT / "data" / "knowledge.ttl"
    archive = ROOT / ".private" / "xml-archive" / "manifest.json"
    if not source.exists() and archive.exists():
        source = ROOT / json.loads(archive.read_text(encoding="utf-8"))["primary_xml"]
    if not source.exists() or not target.exists():
        pytest.skip("El clon limpio no contiene datos privados; se prueba la migración sintética.")
    xml = ET.parse(source).getroot()
    rdf = graph().parse(target, format="turtle")
    assert len(list(rdf.subjects(RDF.type, S.Concierto))) == len(xml.findall("conciertos/concierto"))
    assert len(list(rdf.subjects(RDF.type, S.Boleto))) == len(xml.findall("conciertos/concierto/boletos/boleto"))
    assert len(list(rdf.subjects(RDF.type, S.Compra))) == len(xml.findall("compras/compra"))
    for user in xml.findall("usuarios/usuario"):
        assert str(rdf.value(resource("usuario", user.get("id")), S.password)) == user.findtext("password")
    for event in xml.findall("conciertos/concierto"):
        subject = resource("concierto", event.get("id"))
        tickets = {str(rdf.value(t, S.tipo)): int(rdf.value(t, S.disponibles)) for t in rdf.objects(subject, S.tieneBoleto)}
        assert tickets == {t.findtext("tipo"): int(t.findtext("disponibles")) for t in event.findall("boletos/boleto")}


def test_verification_detects_lost_fields_even_when_record_counts_match(tmp_path):
    source = xml_source(tmp_path)
    target = tmp_path / 'knowledge.ttl'
    migrate(source, target)
    before = target.read_bytes()
    report = verify(source, target)
    assert report['status'] == 'verified' and report['missing_original_triples'] == 0
    assert target.read_bytes() == before
    data = graph().parse(target, format='turtle')
    data.remove((resource('concierto', 'c1'), S.imagen, None))
    data.serialize(target, format='turtle')
    changed = target.read_bytes()
    report = verify(source, target)
    assert report['status'] == 'failed' and report['missing_original_triples'] == 1
    assert report['current_records']['conciertos'] == 1
    assert target.read_bytes() == changed
