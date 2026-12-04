"""Recurso RDF original autorizado, derivado de la TBox y los hechos públicos."""
from .queries import run
from .vocabulary import graph
from .rdf_document import serialize_document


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


def rdf_document(store):
    return serialize_document(rdf_model(store))
