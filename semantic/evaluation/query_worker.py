"""Proceso efímero de lectura: solo recibe el grafo académico sanitizado."""
import json
import sys
from time import perf_counter

from rdflib import Graph
import rdflib.plugins.sparql as sparql
from .queries import validate_query, result_json


def main():
    sparql.SPARQL_LOAD_GRAPHS = False
    try:
        payload = json.load(sys.stdin)
        query = validate_query(payload["query"])
        g = Graph().parse(data=payload["graph"], format="turtle")
        started = perf_counter()
        result = result_json(g.query(query))
        result["queryElapsedMs"] = round((perf_counter() - started) * 1000, 3)
    except Exception as error:
        result = {"error": str(error)}
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
