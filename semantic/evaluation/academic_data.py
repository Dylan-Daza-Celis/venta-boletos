"""Individuos sintéticos para el documento de entrega; nunca se cargan en Sonora."""
from rdflib import Literal, XSD
from ..service.vocabulary import ROOT, S, graph, individual, resource


def academic_data():
    data = graph().parse(ROOT / "data/seed/demo.ttl", format="turtle")
    for identifier, cls, role in (("academico_base", S.Usuario, "susuario"),
                                  ("academico_cliente", S.Cliente, "usuario"),
                                  ("academico_admin", S.Administrador, "admin")):
        subject = individual(data, "usuario", identifier, cls)
        data.add((subject, S.nombre, Literal("Ejemplo sintético " + str(cls).split("#")[-1], datatype=XSD.string)))
        data.add((subject, S.rol, Literal(role, datatype=XSD.string)))
    purchase = individual(data, "compra", "academica", S.Compra)
    data.add((purchase, S.realizadaPor, resource("usuario", "academico_cliente")))
    data.add((purchase, S.correspondeAConcierto, resource("concierto", "demo")))
    data.add((purchase, S.adquiereBoleto, resource("boleto", "demo")))
    data.add((purchase, S.cantidad, Literal(2, datatype=XSD.integer)))
    data.add((purchase, S.fechaCompra, Literal("2026-12-03T12:00:00-06:00", datatype=XSD.dateTime)))
    return data
