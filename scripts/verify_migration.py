"""Auditoría histórica independiente; nunca se importa desde el servidor."""
import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rdflib import RDF
from scripts.migrate_xml_to_rdf import migrate
from semantic.service.vocabulary import S, graph
from semantic.service.graph_store import atomic_write


def verify(source, knowledge):
    source, knowledge = Path(source), Path(knowledge)
    before = hashlib.sha256(knowledge.read_bytes()).hexdigest()
    with tempfile.TemporaryDirectory(prefix="sonora-migration-audit-") as temporary:
        expected_path = Path(temporary) / "expected.ttl"
        migration = migrate(source, expected_path)
        expected = graph().parse(expected_path, format="turtle")
        actual = graph().parse(knowledge, format="turtle")
        missing = expected - actual
        counts = {name: len(set(actual.subjects(RDF.type, cls))) for name, cls in
                  (("conciertos", S.Concierto), ("categorias", S.Boleto), ("compras", S.Compra),
                   ("artistas", S.Artista), ("recintos", S.Recinto))}
        counts["usuarios"] = len(set(actual.subjects(S.rol, None)))
        report = {"status": "verified" if not missing else "failed",
                  "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                  "knowledge_sha256": before, "original_records": migration["original"],
                  "current_records": counts, "normalized_original_triples": len(expected),
                  "current_explicit_triples": len(actual), "missing_original_triples": len(missing),
                  "additional_current_triples": len(actual - expected),
                  "invalid_references": migration["invalid_references"],
                  "fields_checked": "Todos los hechos normalizados: identificadores, perfiles, hashes, precios, fechas, imágenes, inventario y relaciones."}
    if hashlib.sha256(knowledge.read_bytes()).hexdigest() != before:
        raise RuntimeError("La base RDF cambió durante la auditoría; no se modificó ni se sobrescribió.")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="XML histórico o su respaldo privado.")
    parser.add_argument("--knowledge", type=Path, required=True, help="Base RDF que se verifica sin escribirla.")
    parser.add_argument("--report", type=Path)
    arguments = parser.parse_args()
    if arguments.report and arguments.report.resolve() in (arguments.source.resolve(), arguments.knowledge.resolve()):
        parser.error("El informe debe guardarse en un archivo distinto de los datos auditados.")
    report = verify(arguments.source, arguments.knowledge)
    if arguments.report:
        atomic_write(arguments.report, json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps(report, ensure_ascii=True, indent=2))
    sys.exit(0 if report["status"] == "verified" else 1)
