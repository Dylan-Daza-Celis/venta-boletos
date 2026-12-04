from pathlib import Path
from urllib.parse import quote
from hashlib import sha256

from rdflib import Graph, Namespace, Literal, RDF, RDFS, OWL, XSD

ROOT = Path(__file__).resolve().parents[2]
S = Namespace("http://sonora.local/conciertos#")
USER_FIELDS = (
    "username", "password", "nombre", "apellidoPaterno", "apellidoMaterno",
    "diaNacimiento", "mesNacimiento", "anioNacimiento", "genero", "correo", "telefono", "rol",
)
CONCERT_FIELDS = ("nombre", "fecha", "hora", "descripcion", "imagen", "proximamente")


def graph():
    result = Graph()
    for prefix, namespace in (("s", S), ("rdf", RDF), ("rdfs", RDFS), ("owl", OWL), ("xsd", XSD)):
        result.bind(prefix, namespace)
    return result


def resource(kind, identifier):
    return S[f"{kind}_{quote(str(identifier), safe='')}"]


def stable_id(*parts):
    return sha256("\x1f".join(str(p).strip().casefold() for p in parts).encode()).hexdigest()[:24]


def individual(data, kind, identifier, cls):
    subject = resource(kind, identifier)
    data.add((subject, RDF.type, cls))
    data.add((subject, RDF.type, OWL.NamedIndividual))
    data.set((subject, S.id, Literal(str(identifier))))
    return subject
