from concurrent.futures import ThreadPoolExecutor
import pytest
from rdflib import Literal, RDF
from semantic.service.vocabulary import S, resource
from semantic.service.graph_store import GraphStore
from semantic.service.repository import Repository
from semantic.service.validation import DomainError, set_literal
from .conftest import user_data


def test_purchase_edit_cancel_and_current_price_report(repo, purchase_payload):
    before = repo.concert("demo")["boletos"][0]["disponibles"]
    purchase = repo.save_purchase(purchase_payload, "cliente")
    assert repo.concert("demo")["boletos"][0]["disponibles"] == before - 2
    assert repo.purchases("otro") == []
    with pytest.raises(DomainError) as failure:
        repo.save_purchase(purchase_payload, "otro", purchase["id"])
    assert failure.value.status == 403
    repo.save_purchase({**purchase_payload, "cantidad": 4}, "cliente", purchase["id"])
    assert repo.concert("demo")["boletos"][0]["disponibles"] == before - 4
    report = repo.report("demo", "admin")
    assert report["totalVentas"] == 4
    assert report["ingresos"] == 2000
    assert report["zonas"][0]["capacidad"] == before
    concert = repo.concert("demo")
    concert["boletos"][0]["precio"] = 600
    concert["boletos"][0]["disponibles"] = 1  # Existencias restantes; no se comparan con ventas históricas.
    repo.save_concert(concert, "admin", "demo")
    assert repo.report("demo", "admin")["ingresos"] == 2400
    repo.delete("compra", purchase["id"], "cliente")
    assert repo.concert("demo")["boletos"][0]["disponibles"] == 5
    assert repo.purchases("cliente") == []


def test_overselling_and_failure_leave_graph_and_file_unchanged(repo, purchase_payload):
    original = repo.store.path.read_bytes()
    snapshot = repo.store.snapshot
    with pytest.raises(DomainError):
        repo.save_purchase({**purchase_payload, "cantidad": 51}, "cliente")
    assert repo.store.snapshot is snapshot
    assert repo.store.path.read_bytes() == original
    assert repo.purchases("cliente") == []


def test_atomic_persistence_failure_rolls_back(repo, purchase_payload, monkeypatch):
    original = repo.store.path.read_bytes()
    snapshot = repo.store.snapshot
    def failing_replace(*args):
        raise OSError("Fallo de disco simulado en una base temporal")
    monkeypatch.setattr("semantic.service.graph_store.os.replace", failing_replace)
    with pytest.raises(OSError):
        repo.save_purchase(purchase_payload, "cliente")
    assert repo.store.snapshot is snapshot
    assert repo.store.path.read_bytes() == original


def test_concurrent_last_ticket_is_sold_once(repo, purchase_payload):
    concert = repo.concert("demo")
    concert["boletos"][0]["disponibles"] = 1
    repo.save_concert(concert, "admin", "demo")
    def buy(buyer):
        try:
            repo.save_purchase({**purchase_payload, "cantidad": 1}, buyer)
            return "success"
        except DomainError:
            return "rejected"
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(buy, ("cliente", "otro")))
    assert sorted(results) == ["rejected", "success"]
    assert repo.concert("demo")["boletos"][0]["disponibles"] == 0
    assert repo.report("demo", "admin")["totalVentas"] == 1


def test_delete_user_and_promotion_cancel_purchases_atomically(repo, purchase_payload):
    repo.save_purchase(purchase_payload, "cliente")
    repo.delete("usuario", "cliente", "admin")
    assert repo.users({"id": "cliente"}) == []
    assert repo.concert("demo")["boletos"][0]["disponibles"] == 50
    repo.save_purchase(purchase_payload, "otro")
    repo.save_user({"rol": "admin"}, "admin", "otro")
    assert repo.purchases("admin") == []
    assert repo.concert("demo")["boletos"][0]["disponibles"] == 50
    assert (resource("usuario", "otro"), RDF.type, S.Cliente) not in repo.store.snapshot.inferred


