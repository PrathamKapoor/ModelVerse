"""Transactional local run storage. No provider keys enter the database."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

from .schemas import VERIFIED_MODES


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def timestamp():
    return datetime.now(timezone.utc).timestamp()


def event(run, phase, message):
    run["events"].append({"seq": len(run["events"]) + 1, "time": now(), "phase": phase, "message": message})


class Conflict(Exception):
    pass


class Store:
    def __init__(self, directory: Path):
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / "runs.sqlite3"
        with self.connection() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS runs (
                    id TEXT PRIMARY KEY, created TEXT NOT NULL, payload TEXT NOT NULL,
                    generation INTEGER NOT NULL DEFAULT 1
                );
                CREATE TABLE IF NOT EXISTS requests (
                    request_key TEXT PRIMARY KEY, digest TEXT NOT NULL,
                    run_id TEXT NOT NULL REFERENCES runs(id)
                );
                CREATE TABLE IF NOT EXISTS revisions (
                    parent_id TEXT PRIMARY KEY REFERENCES runs(id),
                    child_id TEXT NOT NULL REFERENCES runs(id)
                );
                CREATE TABLE IF NOT EXISTS modelverse_outbox (
                    op_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL REFERENCES runs(id),
                    op_type TEXT NOT NULL,
                    payload_digest TEXT NOT NULL,
                    state TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    last_error TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS modelverse_outbox_state
                    ON modelverse_outbox(state, run_id);
            """)
            # Additive migration for existing RC1/RC2/RC3 databases lacking generation column.
            cols = {row[1] for row in db.execute("PRAGMA table_info(runs)").fetchall()}
            if "generation" not in cols:
                db.execute("ALTER TABLE runs ADD COLUMN generation INTEGER NOT NULL DEFAULT 1")

    @contextmanager
    def connection(self, write=False):
        db = sqlite3.connect(self.path, timeout=5)
        try:
            db.execute("PRAGMA foreign_keys=ON")
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        finally:
            db.close()

    def create(self, spec, sources, key=None, parent=None):
        fingerprint = digest({"spec": spec, "parent": parent and parent["id"]})
        with self.connection(write=True) as db:
            if key:
                existing = db.execute("SELECT digest,run_id FROM requests WHERE request_key=?", (key,)).fetchone()
                if existing:
                    if existing[0] != fingerprint:
                        raise Conflict("This idempotency key already belongs to another request.")
                    return self._load(db, existing[1]), False
            if parent:
                current = self._load(db, parent["id"])
                if not current or current["version"] != parent["version"] or current.get("superseded_by"):
                    raise Conflict("This dossier already has a newer revision.")
            raw_policy = spec.get("custody_policy", "auto")
            if spec["mode"] in VERIFIED_MODES:
                custody_policy = "required"
            elif spec["mode"] == "adaptive":
                custody_policy = "offline_advisory" if raw_policy == "offline_advisory" else "required"
            else:
                custody_policy = "not_required"
            corpus_manifest = [
                {
                    "id": source["id"],
                    "hash": source["hash"],
                    "title": source.get("title"),
                    "kind": source.get("kind"),
                    "origin": source.get("origin"),
                    "origin_basis": source.get("origin_basis"),
                    "identifier": source.get("identifier"),
                    "access": source.get("access"),
                    "document_sha256": source.get("document_sha256"),
                    "pdf_page_starts": source.get("pdf_page_starts") or [],
                    "pdf_tables_digest": digest(source.get("pdf_tables") or []),
                    "passage_set_digest": digest(source.get("passages") or []),
                }
                for source in sources
            ]
            brief = {
                "objective": spec["objective"],
                "constraints": spec["constraints"],
                "domain": spec.get("domain", ""),
                "target_users": spec.get("target_users", ""),
                "desired_output": spec.get("desired_output", ""),
                "rubric": spec["rubric"],
                "candidates": spec["candidates"],
                "structured_evidence": spec.get("structured_evidence") or [],
                "requested_mode": spec["mode"],
                "custody_policy": custody_policy,
                "corpus": [{"id": source["id"], "hash": source["hash"]} for source in sources],
                "corpus_full_digest": digest(corpus_manifest),
                "privacy": "remote consent recorded" if spec["consent"] else "local only",
                "consent": bool(spec["consent"]),
                "allow_unknown_cost": bool(spec.get("allow_unknown_cost")),
                "budget": {name: spec[name] for name in
                           ("max_calls", "max_tokens", "max_total_tokens", "max_seconds", "spend_cap_credits")},
            }
            brief["digest"] = digest(brief)
            run = {
                "id": uuid4().hex, "title": spec["title"], "objective": spec["objective"],
                "created_at": now(), "phase": "preflight", "status": "queued",
                "mode": spec["mode"],
                "requested_mode": spec["mode"],
                "effective_mode": spec["mode"],
                "custody_policy": custody_policy,
                "version": parent["version"] + 1 if parent else 1,
                "parent_id": parent["id"] if parent else None, "superseded_by": None,
                "events": [], "invocations": [], "artifacts": {}, "artifact_digests": {},
                "sources": sources, "decision": None, "review": None, "error": None,
                "irys": {"status": "pending" if custody_policy == "required" else "not_required"},
                "verdict": None, "request": spec, "deadline": timestamp() + spec["max_seconds"],
                "checkpoints": {}, "cancel_requested": False,
                "brief": brief,
            }
            event(run, "preflight", "Investigation queued and brief frozen.")
            db.execute("INSERT INTO runs(id, created, payload, generation) VALUES(?,?,?,?)",
                       (run["id"], run["created_at"], canonical(run), 1))
            if key:
                db.execute("INSERT INTO requests VALUES(?,?,?)", (key, fingerprint, run["id"]))
            if parent:
                current["superseded_by"] = run["id"]
                event(current, current["phase"], "A new version was created.")
                self._write(db, current)
                db.execute("INSERT INTO revisions VALUES(?,?)", (parent["id"], run["id"]))
            return run, True

    @staticmethod
    def _load(db, run_id):
        result = db.execute("SELECT payload FROM runs WHERE id=?", (run_id,)).fetchone()
        return json.loads(result[0]) if result else None

    @staticmethod
    def _load_with_gen(db, run_id):
        result = db.execute("SELECT payload, generation FROM runs WHERE id=?", (run_id,)).fetchone()
        return (json.loads(result[0]), int(result[1])) if result else (None, None)

    @staticmethod
    def _write(db, run):
        db.execute("UPDATE runs SET payload=?, generation=generation+1 WHERE id=?", (canonical(run), run["id"]))

    def get(self, run_id):
        with self.connection() as db:
            return self._load(db, run_id)

    def get_with_generation(self, run_id):
        with self.connection() as db:
            return self._load_with_gen(db, run_id)

    def all(self, limit=100):
        with self.connection() as db:
            return [json.loads(row[0]) for row in db.execute("SELECT payload FROM runs ORDER BY created DESC LIMIT ?", (limit,))]

    def save(self, run):
        with self.connection(write=True) as db:
            self._write(db, run)

    def save_if_generation(self, run, expected_generation: int, *, require_unreviewed=False, require_unsuperseded=False, expected_decision_digest=None) -> int:
        """Transactional SQL-level CAS across independent connections/processes (F04)."""
        with self.connection(write=True) as db:
            current, gen = self._load_with_gen(db, run["id"])
            if current is None or gen != expected_generation:
                raise Conflict("The dossier changed concurrently (generation mismatch).")
            if require_unreviewed and current.get("review"):
                raise Conflict("A review has already been recorded for this version.")
            if require_unsuperseded and current.get("superseded_by"):
                raise Conflict("This dossier has already been superseded by a newer revision.")
            if expected_decision_digest and (current.get("decision") or {}).get("digest") != expected_decision_digest:
                raise Conflict("The decision digest changed concurrently.")
            cur = db.execute(
                "UPDATE runs SET payload=?, generation=generation+1 WHERE id=? AND generation=?",
                (canonical(run), run["id"], expected_generation),
            )
            if cur.rowcount != 1:
                raise Conflict("Concurrent update conflict during commit.")
            return expected_generation + 1

    def save_with_outbox_if_generation(
        self,
        run,
        expected_generation: int,
        outbox_op: dict,
        *,
        require_unreviewed=False,
        require_unsuperseded=False,
        expected_decision_digest=None,
    ) -> int:
        """E06: Commit run-state CAS update AND durable outbox entry atomically in ONE SQLite transaction."""
        stamp = now()
        with self.connection(write=True) as db:
            current, gen = self._load_with_gen(db, run["id"])
            if current is None or gen != expected_generation:
                raise Conflict("The dossier changed concurrently (generation mismatch).")
            if require_unreviewed and current.get("review"):
                raise Conflict("A review has already been recorded for this version.")
            if require_unsuperseded and current.get("superseded_by"):
                raise Conflict("This dossier has already been superseded by a newer revision.")
            if expected_decision_digest and (current.get("decision") or {}).get("digest") != expected_decision_digest:
                raise Conflict("The decision digest changed concurrently.")
            cur = db.execute(
                "UPDATE runs SET payload=?, generation=generation+1 WHERE id=? AND generation=?",
                (canonical(run), run["id"], expected_generation),
            )
            if cur.rowcount != 1:
                raise Conflict("Concurrent update conflict during atomic commit.")
            existing_op = db.execute(
                "SELECT run_id, op_type, payload_digest FROM modelverse_outbox WHERE op_id=?",
                (outbox_op["op_id"],),
            ).fetchone()
            if existing_op:
                if existing_op != (run["id"], outbox_op["op_type"], outbox_op["payload_digest"]):
                    raise Conflict("Outbox operation ID collision with mismatched payload or run.")
            else:
                db.execute(
                    "INSERT INTO modelverse_outbox(op_id, run_id, op_type, payload_digest, state, attempts, created_at, updated_at) "
                    "VALUES(?,?,?,?, 'pending', 0, ?, ?)",
                    (outbox_op["op_id"], run["id"], outbox_op["op_type"], outbox_op["payload_digest"], stamp, stamp),
                )
            return expected_generation + 1

    def ack_outbox_and_save_if_generation(
        self,
        run,
        expected_generation: int,
        op_id: str,
        state: str,
        error: str | None = None,
    ) -> int:
        """E-R5-10: Atomically update BOTH outbox operation state AND canonical run payload in ONE SQLite tx."""
        stamp = now()
        with self.connection(write=True) as db:
            current, gen = self._load_with_gen(db, run["id"])
            if current is None or gen != expected_generation:
                raise Conflict("The dossier changed concurrently during outbox acknowledgement.")
            op_row = db.execute("SELECT run_id FROM modelverse_outbox WHERE op_id=?", (op_id,)).fetchone()
            if not op_row or op_row[0] != run["id"]:
                raise Conflict("Outbox operation missing or belongs to another run.")
            cur = db.execute(
                "UPDATE runs SET payload=?, generation=generation+1 WHERE id=? AND generation=?",
                (canonical(run), run["id"], expected_generation),
            )
            if cur.rowcount != 1:
                raise Conflict("Concurrent update conflict during atomic acknowledgement.")
            db.execute(
                "UPDATE modelverse_outbox SET state=?, attempts=attempts+1, last_error=?, updated_at=? WHERE op_id=?",
                (state, error, stamp, op_id),
            )
            return expected_generation + 1

    def enqueue_outbox(self, op_id: str, run_id: str, op_type: str, payload_digest: str) -> None:
        stamp = now()
        with self.connection(write=True) as db:
            existing_op = db.execute(
                "SELECT run_id, op_type, payload_digest FROM modelverse_outbox WHERE op_id=?",
                (op_id,),
            ).fetchone()
            if existing_op:
                if existing_op != (run_id, op_type, payload_digest):
                    raise Conflict("Outbox operation ID collision with mismatched payload or run.")
                return
            db.execute(
                "INSERT INTO modelverse_outbox(op_id, run_id, op_type, payload_digest, state, attempts, created_at, updated_at) "
                "VALUES(?,?,?,?, 'pending', 0, ?, ?)",
                (op_id, run_id, op_type, payload_digest, stamp, stamp),
            )

    def update_outbox(self, op_id: str, state: str, error: str | None = None) -> None:
        with self.connection(write=True) as db:
            db.execute(
                "UPDATE modelverse_outbox SET state=?, attempts=attempts+1, last_error=?, updated_at=? WHERE op_id=?",
                (state, error, now(), op_id),
            )

    def list_outbox(self, run_id: str | None = None, state: str | None = None) -> list[dict]:
        clauses, params = [], []
        if run_id:
            clauses.append("run_id=?")
            params.append(run_id)
        if state:
            clauses.append("state=?")
            params.append(state)
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        with self.connection() as db:
            rows = db.execute(
                f"SELECT op_id, run_id, op_type, payload_digest, state, attempts, last_error, created_at, updated_at "
                f"FROM modelverse_outbox {where} ORDER BY created_at",
                params,
            ).fetchall()
        keys = ("op_id", "run_id", "op_type", "payload_digest", "state", "attempts", "last_error", "created_at", "updated_at")
        return [dict(zip(keys, r)) for r in rows]
