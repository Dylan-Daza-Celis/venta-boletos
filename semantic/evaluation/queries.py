import json
import subprocess
import sys
from time import perf_counter
from itertools import islice

from rdflib import Literal, URIRef, RDF, OWL, XSD
from rdflib.plugins.sparql import prepareQuery
from rdflib.plugins.sparql.parserutils import CompValue
from pyparsing import ParseResults
from ..service.vocabulary import ROOT, S
from ..service.queries import source, run, rows, value, QUERY_DIR
from ..service.validation import DomainError, now, money
from ..service.reasoner import expand
from .projection import project

QUESTIONS = [
    ("¿Qué conciertos existen en el sistema?", "Concierto", "nombre", False),
    ("¿Qué eventos están relacionados con un artista?", "Evento, Artista", "tieneParticipante, nombre", True),
    ("¿Qué conciertos se realizan en un recinto?", "Concierto, Recinto", "seRealizaEn, nombre", False),
    ("¿Qué conciertos están dentro de un intervalo de fechas?", "Concierto", "fecha", False),
    ("¿Qué categorías tienen disponibilidad para comprar?", "Concierto, Boleto", "disponibles, inicio, proximamente", False),
    ("¿Qué boletos cumplen un presupuesto máximo?", "Boleto", "precio", False),
    ("¿Qué conciertos están anunciados?", "ConciertoAnunciado", "proximamente", True),
    ("¿Cuántos boletos se han vendido por concierto?", "Concierto, Compra", "cantidad, correspondeAConcierto", False),
    ("¿Cuáles son los ingresos por concierto a precios actuales?", "Concierto, Compra, Boleto", "cantidad, precio", False),
    ("¿Qué compras ha realizado un cliente anonimizado?", "Usuario, Compra", "realizaCompra", True),
    ("¿Qué individuos pertenecen a Persona por inferencia?", "Persona, Usuario", "rdf:type", True),
    ("¿Qué boletos pertenecen a un concierto por la inversa?", "Concierto, Boleto", "perteneceAConcierto", True),
    ("¿Qué conciertos pertenecen a Evento sin declaración explícita?", "Evento, Concierto", "rdf:type", True),
    ("¿Cuál es el precio promedio, mínimo y máximo por concierto?", "Concierto, Boleto", "precio, tieneBoleto", False),
    ("¿Qué conciertos no tienen compras registradas?", "Concierto, Compra", "correspondeAConcierto", False),
]


def question_list():
    return [{"id": f"pc{i:02}", "pregunta": q[0], "conceptos": q[1], "propiedades": q[2],
             "requiereRazonamiento": q[3], "consulta": source(f"preguntas_competencia/pc{i:02}"),
             "esperado": "Resultados del grafo académico; los tipos y relaciones deducidos requieren el cierre OWL-RL." if q[3] else "Hechos registrados, con filtros y agregaciones indicados en SPARQL."}
            for i, q in enumerate(QUESTIONS, 1)]


def validate_query(query):
    if not isinstance(query, str) or not 1 <= len(query) <= 16000:
        raise DomainError("La consulta debe contener entre 1 y 16000 caracteres.")
    try:
        prepared = prepareQuery(query)
        if prepared.algebra.name not in ("SelectQuery", "AskQuery", "ConstructQuery", "DescribeQuery"):
            raise DomainError("Solo se permiten consultas de lectura.")

        def inspect(node):
            if isinstance(node, CompValue):
                if node.name in ("ServiceGraphPattern", "DatasetClause", "Function"):
                    raise DomainError("No se permiten SERVICE, FROM ni funciones externas.")
                if node.get("datasetClause") and isinstance(node.get("datasetClause"), (list, tuple, ParseResults)):
                    raise DomainError("No se permite cargar fuentes externas.")
                for child in node.values():
                    inspect(child)
            elif isinstance(node, dict):
                for child in node.values():
                    inspect(child)
            elif isinstance(node, (list, tuple, ParseResults)):
                for child in node:
                    inspect(child)
        inspect(prepared.algebra)
        return prepared
    except DomainError:
        raise
    except Exception:
        raise DomainError("SPARQL inválido o no admitido.")


def result_json(result, limit=200):
    if result.type == "ASK":
        return {"tipo": "ASK", "boolean": bool(result), "count": 1, "columns": ["boolean"], "rows": [{"boolean": bool(result)}], "truncated": False}
    if result.type == "SELECT":
        data = [{str(k): value(v) for k, v in row.asdict().items()} for row in islice(result, limit + 1)]
        return {"tipo": "SELECT", "columns": [str(v) for v in result.vars], "count": min(len(data), limit),
                "rows": data[:limit], "truncated": len(data) > limit}
    data = [{"sujeto": str(s), "predicado": str(p), "objeto": value(o)} for s, p, o in islice(result.graph, limit + 1)]
    return {"tipo": result.type, "columns": ["sujeto", "predicado", "objeto"], "rows": data[:limit],
            "count": min(len(data), limit), "truncated": len(data) > limit}


