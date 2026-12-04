import pytest
from rdflib import Graph, Literal, RDF
from semantic.service.vocabulary import S, ROOT
from semantic.service.queries import rows, run
from semantic.evaluation.queries import Academic, question_list, validate_query, execute_isolated
from semantic.service.validation import DomainError


def test_all_competency_questions_execute_and_reasoning_changes_results(store):
    academic = Academic(store)
    assert len(question_list()) == 15
    for question in question_list():
        result = academic.question(question["id"])
        assert result["tipo"] == "SELECT"
        assert result["elapsedMs"] >= 0
    assert academic.question("pc13", inferred=False)["count"] == 0
    assert academic.question("pc13")["count"] == 2
    assert academic.question("pc07", inferred=False)["count"] == 0
    assert academic.question("pc07")["count"] == 1
    assert academic.question("pc11")["count"] == 3
    assert academic.demonstration("pc12")["diferencia"]


def test_parameterized_search_combines_filters_and_resists_injection(repo):
    assert len(repo.concerts({"nombre": "Aurora", "artista": "Ensamble", "recinto": "Sonora",
                              "fechaDesde": "2099-01-01", "fechaHasta": "2099-12-31",
                              "precioMin": "499", "precioMax": "501", "disponibilidad": "true", "estado": "actuales"})) == 1
    assert repo.concerts({"nombre": '\" } UNION { ?s ?p ?o } #'}) == []
    assert repo.users({"username": '\" } UNION { ?s ?p ?o } #'}) == []
    assert repo.concerts({"estado": "terminados"}) == []
    assert len(repo.concerts({"estado": "anunciados"})) == 1
    assert repo.concerts({"precioMax": "1"}) == []
    page = repo.paginated_users({"page": "2", "pageSize": "1"})
    assert page["total"] == 3
    assert page["items"][0]["username"] == "cliente"
    assert repo.paginated_users({"q": "otro", "pageSize": "1"})["total"] == 1


def test_console_execution_timeout_terminates_worker(store):
    evaluation = Academic(store)
    with pytest.raises(DomainError) as error:
        execute_isolated(evaluation.academic_inferred,
                         'SELECT * WHERE { ?a ?b ?c. ?d ?e ?f. ?g ?h ?i } ORDER BY ?a ?d ?g', timeout=.1)
    assert error.value.status == 408


@pytest.mark.parametrize("query", [
    'SELECT * WHERE { SERVICE <https://example.org/sparql> { ?s ?p ?o } }',
    'SELECT * FROM <file:///etc/passwd> WHERE { ?s ?p ?o }',
    'SELECT * FROM NAMED <https://example.org/data> WHERE { GRAPH ?g { ?s ?p ?o } }',
    'INSERT DATA { <urn:a> <urn:b> <urn:c> }',
    'LOAD <https://example.org/data>',
    'SELECT (<https://example.org/function>(?s) AS ?x) WHERE { ?s ?p ?o }',
])
def test_query_parser_blocks_external_access_and_updates(query):
    with pytest.raises(DomainError):
        validate_query(query)


@pytest.mark.parametrize("query,kind", [
    ('SELECT ?s WHERE { ?s a <http://sonora.local/conciertos#Evento> }', 'SELECT'),
    ('ASK { ?s a <http://sonora.local/conciertos#Evento> }', 'ASK'),
    ('CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o } LIMIT 3', 'CONSTRUCT'),
    ('DESCRIBE <http://sonora.local/conciertos#concierto_demo>', 'DESCRIBE'),
    ('SELECT ("SERVICE FROM INSERT" AS ?texto) WHERE {}', 'SELECT'),
    ('SELECT * WHERE { ?s ?p ?o }', 'SELECT'),
])
def test_console_executes_read_queries_on_sanitized_graph(store, query, kind):
    result = execute_isolated(Academic(store).academic_inferred, query)
    assert result["tipo"] == kind
    assert result["count"] >= 1
    if query == 'SELECT * WHERE { ?s ?p ?o }':
        assert result["count"] == 200 and result["truncated"] is True


def test_public_projection_excludes_private_values_and_identifiers(store):
    private = store.snapshot.data
    evaluation = Academic(store)
    for projected in (evaluation.public, evaluation.academic_explicit, evaluation.academic_inferred):
        assert not list(projected.triples((None, S.password, None)))
        assert not list(projected.triples((None, S.correo, None)))
        assert not list(projected.triples((None, S.username, None)))
        text = projected.serialize(format="turtle")
        for subject, predicate, value in private:
            if predicate in (S.password, S.correo, S.telefono):
                assert str(value) not in text
        assert 'usuario_cliente' not in text
