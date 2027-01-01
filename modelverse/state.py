"""Offline ModelVerse backup and restore for the legacy SQLite and Irys layout."""
from argparse import ArgumentParser
from contextlib import closing, contextmanager
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory


DATABASE = "runs.sqlite3"
MANIFEST = "modelverse-backup.json"


def safe_files(root):
    for path in root.rglob("*"):
        if path.is_symlink() or path.is_junction():
            raise ValueError("Backup trees must contain ordinary files and directories.")
        if path.is_file():
            yield path


def hashes(root):
    result = {}
    for path in sorted(safe_files(root)):
        if path == root / MANIFEST:
            continue
        name = path.relative_to(root).as_posix()
        if name != DATABASE and not name.startswith("irys/"):
            raise ValueError("Backup contains files outside the run database and Blackboard state.")
        with path.open("rb") as stream:
            result[name] = hashlib.file_digest(stream, "sha256").hexdigest()
    return result


@contextmanager
def offline(source):
    with closing(sqlite3.connect(source / "worker.sqlite3", timeout=0)) as lease:
        try:
            lease.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError:
            raise ValueError("Stop the ModelVerse or Dissentra server using this state before backup.") from None
        yield


def integrity(path):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)] or db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("SQLite integrity verification failed.")


def destination_paths(source, destination):
    if source.is_symlink() or source.is_junction() or destination.is_symlink() or destination.is_junction():
        raise ValueError("Use an ordinary source and destination directory.")
    source, destination = source.resolve(), destination.resolve()
    if destination.is_relative_to(source) or destination.exists():
        raise ValueError("Choose a new destination outside the source directory.")
    if not source.is_dir() or not destination.parent.is_dir():
        raise ValueError("Source and destination parent directories must exist.")
    return source, destination


def backup(source, destination):
    source, destination = destination_paths(source, destination)
    db_path = source / DATABASE
    if not db_path.is_file() or db_path.is_symlink():
        raise ValueError("The source does not contain an ordinary run database.")
    with offline(source), TemporaryDirectory(prefix="modelverse-backup-", dir=destination.parent) as temporary:
        staged = Path(temporary) / "snapshot"
        staged.mkdir()
        with closing(sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True)) as original, closing(sqlite3.connect(staged / DATABASE)) as copy:
            original.backup(copy)
            copy.execute("PRAGMA journal_mode=DELETE")
        integrity(staged / DATABASE)
        if (source / "irys").exists():
            irys = source / "irys"
            if irys.is_symlink() or irys.is_junction():
                raise ValueError("Blackboard must be an ordinary directory.")
            for path in safe_files(irys):
                target = staged / path.relative_to(source)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
        manifest = {"format": 1, "files": hashes(staged)}
        (staged / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        staged.rename(destination)
    return manifest


def restore(source, destination):
    source, destination = destination_paths(source, destination)
    manifest_path = source / MANIFEST
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise ValueError("Backup manifest is missing or invalid.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("format") != 1 or manifest.get("files") != hashes(source) or DATABASE not in manifest["files"]:
        raise ValueError("Backup files do not match the manifest.")
    with TemporaryDirectory(prefix="modelverse-restore-", dir=destination.parent) as temporary:
        staged = Path(temporary) / "state"
        staged.mkdir()
        for name in manifest["files"]:
            target = staged / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, target)
        if hashes(staged) != manifest["files"]:
            raise ValueError("Backup changed while copying.")
        integrity(staged / DATABASE)
        staged.rename(destination)
    return manifest


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("backup", "restore"))
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        result = (backup if args.operation == "backup" else restore)(args.source, args.destination)
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.exit(1, f"{exc}\n")
    print(f"Verified {len(result['files'])} ModelVerse state files.")


if __name__ == "__main__":
    main()
