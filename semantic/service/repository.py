from datetime import datetime, timedelta
from decimal import Decimal
from uuid import uuid4

from rdflib import Literal, RDF, XSD
from .vocabulary import S, USER_FIELDS, individual, resource, stable_id
from .queries import rows, run, value, paged_rows
from .validation import (DomainError, now, integer, money, text, event_values,
                         set_literal, set_event_time)


def json_rows(g, query_name, **bindings):
    return [{k: value(v) for k, v in row.items()} for row in rows(g, query_name, **bindings)]


def lookup(g, subject):
    return {str(row["predicate"]): row["object"] for row in rows(g, "recurso", subject=subject)}


def get_value(g, subject, predicate):
    return lookup(g, subject).get(str(predicate))


def exists(g, subject, predicate=None, object=None):
    return bool(run(g, "existe", subject=subject, predicate=predicate, object=object))


def related_named(g, cls, kind, name):
    existing = rows(g, "entidad_por_nombre", resourceClass=cls, wantedName=Literal(name.strip()))
    if existing:
        return existing[0]["subject"]
    identifier = stable_id(kind, name)
    subject = individual(g, kind, identifier, cls)
    # El mismo nombre normalizado conserva identidad; no se reescribe la etiqueta compartida.
    if not exists(g, subject, S.nombre):
        set_literal(g, subject, "nombre", name)
    return subject


def require_actor(g, actor_id, role=None):
    results = json_rows(g, "usuarios", wantedId=Literal(str(actor_id)))
    if not results:
        raise DomainError("Debes iniciar sesión.", 401)
    user = results[0]
    # Solo s:rol explícito en la ABox concede privilegios.
    explicit_role = str(get_value(g, resource("usuario", actor_id), S.rol))
    user["rol"] = explicit_role
    if role and explicit_role != role:
        raise DomainError("No tienes permisos para realizar esta acción.", 403)
    return user