def execute_isolated(graph, query, timeout=5):
    # El proceso puede terminarse de verdad, incluso si una consulta consume CPU.
    started = perf_counter()
    try:
        child = subprocess.run([sys.executable, "-X", "utf8", "-m", "semantic.evaluation.query_worker"],
                               input=json.dumps({"graph": graph.serialize(format="turtle"), "query": query}),
                               capture_output=True, text=True, encoding="utf-8", timeout=timeout, cwd=ROOT)
    except subprocess.TimeoutExpired:
        raise DomainError("La consulta superó el límite de 5 segundos.", 408)
    if child.returncode:
        raise DomainError("No se pudo ejecutar la consulta de lectura.")
    result = json.loads(child.stdout)
    if "error" in result:
        raise DomainError(result["error"])
    result["elapsedMs"] = result.pop("queryElapsedMs")
    result["totalElapsedMs"] = round((perf_counter() - started) * 1000, 3)
    return result


class Academic:
    def __init__(self, store):
        self.store = store
        self.public, data = project(store.snapshot.data)
        self.academic_explicit, self.academic_inferred, self.academic_delta, _ = expand(store.ontology, data)

    def summary(self):
        snap = self.store.snapshot
        counts = {k: value(v) for k, v in rows(snap.explicit, "estadisticas")[0].items()}
        domain_nodes = set(snap.data.subjects(RDF.type, OWL.NamedIndividual))
        domain_delta = sum(1 for s, p, o in snap.delta if s in domain_nodes and (str(p).startswith(str(S)) or p == RDF.type and str(o).startswith(str(S))))
        return {**counts, "tripletasABox": len(snap.data), "tripletasTBox": len(self.store.ontology),
                "tripletasExplicitas": len(snap.explicit), "tripletasInferidas": len(snap.delta),
                "tripletasExpandidas": len(snap.inferred), "inferenciasDominio": domain_delta,
                "inferenciasAuxiliares": len(snap.delta) - domain_delta,
                "razonador": "owlrl 7.1.4 · RDFS_OWLRL_Semantics (OWL 2 RL + RDFS)",
                "estado": "correcto", "tiempoMs": snap.elapsed_ms,
                "individuosAcademicos": len(set(self.academic_explicit.subjects(RDF.type, OWL.NamedIndividual)))}

    def explorer(self):
        snap = self.store.snapshot
        return {"jerarquia": [{k: value(v) for k, v in r.items()} for r in rows(self.academic_explicit, "jerarquia")],
                "propiedades": [{k: value(v) for k, v in r.items()} for r in rows(self.store.ontology, "propiedades")],
                "restricciones": [{k: value(v) for k, v in r.items()} for r in rows(self.store.ontology, "restricciones")],
                "individuos": result_json(run(self.academic_inferred, "preguntas_competencia/pc01"))["rows"][:5]}

    def question(self, identifier, params=None, inferred=True):
        params = params or {}
        if identifier not in {q["id"] for q in question_list()}:
            raise DomainError("Pregunta desconocida.", 404)
        snap = self.store.snapshot
        g = self.academic_inferred if inferred else self.academic_explicit
        bindings = {"now": Literal(now(), datatype=XSD.dateTime), "budget": Literal(money(params.get("presupuesto", "1000")), datatype=XSD.decimal)}
        for field, binding in (("artista", "artist"), ("recinto", "venue")):
            if params.get(field):
                bindings[binding] = Literal(str(params[field]))
        for field, binding in (("fechaDesde", "dateFrom"), ("fechaHasta", "dateTo")):
            if params.get(field):
                from datetime import date
                try:
                    bindings[binding] = Literal(date.fromisoformat(params[field]), datatype=XSD.date)
                except ValueError:
                    raise DomainError("Fecha inválida.")
        if params.get("cliente"):
            bindings["buyer"] = URIRef(str(params["cliente"]))
        started = perf_counter()
        result = result_json(run(g, f"preguntas_competencia/{identifier}", **bindings))
        result["elapsedMs"] = round((perf_counter() - started) * 1000, 3)
        return result

    def demonstration(self, identifier="pc13"):
        if identifier not in ("pc02", "pc07", "pc10", "pc11", "pc12", "pc13"):
            raise DomainError("Demostración desconocida.")
        before = self.question(identifier, inferred=False)
        after = self.question(identifier, inferred=True)
        old = {json.dumps(r, sort_keys=True) for r in before["rows"]}
        difference = [r for r in after["rows"] if json.dumps(r, sort_keys=True) not in old]
        predicates = {"pc02": S.tieneParticipante, "pc07": RDF.type, "pc10": S.realizaCompra,
                      "pc11": RDF.type, "pc12": S.perteneceAConcierto, "pc13": RDF.type}
        target_types = {"pc07": S.ConciertoAnunciado, "pc11": S.Persona, "pc13": S.Evento}
        triples = [{"sujeto": str(s), "predicado": str(p), "objeto": str(o)}
                   for s, p, o in self.academic_delta
                   if p == predicates[identifier] and (identifier not in target_types or o == target_types[identifier]) and str(s).startswith(str(S))][:100]
        axioms = {"pc02": "esInterpretadoPor rdfs:subPropertyOf tieneParticipante; Concierto rdfs:subClassOf Evento",
                  "pc07": "ConciertoAnunciado owl:equivalentClass (Concierto ∩ proximamente hasValue true)",
                  "pc10": "realizadaPor owl:inverseOf realizaCompra; Cliente rdfs:subClassOf Usuario",
                  "pc11": "Cliente/Administrador rdfs:subClassOf Usuario rdfs:subClassOf Persona",
                  "pc12": "tieneBoleto owl:inverseOf perteneceAConcierto",
                  "pc13": "Concierto rdfs:subClassOf Evento"}
        return {"sinRazonamiento": before, "conRazonamiento": after, "diferencia": difference,
                "tripletas": triples, "axiomas": axioms[identifier]}
