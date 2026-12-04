import os
from datetime import date, datetime, timezone, timedelta
from decimal import Decimal, InvalidOperation
from rdflib import Literal, XSD
from .vocabulary import S


class DomainError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def local_zone():
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
    name = os.getenv("SONORA_TIMEZONE", "America/Mexico_City")
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError:
        if name != "America/Mexico_City":
            raise DomainError("Zona horaria desconocida")
        # Ciudad de México usa UTC−6 sin horario de verano desde 2022.
        return timezone(timedelta(hours=-6))


def now():
    return datetime.now(timezone.utc)


def integer(value, minimum=0, maximum=1000000):
    try:
        number = Decimal(str(value))
        if not number.is_finite() or number != int(number) or not minimum <= number <= maximum:
            raise ValueError()
        return int(number)
    except (InvalidOperation, ValueError, TypeError, OverflowError):
        raise DomainError(f"Se requiere un entero entre {minimum} y {maximum}.")


def money(value):
    try:
        result = Decimal(str(value))
        if not result.is_finite() or result < 0 or result > 10000000 or result.as_tuple().exponent < -2:
            raise ValueError()
        return result
    except (InvalidOperation, ValueError):
        raise DomainError("Precio inválido: usa como máximo dos decimales.")


def boolean(value):
    if value in (True, "true", "1", 1):
        return True
    if value in (False, "false", "0", 0, "", None):
        return False
    raise DomainError("Booleano inválido.")


def text(value, minimum=0, maximum=120):
    result = str(value or "").strip()
    if not minimum <= len(result) <= maximum:
        raise DomainError(f"El texto debe tener entre {minimum} y {maximum} caracteres.")
    return result


def event_values(payload):
    announced = boolean(payload.get("proximamente", False))
    result = {key: text(payload.get(key), 2, 120) for key in ("nombre", "artista", "lugar")}
    result.update(proximamente=announced,
                  descripcion=text(payload.get("descripcion"), 0, 1000),
                  imagen=text(payload.get("imagen"), 0, 300))
    if result["imagen"]:
        import re
        if not re.fullmatch(r"/images/[A-Za-z0-9_.%\-]+", result["imagen"]):
            raise DomainError("Selecciona una imagen local válida.")
    for key in ("fecha", "hora"):
        result[key] = str(payload.get(key) or "")
    try:
        if result["fecha"]:
            result["fecha"] = date.fromisoformat(result["fecha"]).isoformat()
        elif not announced:
            raise ValueError()
        if result["hora"]:
            from datetime import time
            result["hora"] = time.fromisoformat(result["hora"]).isoformat()
        elif not announced:
            raise ValueError()
    except ValueError:
        raise DomainError("La fecha u hora no es válida.")
    return result


def set_literal(g, subject, field, value):
    g.remove((subject, S[field], None))
    if value is None or value == "" and field in ("fecha", "hora", "inicio", "fechaCompra"):
        return
    datatypes = {"fecha": XSD.date, "hora": XSD.time, "inicio": XSD.dateTime,
                 "fechaCompra": XSD.dateTime, "proximamente": XSD.boolean,
                 "precio": XSD.decimal, "ticketPrecio": XSD.decimal,
                 "disponibles": XSD.integer, "ticketDisponibles": XSD.integer,
                 "cantidad": XSD.integer, "diaNacimiento": XSD.integer,
                 "mesNacimiento": XSD.integer, "anioNacimiento": XSD.integer}
    g.add((subject, S[field], Literal(value, datatype=datatypes.get(field, XSD.string))))


def set_event_time(g, subject, values):
    for field in ("fecha", "hora", "proximamente"):
        set_literal(g, subject, field, values.get(field))
    g.remove((subject, S.inicio, None))
    if values.get("fecha"):
        event_time = datetime.fromisoformat(f"{values['fecha']}T{values.get('hora') or '00:00:00'}")
        if event_time.tzinfo is None:
            event_time = event_time.replace(tzinfo=local_zone())
        set_literal(g, subject, "inicio", event_time.isoformat())