class Repository:
    def __init__(self, store):
        self.store = store

    def tickets(self, g, concert, *, inferred=False, **filters):
        return json_rows(g, "boletos" if inferred else "boletos_explicitos", concert=concert, **filters)

    def concerts(self, params=None, g=None, *, inferred=None):
        params = params or {}
        inferred = g is None if inferred is None else inferred
        g = g if g is not None else self.store.snapshot.inferred
        bindings = {"now": Literal(now(), datatype=XSD.dateTime), "sort": Literal(params.get("orden", "nombre"))}
        mapping = {"id": "wantedId", "nombre": "name", "artista": "artist", "recinto": "venue", "estado": "state"}
        if params.get("q"):
            bindings["search"] = Literal(text(params["q"], 0, 120))
        for source, target in mapping.items():
            if params.get(source):
                bindings[target] = Literal(str(params[source]))
        for source, target in (("fechaDesde", "dateFrom"), ("fechaHasta", "dateTo")):
            if params.get(source):
                from datetime import date
                try:
                    bindings[target] = Literal(date.fromisoformat(params[source]), datatype=XSD.date)
                except ValueError:
                    raise DomainError("Filtro de fecha inválido.")
        for source, target in (("precioMin", "minPrice"), ("precioMax", "maxPrice")):
            if params.get(source) not in (None, ""):
                bindings[target] = Literal(money(params[source]), datatype=XSD.decimal)
        if params.get("disponibilidad") in ("true", "false"):
            bindings["available"] = Literal(params["disponibilidad"] == "true")
        result = json_rows(g, "conciertos" if inferred else "conciertos_explicitos", **bindings)
        for item in result:
            item.pop("concierto", None)
            item["boletos"] = self.tickets(g, resource("concierto", item["id"]), inferred=inferred)
            for ticket in item["boletos"]:
                ticket.pop("boleto", None)
            for field in ("fecha", "hora", "descripcion", "imagen"):
                item.setdefault(field, "")
        return result

    def concert(self, identifier, g=None, *, inferred=None):
        result = self.concerts({"id": identifier}, g, inferred=inferred)
        if not result:
            raise DomainError("Evento no encontrado.", 404)
        return result[0]

    def catalog(self, actor_id):
        snap = self.store.snapshot
        require_actor(snap.data, actor_id, "admin")
        return {"actuales": self.concerts({"estado": "reportables"}, snap.inferred, inferred=True),
                "proximos": self.concerts({"estado": "anunciados"}, snap.inferred, inferred=True),
                "compras": self.purchases(actor_id, g=snap.inferred)}

    def users(self, params=None, g=None):
        params = params or {}
        g = g if g is not None else self.store.snapshot.inferred
        return json_rows(g, "usuarios", wantedId=Literal(params["id"]) if params.get("id") else None,
                         wantedUsername=Literal(params["username"]) if params.get("username") else None,
                         search=Literal(params["q"]) if params.get("q") else None)

    def credentials(self, identifier=None, username=None):
        result = json_rows(self.store.snapshot.data, "credenciales",
                           wantedId=Literal(identifier) if identifier else None,
                           wantedUsername=Literal(username) if username else None)
        return result[0] if result else None

    def paginated_users(self, params):
        page_size = integer(params.get("pageSize", 10), 0, 1000)
        page = integer(params.get("page", 1), 1, 100000)
        if page_size and (page - 1) * page_size > 1000000:
            raise DomainError("Paginación fuera de rango.")
        binding = {"search": Literal(params["q"]) if params.get("q") else None}
        g = self.store.snapshot.inferred
        total = int(rows(g, "usuarios_conteo", **binding)[0]["total"])
        if page_size == 0:
            items = self.users(params, g)
        else:
            items = [{k: value(v) for k, v in row.items()} for row in paged_rows(g, "usuarios", page_size, (page - 1) * page_size, **binding)]
        for item in items:
            item.pop("usuario", None)
        return {"items": items, "total": total}

    def purchases(self, actor_id, params=None, g=None):
        params = params or {}
        g = g if g is not None else self.store.snapshot.inferred
        actor = require_actor(self.store.snapshot.data if g is self.store.snapshot.inferred else g, actor_id)
        bindings = {"wantedId": Literal(params["id"]) if params.get("id") else None,
                    "buyerId": Literal(actor_id) if actor["rol"] != "admin" else (Literal(params["usuarioId"]) if params.get("usuarioId") else None),
                    "concertId": Literal(params["conciertoId"]) if params.get("conciertoId") else None}
        for source, target in (("fechaDesde", "dateFrom"), ("fechaHasta", "dateTo")):
            if params.get(source):
                try:
                    moment = datetime.fromisoformat(params[source].replace("Z", "+00:00"))
                    if moment.tzinfo is None:
                        from .validation import local_zone
                        moment = moment.replace(tzinfo=local_zone())
                    if source == "fechaHasta" and len(params[source]) == 10:
                        moment += timedelta(days=1, microseconds=-1)
                    bindings[target] = Literal(moment, datatype=XSD.dateTime)
                except ValueError:
                    raise DomainError("Filtro de historial inválido.")
        result = json_rows(g, "compras", **bindings)
        for item in result:
            item.pop("compra", None)
            item["nombreComprador"] = " ".join(str(item.get(f) or "") for f in ("nombre", "apellidoPaterno", "apellidoMaterno")).strip() or item["username"]
            for field in ("correo", "telefono", "fecha", "hora"):
                item.setdefault(field, "")
        return result

    def save_user(self, payload, actor_id=None, identifier=None, bootstrap=False):
        def operation(g):
            old = None
            if identifier:
                actor = require_actor(g, actor_id)
                if actor["rol"] != "admin" and actor_id != identifier:
                    raise DomainError("Solo puedes modificar tu perfil.", 403)
                existing = self.users({"id": identifier}, g)
                if not existing:
                    raise DomainError("Usuario no encontrado.", 404)
                old = existing[0]
                role = payload.get("rol", old["rol"]) if actor["rol"] == "admin" else old["rol"]
            else:
                role = payload.get("rol", "usuario")
                if role == "admin" and not bootstrap:
                    require_actor(g, actor_id, "admin")
            if role not in ("admin", "usuario") and (not old or role != old["rol"]):
                raise DomainError("Selecciona un rol válido.")
            data = {**(old or {}), **payload, "rol": role}
            import re
            if not re.fullmatch(r"[A-Za-z0-9_.-]{3,30}", str(data.get("username", ""))):
                raise DomainError("Nombre de usuario inválido.")
            if bool(run(g, "usuario_duplicado", username=Literal(data["username"]),
                        correo=Literal(data["correo"]) if data.get("correo") else None,
                        excluded=Literal(identifier) if identifier else None)):
                raise DomainError("Ese usuario o correo ya está registrado.", 409)
            subject = resource("usuario", identifier) if identifier else individual(g, "usuario", str(uuid4()), S.Usuario)
            uid = str(get_value(g, subject, S.id))
            if old and old["rol"] != "admin" and role == "admin":
                self.remove_user_purchases(g, uid)
            for cls in (S.Usuario, S.Cliente, S.Administrador):
                g.remove((subject, RDF.type, cls))
            g.add((subject, RDF.type, S.Administrador if role == "admin" else S.Cliente if role == "usuario" else S.Usuario))
            for field in USER_FIELDS:
                if field in data:
                    set_literal(g, subject, field, data[field])
            if not exists(g, subject, S.password):
                raise DomainError("La contraseña es obligatoria.")
            return uid
        identifier = self.store.transact(operation)
        result = self.users({"id": identifier})[0]
        result.pop("usuario", None)
        return result

    def save_concert(self, payload, actor_id, identifier=None):
        def operation(g):
            require_actor(g, actor_id, "admin")
            old = self.concert(identifier, g) if identifier else None
            values = event_values({**(old or {}), **payload})
            tickets = payload.get("boletos", (old or {}).get("boletos", []))
            if not isinstance(tickets, list) or not tickets or len(tickets) > 50:
                raise DomainError("Agrega entre 1 y 50 categorías de boletos.")
            uid = identifier or str(uuid4())
            subject = individual(g, "concierto", uid, S.Concierto)
            for field in ("nombre", "descripcion", "imagen"):
                set_literal(g, subject, field, values[field])
            set_event_time(g, subject, values)
            g.set((subject, S.esInterpretadoPor, related_named(g, S.Artista, "artista", values["artista"])))
            g.set((subject, S.seRealizaEn, related_named(g, S.Recinto, "recinto", values["lugar"])))
            previous = {t["id"]: t for t in (old or {}).get("boletos", [])}
            by_type = {t["tipo"]: t["id"] for t in previous.values()}
            retained, names = set(), set()
            for ticket in tickets:
                name = text(ticket.get("tipo"), 1, 50)
                if name.casefold() in names:
                    raise DomainError("No puedes repetir el tipo de boleto.")
                names.add(name.casefold())
                tid = ticket.get("id") or by_type.get(name) or stable_id("boleto", uid, name)
                if ticket.get("id") and tid not in previous:
                    raise DomainError("La categoría no pertenece al concierto.")
                if tid in retained:
                    raise DomainError("Categoría repetida.")
                retained.add(tid)
                node = resource("boleto", tid)
                if tid in previous and previous[tid]["tipo"] != name and exists(g, None, S.adquiereBoleto, node):
                    raise DomainError("No puedes renombrar una categoría con ventas.")
                individual(g, "boleto", tid, S.Boleto)
                g.add((subject, S.tieneBoleto, node))
                set_literal(g, node, "tipo", name)
                set_literal(g, node, "precio", money(ticket.get("precio")))
                set_literal(g, node, "disponibles", integer(ticket.get("disponibles")))
            for tid in previous.keys() - retained:
                node = resource("boleto", tid)
                if exists(g, None, S.adquiereBoleto, node):
                    raise DomainError("No puedes eliminar categorías que tienen ventas.", 409)
                g.remove((subject, S.tieneBoleto, node))
                g.remove((node, None, None))
            return uid
        uid = self.store.transact(operation)
        return self.concert(uid)

    def purchase(self, identifier, actor_id, g):
        result = self.purchases(actor_id, {"id": identifier}, g)
        if not result:
            if exists(g, resource("compra", identifier)):
                raise DomainError("Solo puedes acceder a tus propias compras.", 403)
            raise DomainError("Compra no encontrada.", 404)
        return result[0]

    def change_stock(self, g, ticket, amount):
        stock = integer(get_value(g, ticket, S.disponibles), maximum=1000000000)
        if stock + amount < 0:
            raise DomainError("No hay suficientes boletos disponibles.", 409)
        set_literal(g, ticket, "disponibles", stock + amount)

    def save_purchase(self, payload, actor_id, identifier=None):
        def operation(g):
            require_actor(g, actor_id, None if identifier else "usuario")
            old = self.purchase(identifier, actor_id, g) if identifier else None
            # Validación previa sobre evento anterior: no se trasladan compras de eventos terminados.
            if old and self.concert(old["conciertoId"], g)["estado"] == "terminados":
                raise DomainError("No se pueden editar compras de un evento terminado.")
            concert = self.concert(str(payload.get("conciertoId", "")), g)
            if concert["estado"] != "actuales":
                raise DomainError("Solo se permite comprar en eventos actuales.")
            cnode = resource("concierto", concert["id"])
            matched = self.tickets(g, cnode, ticketType=Literal(str(payload.get("tipoBoleto", ""))))
            if not matched:
                raise DomainError("El tipo de boleto seleccionado no existe.")
            tnode = resource("boleto", matched[0]["id"])
            quantity = integer(payload.get("cantidad"), 1)
            if old:
                old_ticket = get_value(g, resource("compra", identifier), S.adquiereBoleto)
                self.change_stock(g, old_ticket, old["cantidad"])
            self.change_stock(g, tnode, -quantity)
            uid = identifier or str(uuid4())
            subject = individual(g, "compra", uid, S.Compra)
            g.set((subject, S.realizadaPor, resource("usuario", old["usuarioId"] if old else actor_id)))
            g.set((subject, S.correspondeAConcierto, cnode))
            g.set((subject, S.adquiereBoleto, tnode))
            set_literal(g, subject, "cantidad", quantity)
            if not old:
                set_literal(g, subject, "fechaCompra", now().isoformat())
            return uid
        uid = self.store.transact(operation)
        return self.purchases(actor_id, {"id": uid})[0]

    def remove_user_purchases(self, g, identifier):
        # Consulta dirigida por cliente, no filtrado de una colección completa.
        for row in rows(g, "compras", buyerId=Literal(identifier)):
            subject = row["compra"]
            concert = self.concert(str(row["conciertoId"]), g)
            if concert["estado"] != "terminados":
                self.change_stock(g, get_value(g, subject, S.adquiereBoleto), int(row["cantidad"]))
            g.remove((subject, None, None))

    def delete(self, kind, identifier, actor_id):
        def operation(g):
            actor = require_actor(g, actor_id, "admin" if kind in ("concierto", "usuario") else None)
            subject = resource(kind, identifier)
            if not exists(g, subject):
                raise DomainError("Registro no encontrado.", 404)
            if kind == "concierto":
                if exists(g, None, S.correspondeAConcierto, subject):
                    raise DomainError("Este concierto tiene ventas y no se puede cancelar; solo modificar.", 409)
                for ticket in self.tickets(g, subject):
                    g.remove((resource("boleto", ticket["id"]), None, None))
            elif kind == "compra":
                purchase = self.purchase(identifier, actor_id, g)
                # La cancelación explícita conserva la devolución del sistema anterior, incluso pasada la fecha.
                self.change_stock(g, get_value(g, subject, S.adquiereBoleto), purchase["cantidad"])
            elif kind == "usuario":
                if actor_id == identifier:
                    raise DomainError("No puedes eliminar tu propia cuenta.")
                self.remove_user_purchases(g, identifier)
            else:
                raise DomainError("Recurso desconocido.", 404)
            g.remove((subject, None, None))
        self.store.transact(operation)

    def report(self, identifier, actor_id):
        snap = self.store.snapshot
        require_actor(snap.data, actor_id, "admin")
        concert = self.concert(identifier, snap.inferred, inferred=True)
        if concert["proximamente"]:
            raise DomainError("Los eventos próximos todavía no tienen reporte de ventas.")
        cnode = resource("concierto", identifier)
        zones = json_rows(snap.inferred, "ventas_concierto", concert=cnode)
        for zone in zones:
            zone.pop("boleto", None)
        totals = json_rows(snap.inferred, "resumen_ventas", concert=cnode)[0]
        import math
        days = math.ceil((datetime.fromisoformat(concert["inicio"]) - now()).total_seconds() / 86400)
        return {"evento": {f: concert[f] for f in ("id", "nombre", "fecha", "hora")},
                **totals, "diasRestantes": days, "zonas": zones}
