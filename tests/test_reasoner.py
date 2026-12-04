from rdflib import RDF, Literal
from semantic.service.vocabulary import ROOT, S, graph
from semantic.service.reasoner import expand


def test_real_rdfs_and_owl_inferences():
    ontology = graph().parse(ROOT / "semantic" / "sonora.owl", format="xml")
    data = graph()
    for triple in ((S.concierto_demo, RDF.type, S.Concierto), (S.cliente_demo, RDF.type, S.Cliente),
                   (S.concierto_demo, S.esInterpretadoPor, S.artista_demo),
                   (S.concierto_demo, S.tieneBoleto, S.boleto_demo),
                   (S.concierto_demo, S.proximamente, Literal(True))):
        data.add(triple)
    expected = {(S.concierto_demo, RDF.type, S.Evento), (S.cliente_demo, RDF.type, S.Usuario),
                (S.cliente_demo, RDF.type, S.Persona), (S.concierto_demo, S.tieneParticipante, S.artista_demo),
                (S.boleto_demo, S.perteneceAConcierto, S.concierto_demo),
                (S.concierto_demo, RDF.type, S.ConciertoAnunciado)}
    assert all(t not in data for t in expected)
    explicit, inferred, delta, _ = expand(ontology, data)
    assert expected <= set(delta)
    assert expected <= set(inferred)
    assert all(t not in explicit for t in expected)


def test_retraction_removes_obsolete_inferences():
    ontology = graph().parse(ROOT / "semantic" / "sonora.owl", format="xml")
    data = graph()
    data.add((S.concierto_demo, RDF.type, S.Concierto))
    data.add((S.concierto_demo, S.proximamente, Literal(True)))
    data.add((S.concierto_demo, S.tieneBoleto, S.boleto_demo))
    _, before, _, _ = expand(ontology, data)
    assert (S.concierto_demo, RDF.type, S.ConciertoAnunciado) in before
    data.set((S.concierto_demo, S.proximamente, Literal(False)))
    data.remove((S.concierto_demo, S.tieneBoleto, S.boleto_demo))
    _, after, _, _ = expand(ontology, data)
    assert (S.concierto_demo, RDF.type, S.ConciertoAnunciado) not in after
    assert (S.boleto_demo, S.perteneceAConcierto, S.concierto_demo) not in after
    assert (S.concierto_demo, RDF.type, S.Evento) in after
