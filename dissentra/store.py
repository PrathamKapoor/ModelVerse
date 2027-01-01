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
                    id TEXT PRIMARY KEY, created TEXT NOT NULL, payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS requests (
                    request_key TEXT PRIMARY KEY, digest TEXT NOT NULL,
                    run_id TEXT NOT NULL REFERENCES runs(id)
                );
                CREATE TABLE IF NOT EXISTS revisions (
                    parent_id TEXT PRIMARY KEY REFERENCES runs(id),
                    child_id TEXT NOT NULL REFERENCES runs(id)
                );
            """)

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
            run = {
                "id": uuid4().hex, "title": spec["title"], "objective": spec["objective"],
                "created_at": now(), "phase": "preflight", "status": "queued",
                "mode": spec["mode"], "version": parent["version"] + 1 if parent else 1,
                "parent_id": parent["id"] if parent else None, "superseded_by": None,
                "events": [], "invocations": [], "artifacts": {}, "artifact_digests": {},
                "sources": sources, "decision": None, "review": None, "error": None,
                "irys": {"status": "pending" if spec["mode"] in VERIFIED_MODES else "not_required"},
                "verdict": None, "request": spec, "deadline": timestamp() + spec["max_seconds"],
                "checkpoints": {}, "cancel_requested": False,
                "brief": {"objective": spec["objective"], "constraints": spec["constraints"],
                          "domain": spec.get("domain", ""), "target_users": spec.get("target_users", ""),
                          "desired_output": spec.get("desired_output", ""),
                          "rubric": spec["rubric"], "candidates": spec["candidates"],
                          "corpus": [{"id": source["id"], "hash": source["hash"]} for source in sources],
                          "privacy": "remote consent recorded" if spec["consent"] else "local only",
                          "budget": {name: spec[name] for name in
                            ("max_calls", "max_tokens", "max_total_tokens", "max_seconds", "spend_cap_credits")}},
            }
            run["brief"]["digest"] = digest(run["brief"])
            event(run, "preflight", "Investigation queued and brief frozen.")
            db.execute("INSERT INTO runs VALUES(?,?,?)", (run["id"], run["created_at"], canonical(run)))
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
    def _write(db, run):
        db.execute("UPDATE runs SET payload=? WHERE id=?", (canonical(run), run["id"]))

    def get(self, run_id):
        with self.connection() as db:
            return self._load(db, run_id)

    def all(self, limit=100):
        with self.connection() as db:
            return [json.loads(row[0]) for row in db.execute("SELECT payload FROM runs ORDER BY created DESC LIMIT ?", (limit,))]

    def save(self, run):
        with self.connection(write=True) as db:
            self._write(db, run)
