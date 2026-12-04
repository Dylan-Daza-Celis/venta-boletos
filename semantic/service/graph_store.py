import os
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path

from rdflib import Literal
from .vocabulary import ROOT, graph
from .queries import rows, run
from .reasoner import expand
from .validation import DomainError


@dataclass(frozen=True)
class Snapshot:
    data: object
    explicit: object
    inferred: object
    delta: object
    elapsed_ms: float


def atomic_write(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as target:
            target.write(content)
            target.flush()
            os.fsync(target.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


class WriterLock:
    """Bloqueo del sistema operativo: impide un segundo escritor, incluso tras fallos."""
    def __init__(self, path):
        self.file = None
        try:
            self.file = open(str(path) + ".lock", "a+b")
            self.file.seek(0)
            if not self.file.read(1):
                self.file.write(b"0")
                self.file.flush()
            self.file.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            if self.file:
                self.file.close()
            raise RuntimeError("La base RDF ya tiene un proceso escritor.")

    def close(self):
        if not self.file.closed:
            self.file.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(self.file.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.file.fileno(), fcntl.LOCK_UN)
            self.file.close()


class GraphStore:
    def __init__(self, path=None):
        self.path = Path(path or os.getenv("KNOWLEDGE_FILE", ROOT / "data" / "knowledge.ttl")).resolve()
        if not self.path.exists():
            raise RuntimeError("No existe la base RDF. Ejecuta npm run init:demo o npm run migrate.")
        self.mutex = threading.RLock()
        self.writer = WriterLock(self.path)
        try:
            self.ontology = graph().parse(ROOT / "semantic" / "sonora.owl", format="xml")
            self.snapshot = self.build(graph().parse(self.path, format="turtle"))
        except Exception:
            self.writer.close()
            raise

    def close(self):
        self.writer.close()

    def build(self, data):
        explicit, inferred, delta, elapsed = expand(self.ontology, data)
        violations = rows(inferred, "integridad")
        if violations:
            raise DomainError(str(violations[0]["motivo"]))
        if bool(run(inferred, "inconsistencia")):
            raise DomainError("Los hechos candidatos contradicen la ontología.")
        for _, _, term in data:
            if isinstance(term, Literal) and term.ill_typed:
                raise DomainError("Literal RDF con tipo o valor inválido.")
        return Snapshot(data, explicit, inferred, delta, elapsed)

    def transact(self, operation):
        with self.mutex:
            candidate = graph()
            candidate += self.snapshot.data
            result = operation(candidate)
            snapshot = self.build(candidate)
            atomic_write(self.path, candidate.serialize(format="turtle"))
            # Publicación única de un estado inmutable; los lectores anteriores siguen siendo válidos.
            self.snapshot = snapshot
            return result
