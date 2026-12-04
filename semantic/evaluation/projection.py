import hashlib
import hmac
import os
from rdflib import RDF, OWL, XSD, Literal
from ..service.vocabulary import S, graph, resource
from ..service.queries import rows
from ..service.public_model import public_data


def project(data):
    public = public_data(data)
    academic = graph()
    academic += public
    key = os.urandom(32)

    def pseudonym(node, kind):
        identifier = hmac.new(key, str(node).encode(), hashlib.sha256).hexdigest()[:24]
        return resource("academico_" + kind, identifier)

    for row in rows(data, "proyeccion_usuarios"):
        subject = pseudonym(row["user"], "usuario")
        academic.add((subject, RDF.type, row["class"]))
        academic.add((subject, RDF.type, OWL.NamedIndividual))
        academic.set((subject, S.nombre, Literal("Cuenta académica", datatype=XSD.string)))
    for row in rows(data, "proyeccion_compras"):
        subject = pseudonym(row["purchase"], "compra")
        academic.add((subject, RDF.type, S.Compra))
        academic.add((subject, RDF.type, OWL.NamedIndividual))
        academic.add((subject, S.realizadaPor, pseudonym(row["user"], "usuario")))
        for prop, column in ((S.correspondeAConcierto, "concert"), (S.adquiereBoleto, "ticket"), (S.cantidad, "quantity")):
            academic.add((subject, prop, row[column]))
    return public, academic
