from functools import lru_cache
from rdflib import Literal
from rdflib.plugins.sparql import prepareQuery
from .vocabulary import ROOT

QUERY_DIR = ROOT / "semantic" / "queries"


@lru_cache(maxsize=128)
def source(name):
    path = (QUERY_DIR / f"{name}.rq").resolve()
    if not path.is_relative_to(QUERY_DIR.resolve()):
        raise ValueError("Consulta no permitida")
    return path.read_text(encoding="utf-8")


@lru_cache(maxsize=128)
def prepared(name):
    return prepareQuery(source(name))


def run(g, query_name, **bindings):
    return g.query(prepared(query_name), initBindings={k: v for k, v in bindings.items() if v is not None})


def rows(g, query_name, **bindings):
    return [row.asdict() for row in run(g, query_name, **bindings)]


def paged_rows(g, query_name, limit, offset, **bindings):
    # El constructor solo admite enteros validados; ningún fragmento de usuario se concatena.
    if type(limit) is not int or type(offset) is not int or not 1 <= limit <= 1000 or not 0 <= offset <= 1000000:
        raise ValueError("Paginación inválida")
    query = prepareQuery(source(query_name) + f"\nLIMIT {limit}\nOFFSET {offset}")
    return [row.asdict() for row in g.query(query, initBindings={k: v for k, v in bindings.items() if v is not None})]


def value(term):
    if isinstance(term, Literal):
        converted = term.toPython()
        from decimal import Decimal
        from datetime import date, time
        if isinstance(converted, Decimal):
            return float(converted)
        if isinstance(converted, (date, time)):
            return converted.isoformat()
        return converted
    return str(term)
