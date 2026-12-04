from rdflib import Graph, RDF, RDFS, OWL
from rdflib.compare import isomorphic
from semantic.service.vocabulary import ROOT, S
from scripts.build_ontology import academic_model


def test_owl_rdf_syntax_and_complete_academic_document():
    owl = Graph().parse(ROOT / "semantic" / "sonora.owl", format="xml")
    rdfs = Graph().parse(ROOT / "semantic" / "conciertos.rdf", format="xml")
    assert isomorphic(academic_model(), rdfs)
    # No se compara solo un subconjunto: también se preservan los nodos anónimos OWL.
    instances = set(rdfs.subjects(RDF.type, OWL.NamedIndividual))
    schema = Graph()
    for triple in rdfs:
        if triple[0] not in instances:
            schema.add(triple)
    assert isomorphic(owl, schema)
    assert (S.OntologiaSonora, RDF.type, OWL.Ontology) in owl
    assert len(set(owl.subjects(RDF.type, OWL.Class))) == 12  # 11 nombradas y la intersección anónima
    assert (S.Concierto, RDFS.subClassOf, S.Evento) in owl
    assert (S.esInterpretadoPor, RDFS.subPropertyOf, S.tieneParticipante) in owl
    for kind in (OWL.ObjectProperty, OWL.DatatypeProperty):
        for prop in owl.subjects(RDF.type, kind):
            assert (prop, RDF.type, RDF.Property) in owl
            assert len(list(owl.objects(prop, RDFS.domain))) == 1
            assert len(list(owl.objects(prop, RDFS.range))) == 1
    assert set(owl.objects(S.nombre, RDFS.domain)) == {OWL.Thing}
    assert set(owl.objects(S.id, RDFS.domain)) == {OWL.Thing}
    assert (S.tieneBoleto, OWL.inverseOf, S.perteneceAConcierto) in owl
    assert list(owl.subjects(RDF.type, OWL.Restriction))


def test_seed_contains_only_synthetic_public_resources():
    seed = Graph().parse(ROOT / "data" / "seed" / "demo.ttl", format="turtle")
    assert not list(seed.triples((None, S.password, None)))
    assert not list(seed.triples((None, S.correo, None)))
    assert (S.concierto_demo, RDF.type, S.Evento) not in seed
