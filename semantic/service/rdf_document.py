"""RDF/XML legible por secciones; no modifica ni materializa el grafo recibido."""
from collections import defaultdict
import xml.etree.ElementTree as ET

from rdflib import BNode, Literal, OWL, RDF, RDFS, URIRef, XSD
from rdflib.compare import isomorphic, to_canonical_graph
from rdflib.namespace import split_uri
from .vocabulary import S, graph

SECTIONS = (
    "Declaración de namespaces", "Declaración de la ontología", "Clases",
    "Jerarquías de clases", "Propiedades de objeto", "Propiedades de datos",
    "Axiomas y restricciones OWL", "Instancias agrupadas por clase",
)
INSTANCE_CLASSES = (
    S.Artista, S.Recinto, S.Concierto, S.Boleto, S.Usuario, S.Cliente,
    S.Administrador, S.Compra, S.Persona, S.Evento, S.ConciertoAnunciado,
)
XML = "http://www.w3.org/XML/1998/namespace"


def tag(iri):
    namespace, local = split_uri(iri)
    return "{" + str(namespace) + "}" + local


def rdf_tag(local):
    return "{" + str(RDF) + "}" + local


def reference(iri):
    value = str(iri)
    return "#" + value[len(str(S)):] if value.startswith(str(S)) else value


def serialize_document(model):
    # Etiquetas estables para los nodos anónimos, sin depender del orden del set RDF.
    canonical = to_canonical_graph(model)
    blank_nodes = sorted({term for triple in canonical for term in triple if isinstance(term, BNode)}, key=str)
    node_ids = {node: f"axioma{index}" for index, node in enumerate(blank_nodes, 1)}
    for prefix, namespace in (("", S), ("rdf", RDF), ("rdfs", RDFS), ("owl", OWL)):
        ET.register_namespace(prefix, str(namespace))
    root = ET.Element(rdf_tag("RDF"), {f"{{{XML}}}base": str(S).rstrip("#"), "xmlns:xsd": str(XSD)})
    named_classes = {s for s in canonical.subjects(RDF.type, OWL.Class) if isinstance(s, URIRef)}
    named_classes |= {s for s in canonical.subjects(RDF.type, RDFS.Class) if isinstance(s, URIRef)}
    ontologies = set(canonical.subjects(RDF.type, OWL.Ontology))
    object_properties = set(canonical.subjects(RDF.type, OWL.ObjectProperty))
    data_properties = set(canonical.subjects(RDF.type, OWL.DatatypeProperty))
    instances = set(canonical.subjects(RDF.type, OWL.NamedIndividual))
    for cls in INSTANCE_CLASSES:
        instances.update(canonical.subjects(RDF.type, cls))
    sections = defaultdict(lambda: defaultdict(list))
    for subject, predicate, obj in canonical:
        if subject in instances:
            section = 8
        elif subject in ontologies:
            section = 2
        elif isinstance(subject, BNode) or predicate in (OWL.equivalentClass, OWL.disjointWith, OWL.inverseOf):
            section = 7
        elif subject in named_classes and predicate == RDFS.subClassOf:
            section = 4
        elif subject in named_classes:
            section = 3
        elif subject in object_properties:
            section = 5
        elif subject in data_properties:
            section = 6
        else:
            section = 7
        sections[section][subject].append((predicate, obj))

    def emit(subject, facts):
        types = {obj for predicate, obj in facts if predicate == RDF.type}
        preferred = (OWL.Ontology, RDFS.Class, OWL.ObjectProperty, OWL.DatatypeProperty,
                     OWL.Restriction, OWL.Class, *INSTANCE_CLASSES, RDF.Property, OWL.NamedIndividual)
        chosen = next((cls for cls in preferred if cls in types), None)
        # Description se limita a referencias entre secciones y nodos de listas sin tipo explícito.
        element = ET.SubElement(root, tag(chosen) if chosen else rdf_tag("Description"))
        if isinstance(subject, BNode):
            element.set(rdf_tag("nodeID"), node_ids[subject])
        else:
            element.set(rdf_tag("about"), reference(subject))
        for predicate, obj in sorted(facts, key=lambda pair: (str(pair[0]), pair[1].n3())):
            if predicate == RDF.type and obj == chosen:
                continue  # La etiqueta tipada ya expresa exactamente esta tripleta.
            child = ET.SubElement(element, tag(predicate))
            if isinstance(obj, URIRef):
                child.set(rdf_tag("resource"), reference(obj))
            elif isinstance(obj, BNode):
                child.set(rdf_tag("nodeID"), node_ids[obj])
            elif isinstance(obj, Literal):
                if obj.language:
                    child.set(f"{{{XML}}}lang", obj.language)
                elif obj.datatype:
                    child.set(rdf_tag("datatype"), str(obj.datatype))
                child.text = str(obj)
            else:
                raise ValueError("Término RDF no serializable.")

    for number in range(2, 9):
        root.append(ET.Comment(f" {number}. {SECTIONS[number - 1]} "))
        if number != 8:
            for subject, facts in sorted(sections[number].items(), key=lambda pair: str(pair[0])):
                emit(subject, facts)
            continue
        groups = defaultdict(list)
        for subject in sections[8]:
            cls = next((cls for cls in INSTANCE_CLASSES if (subject, RDF.type, cls) in canonical), OWL.NamedIndividual)
            groups[cls].append(subject)
        for cls in (*INSTANCE_CLASSES, OWL.NamedIndividual):
            if cls not in groups:
                continue
            root.append(ET.Comment(f" Instancias: {str(cls).split('#')[-1]} "))
            for subject in sorted(groups[cls], key=str):
                emit(subject, sections[8][subject])
    ET.indent(root, space="  ")
    document = ('<?xml version="1.0" encoding="utf-8"?>\n'
                f'<!-- 1. {SECTIONS[0]} -->\n' + ET.tostring(root, encoding="unicode") + "\n")
    reparsed = graph().parse(data=document, format="xml")
    if not isomorphic(model, reparsed):
        raise ValueError("La serialización RDF/XML alteró el significado del grafo.")
    return document
