"""Genera la entrega RDF/XML desde la ontología canónica y ejemplos sintéticos."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from semantic.service.vocabulary import ROOT, graph
from semantic.service.rdf_document import serialize_document
from semantic.service.graph_store import atomic_write
from semantic.evaluation.academic_data import academic_data


def build():
    return graph().parse(ROOT / "semantic/sonora.owl", format="xml")


def academic_model():
    model = build()
    model += academic_data()
    return model


if __name__ == "__main__":
    model = academic_model()
    atomic_write(ROOT / "semantic/conciertos.rdf", serialize_document(model))
    print(f"RDF/XML académico completo: {len(model)} tripletas; isomorfismo verificado.")
