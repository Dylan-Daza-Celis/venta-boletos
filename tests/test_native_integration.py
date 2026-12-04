import re
import subprocess
from dataclasses import replace

from rdflib import RDF, Literal
from semantic.service.vocabulary import ROOT, S, graph, resource
from semantic.service.queries import run
from semantic.service.public_model import rdf_model
from semantic.service.repository import Repository
from semantic.service.validation import DomainError
import pytest


def test_normal_catalog_search_needs_inferred_events_and_participants(repo):
    assert len(repo.concerts({"q": "Noches"})) == 1
    assert len(repo.concerts({"q": "Ensamble"})) == 2
    assert len(repo.concerts({"q": "Foro Sonora"})) == 2
    # Exactamente la consulta de producción contra un grafo sin inferencias.
    assert repo.concerts({"q": "Aurora"}, repo.store.snapshot.explicit, inferred=True) == []
    assert len(list(run(repo.store.snapshot.inferred, "boletos", concert=S.concierto_demo))) == 1
    assert len(list(run(repo.store.snapshot.explicit, "boletos", concert=S.concierto_demo))) == 0
    # Se retira solamente la clasificación equivalente para aislar su efecto en Próximamente.
    without_announced = graph()
    without_announced += repo.store.snapshot.inferred
    without_announced.remove((None, RDF.type, S.ConciertoAnunciado))
    assert len(repo.concerts({"estado": "anunciados"})) == 1
    assert repo.concerts({"estado": "anunciados"}, without_announced, inferred=True) == []


def test_reasoner_runs_once_per_change_and_never_for_read_queries(store, monkeypatch):
    from semantic.service import graph_store
    calls = []
    actual_expand = graph_store.expand

    def recording_expand(ontology, data):
        calls.append(len(data))
        return actual_expand(ontology, data)

    monkeypatch.setattr(graph_store, "expand", recording_expand)
    initial_graph = store.snapshot.inferred
    repo = Repository(store)
    for _ in range(2):
        repo.concerts({"q": "Aurora"})
        repo.users({"q": "cliente"})
        repo.purchases("cliente")
    assert calls == []
    assert store.snapshot.inferred is initial_graph
    event = repo.concert("anuncio_demo")
    event.update(proximamente=False, fecha="2099-12-12", hora="21:00")
    repo.save_concert(event, "admin", "anuncio_demo")
    assert len(calls) == 1
    assert repo.concerts({"estado": "anunciados"}) == []
    assert len(repo.concerts({"estado": "actuales"})) == 2
    assert (S.concierto_anuncio_demo, RDF.type, S.ConciertoAnunciado) not in store.snapshot.inferred
    assert not list(store.snapshot.data.triples((None, RDF.type, S.Evento)))
    assert not hasattr(store.snapshot, 'academic_inferred')


def test_runtime_uses_rdf_without_academic_imports_or_xml_fallback():
    for filename in ('src/app.js', 'server.js', 'semantic/service/main.py', 'semantic/service/graph_store.py'):
        content = (ROOT / filename).read_text(encoding='utf-8')
        assert 'database.xml' not in content and 'XMLParser' not in content
        assert 'from .academic' not in content and 'from .evaluation' not in content
    assert not (ROOT / 'public/semantica.html').exists()
    assert not (ROOT / 'public/semantica.js').exists()
    assert not (ROOT / 'public/semantica.css').exists()


def test_finished_events_use_the_original_listing_and_reject_new_purchases(repo):
    event = repo.save_concert({"nombre": "Concierto terminado", "artista": "Artista de prueba", "lugar": "Foro de prueba",
                              "fecha": "2020-01-01", "hora": "20:00", "proximamente": False,
                              "boletos": [{"tipo": "General", "precio": 100, "disponibles": 5}]}, "admin")
    assert event['estado'] == 'terminados'
    assert [item['id'] for item in repo.concerts({'estado': 'terminados'})] == [event['id']]
    with pytest.raises(DomainError):
        repo.save_purchase({'conciertoId': event['id'], 'tipoBoleto': 'General', 'cantidad': 1}, 'cliente')
    assert repo.concert(event['id'])['boletos'][0]['disponibles'] == 5
    assert repo.report(event['id'], 'admin')['totalVentas'] == 0


def test_original_design_and_account_pages_are_preserved():
    base = 'aa05c288999a029637cc894fed828f24515aed1c'
    reference = subprocess.run(['git', 'show', base + ':public/index.html'], cwd=ROOT, capture_output=True)
    if reference.returncode:
        import pytest
        pytest.skip('La copia superficial no contiene el commit de referencia visual.')
    original = reference.stdout.decode('utf-8').replace('\r\n', '\n')
    current = (ROOT / 'public/index.html').read_text(encoding='utf-8')
    assert re.search(r'<style>(.*?)</style>', current, re.S).group(1) == re.search(r'<style>(.*?)</style>', original, re.S).group(1)
    assert re.search(r'<header>(.*?)</header>', current, re.S).group(1) == re.search(r'<header>(.*?)</header>', original, re.S).group(1)
    for name in ('login.html', 'profile.html', 'admin-register.html'):
        source = subprocess.check_output(['git', 'show', base + ':public/' + name], cwd=ROOT).decode('utf-8').replace('\r\n', '\n')
        assert (ROOT / 'public' / name).read_text(encoding='utf-8') == source
    assert current.count('id="concert-search"') == 1
    assert 'id="semantic-search"' not in current and '/api/semantica' not in current
    assert 'id="purchase-event-filter"' in current and 'id="user-search"' in current
