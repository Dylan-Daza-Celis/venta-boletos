"""Genera la TBox canónica y su exportación RDFS sincronizada."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rdflib import BNode, Literal, RDF, RDFS, OWL, XSD
from rdflib.collection import Collection
from semantic.service.vocabulary import S, ROOT, USER_FIELDS, graph


def build():
    g = graph()
    ontology = S.OntologiaSonora
    g.add((ontology, RDF.type, OWL.Ontology))
    g.add((ontology, OWL.versionInfo, Literal("2.0.0")))
    g.add((ontology, RDFS.label, Literal("Ontología de conciertos Sonora", lang="es")))
    classes = {
        "Evento": (None, "Actividad programada con participantes."),
        "Concierto": ("Evento", "Evento musical con artista, recinto y categorías de inventario."),
        "ConciertoAnunciado": ("Concierto", "Concierto marcado próximamente; todavía no admite compras."),
        "Persona": (None, "Persona representada en el sistema."),
        "Usuario": ("Persona", "Cuenta privada con rol explícito para autorización."),
        "Cliente": ("Usuario", "Cuenta con rol operativo usuario."),
        "Administrador": ("Usuario", "Cuenta con rol operativo admin; no compra boletos."),
        "Boleto": (None, "Categoría o zona de inventario, no una entrada individual."),
        "Compra": (None, "Adquisición de una cantidad de una categoría por un cliente."),
        "Artista": (None, "Intérprete musical; puede ser un grupo, por eso no se asume Persona."),
        "Recinto": (None, "Lugar donde se realiza un concierto."),
    }
    for name, (parent, comment) in classes.items():
        g.add((S[name], RDF.type, OWL.Class))
        g.add((S[name], RDF.type, RDFS.Class))
        g.add((S[name], RDFS.label, Literal(name, lang="es")))
        g.add((S[name], RDFS.comment, Literal(comment, lang="es")))
        g.add((S[name], RDFS.subClassOf, S[parent] if parent else OWL.Thing))
    g.add((S.Cliente, OWL.disjointWith, S.Administrador))
    objects = {
        "tieneParticipante": ("Evento", "Artista", None, False),
        "esInterpretadoPor": ("Concierto", "Artista", "participaEn", True),
        "participaEn": ("Artista", "Concierto", None, False),
        "tieneBoleto": ("Concierto", "Boleto", "perteneceAConcierto", False),
        "perteneceAConcierto": ("Boleto", "Concierto", None, True),
        "seRealizaEn": ("Concierto", "Recinto", None, True),
        "realizaCompra": ("Usuario", "Compra", "realizadaPor", False),
        "realizadaPor": ("Compra", "Usuario", None, True),
        "correspondeAConcierto": ("Compra", "Concierto", None, True),
        "adquiereBoleto": ("Compra", "Boleto", None, True),
    }
    for name, (domain, range_, inverse, functional) in objects.items():
        prop = S[name]
        g.add((prop, RDF.type, RDF.Property))
        g.add((prop, RDF.type, OWL.ObjectProperty))
        g.add((prop, RDFS.domain, S[domain]))
        g.add((prop, RDFS.range, S[range_]))
        g.add((prop, RDFS.label, Literal(name, lang="es")))
        g.add((prop, RDFS.comment, Literal(f"Relación {domain} → {range_} del dominio Sonora.", lang="es")))
        if inverse:
            g.add((prop, OWL.inverseOf, S[inverse]))
        if functional:
            g.add((prop, RDF.type, OWL.FunctionalProperty))
    g.add((S.esInterpretadoPor, RDFS.subPropertyOf, S.tieneParticipante))
    datatypes = {
        "id": (OWL.Thing, XSD.string), "nombre": (OWL.Thing, XSD.string),
        "fecha": (S.Concierto, XSD.date), "hora": (S.Concierto, XSD.time),
        "inicio": (S.Concierto, XSD.dateTime), "descripcion": (S.Concierto, XSD.string),
        "imagen": (S.Concierto, XSD.string), "proximamente": (S.Concierto, XSD.boolean),
        "tipo": (S.Boleto, XSD.string), "precio": (S.Boleto, XSD.decimal),
        "disponibles": (S.Boleto, XSD.integer), "cantidad": (S.Compra, XSD.integer),
        "fechaCompra": (S.Compra, XSD.dateTime),
        "ticketTipo": (S.Concierto, XSD.string), "ticketPrecio": (S.Concierto, XSD.decimal),
        "ticketDisponibles": (S.Concierto, XSD.integer),
    }
    for field in USER_FIELDS:
        if field != "nombre":
            datatypes[field] = (S.Usuario, XSD.integer if field in ("diaNacimiento", "mesNacimiento", "anioNacimiento") else XSD.string)
    # Los campos personales heredados de compras se conservan privados, si existen.
    for field in ("usuario", "nombreComprador", "correoCompra", "telefonoCompra"):
        datatypes[field] = (S.Compra, XSD.string)
    for name, (domain, range_) in datatypes.items():
        prop = S[name]
        for cls in (RDF.Property, OWL.DatatypeProperty, OWL.FunctionalProperty):
            g.add((prop, RDF.type, cls))
        g.add((prop, RDFS.domain, domain))
        g.add((prop, RDFS.range, range_))
        g.add((prop, RDFS.label, Literal(name, lang="es")))
        comment = "Valor privado; nunca se exporta." if name in USER_FIELDS and name != "nombre" else "Atributo funcional del dominio Sonora."
        if name.startswith("ticket"):
            comment = "Valor XML heredado conservado como evidencia; no representa inventario adicional."
        g.add((prop, RDFS.comment, Literal(comment, lang="es")))
    restriction, equivalent, members = BNode(), BNode(), BNode()
    g.add((restriction, RDF.type, OWL.Restriction))
    g.add((restriction, OWL.onProperty, S.proximamente))
    g.add((restriction, OWL.hasValue, Literal(True)))
    g.add((equivalent, RDF.type, OWL.Class))
    g.add((equivalent, OWL.intersectionOf, members))
    Collection(g, members, [S.Concierto, restriction])
    g.add((S.ConciertoAnunciado, OWL.equivalentClass, equivalent))
    return g


if __name__ == "__main__":
    from semantic.service.vocabulary import USER_FIELDS
    model = build()
    for filename in ("sonora.owl", "conciertos.rdf"):
        model.serialize(ROOT / "semantic" / filename, format="xml")
    print(f"TBox y RDF/RDFS sincronizados: {len(model)} tripletas.")
