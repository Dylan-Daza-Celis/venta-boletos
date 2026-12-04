"""Evidencias reproducibles, sin valores privados, sobre la base RDF local."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from semantic.service.graph_store import GraphStore, atomic_write
from semantic.evaluation.queries import Academic, question_list
from semantic.service.vocabulary import ROOT


def collect():
    store = GraphStore()
    try:
        academic = Academic(store)
        report = {"resumen": academic.summary(), "preguntas": [], "demostraciones": []}
        for item in question_list():
            result = academic.question(item["id"])
            plain = academic.question(item["id"], inferred=False)
            report["preguntas"].append({"id": item["id"], "pregunta": item["pregunta"],
                                        "conceptos": item["conceptos"], "propiedades": item["propiedades"],
                                        "razonamiento": item["requiereRazonamiento"], "esperado": item["esperado"],
                                        "filasExplicitas": plain["count"], "filasInferidas": result["count"],
                                        "tiempoMs": result["elapsedMs"]})
        for identifier in ("pc02", "pc07", "pc10", "pc11", "pc12", "pc13"):
            demo = academic.demonstration(identifier)
            report["demostraciones"].append({"id": identifier, "axiomas": demo["axiomas"],
                                            "sinInferencias": demo["sinRazonamiento"]["count"],
                                            "conInferencias": demo["conRazonamiento"]["count"],
                                            "nuevos": len(demo["diferencia"])})
        atomic_write(ROOT / "docs" / "resultados-semanticos.json", json.dumps(report, ensure_ascii=False, indent=2))
        lines = ["# Preguntas de competencia", "", "Resultados obtenidos sobre la proyección académica local sanitizada. PC05 usa la fecha real de ejecución; PC06 usa presupuesto 1000. Los filtros opcionales restantes quedan abiertos.", ""]
        for item, result in zip(question_list(), report["preguntas"]):
            lines.extend([f"## {item['id'].upper()} · {item['pregunta']}", "",
                          f"Conceptos: {item['conceptos']}. Propiedades: {item['propiedades']}.", "",
                          f"Esperado: {item['esperado']}", "",
                          "```sparql", item["consulta"].strip(), "```", "",
                          f"Resultado real: **{result['filasInferidas']} filas** con razonamiento; **{result['filasExplicitas']}** sin razonamiento. Tiempo: {result['tiempoMs']} ms. Razonamiento requerido: {'sí' if item['requiereRazonamiento'] else 'no'}.", ""])
        lines.extend(["PC10 utiliza IRIs académicas efímeras, seleccionables desde los resultados; nunca las IRIs privadas de usuarios. PC13 consulta directamente `a s:Evento`, sin rutas que sustituyan al razonador.", "",
                      "PC15 expresa ausencia en el grafo consultado. Bajo mundo abierto no implica que el concierto carezca lógicamente de compras en todas las fuentes posibles.", ""])
        atomic_write(ROOT / "docs" / "preguntas-competencia.md", "\n".join(lines))
        print(json.dumps(report, ensure_ascii=True, indent=2))
    finally:
        store.close()


if __name__ == "__main__":
    collect()
