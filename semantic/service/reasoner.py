from time import perf_counter
from owlrl import DeductiveClosure, RDFS_OWLRL_Semantics
from .vocabulary import graph


def expand(ontology, data):
    started = perf_counter()
    explicit = graph()
    for source in (ontology, data):
        for triple in source:
            explicit.add(triple)
    inferred = graph()
    inferred += explicit
    DeductiveClosure(
        RDFS_OWLRL_Semantics, rdfs_closure=True,
        axiomatic_triples=False, datatype_axioms=False,
    ).expand(inferred)
    delta = inferred - explicit
    return explicit, inferred, delta, round((perf_counter() - started) * 1000, 3)
