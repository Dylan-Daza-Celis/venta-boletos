"""Migración explícita, idempotente y sin reconstrucción automática al arrancar."""
import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rdflib import RDF
from semantic.service.vocabulary import ROOT, S, USER_FIELDS, graph, individual, resource, stable_id
from semantic.service.validation import set_literal, set_event_time, boolean, local_zone, DomainError
from semantic.service.repository import related_named
from semantic.service.graph_store import GraphStore, WriterLock, atomic_write


def migrate(source, output, report_path=None, force=False):
    source, output = Path(source), Path(output)
    report_path = Path(report_path or output.parent / "migration-report.json")
    checksum = hashlib.sha256(source.read_bytes()).hexdigest()
    if output.exists() and not force:
        if report_path.exists():
            previous = json.loads(report_path.read_text(encoding="utf-8"))
            if previous.get("source_sha256") == checksum and previous.get("output_sha256") == hashlib.sha256(output.read_bytes()).hexdigest():
                return {**previous, "status": "already_migrated"}
        raise DomainError("La base RDF ya existe. No se sobrescribe; usa otra ruta o --force explícitamente.", 409)
    root = ET.parse(source).getroot()
    result = graph()
    concerts = root.findall("conciertos/concierto")
    purchases = root.findall("compras/compra")
    users = root.findall("usuarios/usuario")
    report = {"status": "validating", "source_sha256": checksum,
              "original": {"conciertos": len(concerts), "categorias": sum(len(e.findall('boletos/boleto')) for e in concerts),
                           "compras": len(purchases), "usuarios": len(users)},
              "migrated": {}, "invalid_references": [], "legacy_fields": [], "warnings": [], "errors": []}
    seen = set()

    def identifier(element, kind):
        uid = element.get("id")
        if not uid or (kind, uid) in seen:
            raise DomainError("Identificador ausente o duplicado en " + kind)
        seen.add((kind, uid))
        return uid

    def assert_fields(element, permitted):
        unknown = {child.tag for child in element} - set(permitted)
        if unknown:
            raise DomainError("Campos XML desconocidos; se detiene para evitar pérdida: " + ", ".join(sorted(unknown)))

    usernames, user_ids, concert_ids, ticket_ids = {}, set(), set(), {}
    try:
        for element in users:
            assert_fields(element, USER_FIELDS)
            uid = identifier(element, "usuario")
            role = element.findtext("rol", "usuario")
            cls = S.Administrador if role == "admin" else S.Cliente if role == "usuario" else S.Usuario
            node = individual(result, "usuario", uid, cls)
            for child in element:
                raw = child.text or ""
                if child.tag in ("diaNacimiento", "mesNacimiento", "anioNacimiento") and not raw:
                    report["warnings"].append({"record": uid, "field": child.tag, "message": "Valor numérico vacío conservado como ausencia."})
                    continue
                set_literal(result, node, child.tag, raw)
            if role not in ("admin", "usuario"):
                report["warnings"].append({"record": uid, "field": "rol", "message": "Rol heredado conservado; no concede permisos administrativos."})
            username = element.findtext("username")
            if username in usernames:
                raise DomainError("Username XML duplicado; requiere resolución manual.")
            usernames[username] = uid
            user_ids.add(uid)
        for element in concerts:
            assert_fields(element, ("nombre", "artista", "lugar", "fecha", "hora", "proximamente", "descripcion", "imagen", "boletos", "ticketTipo", "ticketPrecio", "ticketDisponibles"))
            uid = identifier(element, "concierto")
            node = individual(result, "concierto", uid, S.Concierto)
            concert_ids.add(uid)
            values = {child.tag: child.text or "" for child in element if child.tag != "boletos"}
            for field in ("nombre", "descripcion", "imagen"):
                if field in values:
                    set_literal(result, node, field, values[field])
            values["proximamente"] = boolean(values.get("proximamente", "false"))
            set_event_time(result, node, values)
            for field, predicate, cls, kind in (("artista", S.esInterpretadoPor, S.Artista, "artista"), ("lugar", S.seRealizaEn, S.Recinto, "recinto")):
                if not values.get(field):
                    raise DomainError("Artista o recinto ausente en concierto " + uid)
                result.add((node, predicate, related_named(result, cls, kind, values[field])))
            tickets = element.findall("boletos/boleto")
            if not tickets:
                if values.get("ticketTipo"):
                    ticket = ET.Element("boleto")
                    for old, new in (("ticketTipo", "tipo"), ("ticketPrecio", "precio"), ("ticketDisponibles", "disponibles")):
                        ET.SubElement(ticket, new).text = values.get(old, "")
                    tickets = [ticket]
                    report["warnings"].append({"record": uid, "message": "Sin colección: se usa la categoría heredada como única fuente."})
                else:
                    raise DomainError("Concierto sin inventario " + uid)
            for ticket in tickets:
                assert_fields(ticket, ("tipo", "precio", "disponibles"))
                name = ticket.findtext("tipo", "")
                if (uid, name) in ticket_ids:
                    raise DomainError("Categoría XML duplicada en " + uid)
                tid = stable_id("boleto", uid, name)
                tnode = individual(result, "boleto", tid, S.Boleto)
                ticket_ids[(uid, name)] = tid
                for child in ticket:
                    set_literal(result, tnode, child.tag, child.text or "")
                result.add((node, S.tieneBoleto, tnode))
            for field in ("ticketTipo", "ticketPrecio", "ticketDisponibles"):
                if field in values:
                    set_literal(result, node, field, values[field])
                    report["legacy_fields"].append({"record": uid, "field": field, "resolution": "Se conserva como evidencia; prevalece boletos/boleto."})
            legacy = next((t for t in tickets if t.findtext("tipo") == values.get("ticketTipo")), None)
            if legacy is not None and any(values.get(old) not in (None, legacy.findtext(new)) for old, new in (("ticketPrecio", "precio"), ("ticketDisponibles", "disponibles"))):
                report["warnings"].append({"record": uid, "message": "Discrepancia heredada: el inventario actual prevalece, sin duplicación ni descuento histórico."})
        for element in purchases:
            assert_fields(element, ("conciertoId", "usuarioId", "usuario", "tipoBoleto", "cantidad", "fechaCompra", "nombreComprador", "correo", "telefono"))
            uid = identifier(element, "compra")
            cid = element.findtext("conciertoId")
            buyer = element.findtext("usuarioId") or usernames.get(element.findtext("usuario"))
            tid = ticket_ids.get((cid, element.findtext("tipoBoleto")))
            if cid not in concert_ids or buyer not in user_ids or not tid:
                report["invalid_references"].append({"purchase": uid, "concert_valid": cid in concert_ids, "user_valid": buyer in user_ids, "ticket_valid": bool(tid)})
                continue
            node = individual(result, "compra", uid, S.Compra)
            for predicate, target in ((S.correspondeAConcierto, resource("concierto", cid)), (S.realizadaPor, resource("usuario", buyer)), (S.adquiereBoleto, resource("boleto", tid))):
                result.add((node, predicate, target))
            set_literal(result, node, "cantidad", element.findtext("cantidad"))
            instant = datetime.fromisoformat(element.findtext("fechaCompra", "").replace("Z", "+00:00"))
            if instant.tzinfo is None:
                instant = instant.replace(tzinfo=local_zone())
                report["warnings"].append({"record": uid, "message": "fechaCompra sin zona: se interpreta en SONORA_TIMEZONE."})
            set_literal(result, node, "fechaCompra", instant.isoformat())
            for old, field in (("usuario", "usuario"), ("nombreComprador", "nombreComprador"), ("correo", "correoCompra"), ("telefono", "telefonoCompra")):
                if element.find(old) is not None:
                    set_literal(result, node, field, element.findtext(old, ""))
        if report["invalid_references"]:
            raise DomainError("Existen referencias inválidas; no se publica una migración parcial.")
        # Validación y razonamiento completos antes de publicar la base de conocimiento.
        with tempfile.TemporaryDirectory() as temporary:
            candidate = Path(temporary) / "candidate.ttl"
            candidate.write_text(result.serialize(format="turtle"), encoding="utf-8")
            store = GraphStore(candidate)
            try:
                for key, cls in (("conciertos", S.Concierto), ("categorias", S.Boleto), ("compras", S.Compra), ("usuarios", S.Usuario), ("artistas", S.Artista), ("recintos", S.Recinto)):
                    report["migrated"][key] = len(set(store.snapshot.inferred.subjects(RDF.type, cls)))
            finally:
                store.close()
        report["explicit_triples"] = len(result)
        report["status"] = "migrated"
        backup = output.parent / "backups" / f"database.{checksum[:16]}.xml"
        backup.parent.mkdir(parents=True, exist_ok=True)
        if not backup.exists():
            shutil.copy2(source, backup)
        output.parent.mkdir(parents=True, exist_ok=True)
        writer = WriterLock(output)
        try:
            if output.exists() and not force:
                raise DomainError("La base fue creada por otro proceso; no se sobrescribe.")
            atomic_write(output, result.serialize(format="turtle"))
        finally:
            writer.close()
        report["output_sha256"] = hashlib.sha256(output.read_bytes()).hexdigest()
    except Exception as error:
        report["status"] = "failed"
        report["errors"].append(str(error))
        atomic_write(report_path, json.dumps(report, ensure_ascii=False, indent=2))
        raise
    atomic_write(report_path, json.dumps(report, ensure_ascii=False, indent=2))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Ruta explícita del XML histórico; no se utiliza durante el arranque.")
    parser.add_argument("--output", type=Path, default=Path(os.getenv("KNOWLEDGE_FILE", ROOT / "data" / "knowledge.ttl")))
    parser.add_argument("--report", type=Path)
    parser.add_argument("--force", action="store_true", help="Autoriza explícitamente reemplazar una base inactiva.")
    arguments = parser.parse_args()
    try:
        report = migrate(arguments.source, arguments.output, arguments.report, arguments.force)
        print(json.dumps({key: report[key] for key in ("status", "original", "migrated", "explicit_triples")}, ensure_ascii=False, indent=2))
    except Exception as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
