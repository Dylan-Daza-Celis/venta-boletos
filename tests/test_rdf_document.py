import hashlib

from rdflib import BNode, Literal, OWL, RDF, RDFS, URIRef, XSD
from rdflib.compare import isomorphic
from scripts.build_ontology import academic_model
from semantic.evaluation.academic_data import academic_data
from semantic.service.public_model import public_data, rdf_document
from semantic.service.rdf_document import INSTANCE_CLASSES, SECTIONS, serialize_document
from semantic.service.reasoner import expand
from semantic.service.queries import run
from semantic.service.vocabulary import ROOT, S, graph


def test_academic_document_sections_types_and_typed_literals():
    document = (ROOT / "semantic/conciertos.rdf").read_text(encoding="utf-8")
    positions = [document.index(f"<!-- {index}. {section} -->") for index, section in enumerate(SECTIONS, 1)]
    assert positions == sorted(positions)
    parsed = graph().parse(data=document, format="xml")
    assert isomorphic(parsed, academic_model())
    assert len({s for s in parsed.subjects(RDF.type, OWL.Class) if isinstance(s, URIRef)}) == 11
    assert len(set(parsed.subjects(RDF.type, OWL.ObjectProperty))) == 10
    assert len(set(parsed.subjects(RDF.type, OWL.DatatypeProperty))) == 31
    assert '<rdfs:Class rdf:about="#Concierto">' in document
    assert '<owl:ObjectProperty rdf:about="#esInterpretadoPor">' in document
    assert '<Concierto rdf:about="#concierto_demo">' in document
    assert 'rdf:resource="#artista_demo"' in document
    assert 'rdf:datatype="http://www.w3.org/2001/XMLSchema#decimal"' in document
    assert (S.boleto_demo, S.precio, Literal("500.00", datatype=XSD.decimal)) in parsed
    assert (S.concierto_demo, S.proximamente, Literal(False)) in parsed
    assert (S.ConciertoAnunciado, OWL.equivalentClass, None) in parsed
    assert (S.Cliente, OWL.disjointWith, S.Administrador) in parsed
    assert list(parsed.subjects(RDF.type, OWL.Restriction))
    assert list(parsed.triples((None, OWL.intersectionOf, None)))


def test_academic_individuals_are_synthetic_related_and_keep_explicit_types():
    data = academic_data()
    counts = {str(cls).split("#")[-1]: len(set(data.subjects(RDF.type, cls))) for cls in INSTANCE_CLASSES}
    assert counts == {"Artista": 1, "Recinto": 1, "Concierto": 2, "Boleto": 2,
                      "Usuario": 1, "Cliente": 1, "Administrador": 1, "Compra": 1,
                      "Persona": 0, "Evento": 0, "ConciertoAnunciado": 0}
    for predicate in (S.password, S.correo, S.telefono, S.correoCompra, S.telefonoCompra):
        assert not list(data.objects(None, predicate))
    for subject, predicate, obj in data:
        if predicate not in (RDF.type,) and isinstance(obj, URIRef):
            assert (obj, RDF.type, None) in data
    ontology = graph().parse(ROOT / "semantic/sonora.owl", format="xml")
    _, inferred, _, _ = expand(ontology, data)
    assert not bool(run(inferred, "inconsistencia"))
    assert (S.usuario_academico_cliente, RDF.type, S.Persona) in inferred
    assert (S.usuario_academico_cliente, RDF.type, S.Persona) not in data
    assert (S.concierto_anuncio_demo, RDF.type, S.ConciertoAnunciado) in inferred


def test_dynamic_document_matches_exact_authorized_union_and_updates(store):
    before = store.path.read_bytes()
    ontology = set(store.ontology)
    expected = graph()
    expected += store.ontology
    expected += public_data(store.snapshot.data)
    document = rdf_document(store)
    parsed = graph().parse(data=document, format="xml")
    assert isomorphic(expected, parsed)
    for cls in (S.Usuario, S.Cliente, S.Administrador, S.Compra):
        assert not list(parsed.subjects(RDF.type, cls))
    # Las declaraciones de propiedades privadas pertenecen a la TBox, sin sus valores.
    for field in (S.password, S.correo, S.telefono, S.username, S.nombreComprador):
        assert not list(parsed.objects(None, field))
    assert "@example.invalid" not in document and "usuario_cliente" not in document
    assert store.path.read_bytes() == before and set(store.ontology) == ontology
    store.transact(lambda data: data.set((S.concierto_demo, S.nombre, Literal("Nombre actualizado & <público>"))))
    updated = graph().parse(data=rdf_document(store), format="xml")
    assert (S.concierto_demo, S.nombre, Literal("Nombre actualizado & <público>")) in updated
    assert not (S.concierto_demo, S.nombre, Literal("Nombre actualizado & <público>")) in parsed


def test_serialization_preserves_shared_blank_nodes_literals_and_is_deterministic():
    model = academic_model()
    shared = BNode()
    model.add((S.Concierto, RDFS.seeAlso, shared))
    model.add((S.Artista, RDFS.seeAlso, shared))
    model.add((shared, RDFS.label, Literal('Texto <&> " citado\nsegunda línea', lang="es")))
    model.add((S.recinto_demo, S.descripcion, Literal("", datatype=XSD.string)))
    before = set(model)
    first = serialize_document(model)
    assert isomorphic(model, graph().parse(data=first, format="xml"))
    assert first == serialize_document(model)
    assert set(model) == before


def test_generator_preserves_canonical_ontology_and_active_knowledge(tmp_path):
    import subprocess
    import sys
    paths = [ROOT / "semantic/sonora.owl", ROOT / "data/knowledge.ttl"]
    before = {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths if path.exists()}
    generated = (ROOT / "semantic/conciertos.rdf").read_bytes()
    process = subprocess.run([sys.executable, str(ROOT / "scripts/build_ontology.py")],
                             cwd=tmp_path, capture_output=True, timeout=30)
    assert process.returncode == 0, process.stderr.decode("utf-8", errors="replace")
    assert (ROOT / "semantic/conciertos.rdf").read_bytes() == generated
    assert all(hashlib.sha256(path.read_bytes()).hexdigest() == digest for path, digest in before.items())