def test_admin_cannot_buy_and_client_cannot_manage(repo, purchase_payload):
    with pytest.raises(DomainError):
        repo.save_purchase(purchase_payload, "admin")
    with pytest.raises(DomainError):
        repo.save_concert(repo.concert("demo"), "cliente", "demo")
    with pytest.raises(DomainError):
        repo.delete("usuario", "admin", "admin")
    with pytest.raises(DomainError):
        repo.save_purchase({**purchase_payload, "conciertoId": "anuncio_demo"}, "cliente")


def test_sold_categories_cannot_be_removed_and_ids_survive_edits(repo, purchase_payload):
    repo.save_purchase(purchase_payload, "cliente")
    event = repo.concert("demo")
    tid = event["boletos"][0]["id"]
    event["nombre"] = "Nombre modificado"
    repo.save_concert(event, "admin", "demo")
    assert repo.concert("demo")["boletos"][0]["id"] == tid
    with pytest.raises(DomainError):
        repo.save_concert({**event, "boletos": [{"tipo": "Nueva", "precio": 1, "disponibles": 1}]}, "admin", "demo")
    with pytest.raises(DomainError) as failure:
        repo.delete("concierto", "demo", "admin")
    assert failure.value.status == 409


def test_persistence_restart_and_writer_exclusion(repo, purchase_payload):
    repo.save_purchase(purchase_payload, "cliente")
    with pytest.raises(RuntimeError):
        GraphStore(repo.store.path)
    repo.store.close()
    restarted = GraphStore(repo.store.path)
    try:
        other = Repository(restarted)
        assert other.concert("demo")["boletos"][0]["disponibles"] == 48
        assert len(other.purchases("cliente")) == 1
    finally:
        restarted.close()


def test_disjoint_types_and_dangling_references_are_rejected(store):
    snapshot = store.snapshot
    with pytest.raises(DomainError):
        store.transact(lambda g: g.add((resource("usuario", "cliente"), RDF.type, S.Administrador)))
    assert store.snapshot is snapshot
    with pytest.raises(DomainError):
        store.transact(lambda g: g.remove((resource("concierto", "demo"), S.nombre, None)))
    assert store.snapshot is snapshot


def test_inferred_administrator_type_never_grants_privileges(store):
    user = resource("usuario", "cliente")
    def change_type(g):
        g.remove((user, RDF.type, S.Cliente))
        g.add((user, RDF.type, S.Administrador))
    store.transact(change_type)
    repo = Repository(store)
    with pytest.raises(DomainError) as error:
        repo.save_concert(repo.concert("demo"), "cliente", "demo")
    assert error.value.status == 403


def test_purchase_can_move_between_categories_without_losing_stock(repo, purchase_payload):
    event = repo.concert("demo")
    event["boletos"].append({"tipo": "VIP", "precio": 900, "disponibles": 4})
    repo.save_concert(event, "admin", "demo")
    purchase = repo.save_purchase(purchase_payload, "cliente")
    repo.save_purchase({**purchase_payload, "tipoBoleto": "VIP", "cantidad": 3}, "cliente", purchase["id"])
    stock = {t["tipo"]: t["disponibles"] for t in repo.concert("demo")["boletos"]}
    assert stock == {"General": 50, "VIP": 1}


def test_application_rebuilds_announcement_inference_and_preserves_related_ids(repo):
    event = repo.concert("anuncio_demo")
    before_artist = repo.store.snapshot.data.value(resource("concierto", "anuncio_demo"), S.esInterpretadoPor)
    before_venue = repo.store.snapshot.data.value(resource("concierto", "anuncio_demo"), S.seRealizaEn)
    assert (resource("concierto", "anuncio_demo"), RDF.type, S.ConciertoAnunciado) in repo.store.snapshot.inferred
    event.update(proximamente=False, fecha="2099-12-12", hora="21:00")
    repo.save_concert(event, "admin", "anuncio_demo")
    assert (resource("concierto", "anuncio_demo"), RDF.type, S.ConciertoAnunciado) not in repo.store.snapshot.inferred
    assert repo.store.snapshot.data.value(resource("concierto", "anuncio_demo"), S.esInterpretadoPor) == before_artist
    assert repo.store.snapshot.data.value(resource("concierto", "anuncio_demo"), S.seRealizaEn) == before_venue
