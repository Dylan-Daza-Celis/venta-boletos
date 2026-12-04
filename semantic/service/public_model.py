"""Recurso RDF original autorizado, derivado de la TBox y los hechos públicos."""
from .queries import run
from .vocabulary import graph


def public_data(data):
    result = graph()
    result += run(data, "publico").graph
    return result


def rdf_model(store):
    snapshot = store.snapshot
    result = graph()
    result += store.ontology
    result += public_data(snapshot.data)
    return result
