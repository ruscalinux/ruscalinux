"""RuscaLore project library — read-only access."""

from pathlib import Path
from contextlib import closing
import sqlite3

import os

PROJECTS = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "ruscalore" / "projects"


def list_projects():
    if not PROJECTS.is_dir():
        return []
    return sorted(
        p for p in PROJECTS.iterdir()
        if p.is_dir() and not p.is_symlink()
    )


def list_files(project, folder):
    directory = project / folder

    if not directory.is_dir():
        return []

    return sorted(
        p for p in directory.iterdir()
        if p.is_file() and not p.is_symlink()
    )


def query(database, sql, parameters=()):
    if not database.is_file():
        return []

    uri = database.resolve().as_uri() + "?mode=ro"

    with closing(
        sqlite3.connect(uri, uri=True)
    ) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA query_only=ON")

        return [
            dict(row)
            for row in connection.execute(
                sql, parameters
            )
        ]


def corpus_databases(project):
    databases = []

    for db in list_files(project, "knowledge"):
        if db.suffix != ".sqlite":
            continue

        tables = query(
            db,
            "SELECT name FROM sqlite_master "
            "WHERE type='table' AND name='units'"
        )

        if tables:
            databases.append(db)

    return databases


def sources(project):
    result = []

    for db in corpus_databases(project):
        result.extend(query(
            db,
            "SELECT uid, author, title, section, "
            "content FROM units ORDER BY id"
        ))

    return result


def corrections(project):
    return query(
        project / "knowledge" / "formation.sqlite",
        "SELECT uid, category, content, status, "
        "producer FROM corrections ORDER BY created_at"
    )


def concepts(project):
    return query(
        project / "knowledge" / "concepts.sqlite",
        "SELECT uid, label, author, work, definition, "
        "language, origin, producer, status, created_at "
        "FROM concepts ORDER BY label"
    )


def summary(project):
    return {
        "documents": len(
            list_files(project, "documents")
        ),
        "sources": len(sources(project)),
        "corrections": len(corrections(project)),
        "concepts": len(concepts(project)),
        "evaluations": len(
            list_files(project, "evaluations")
        ),
    }


def concept_details(project, uid):
    database = project / "knowledge" / "concepts.sqlite"

    evidence = query(
        database,
        "SELECT source_uid, document_sha256, content_sha256, "
        "provenance FROM evidence WHERE concept_uid = ?",
        (uid,)
    )

    reviews = query(
        database,
        "SELECT decision, reviewer, note, created_at "
        "FROM reviews WHERE concept_uid = ? ORDER BY created_at",
        (uid,)
    )

    origins = []
    if query(
        database,
        "SELECT name FROM sqlite_master "
        "WHERE type='table' AND name='study_origins'"
    ):
        origins = query(
            database,
            "SELECT report_filename, report_sha256, revision, "
            "component, acquired_at FROM study_origins "
            "WHERE concept_uid = ?",
            (uid,)
        )

    return {
        "evidence": evidence,
        "reviews": reviews,
        "origins": origins,
    }


def concept_sources(project, uid):
    from hashlib import sha256
    import json

    databases = corpus_databases(project)
    result = []

    for evidence in concept_details(project, uid)["evidence"]:
        matches = []

        for db in databases:
            matches.extend(query(
                db,
                "SELECT uid, author, title, content, provenance "
                "FROM units WHERE uid = ?",
                (evidence["source_uid"],)
            ))

        source = matches[0] if len(matches) == 1 else None
        verified = False

        if source is not None:
            try:
                provenance = json.loads(source["provenance"])
                verified = (
                    provenance.get("generated") is False
                    and provenance.get("document_sha256")
                    == evidence["document_sha256"]
                    and sha256(source["content"].encode("utf-8")).hexdigest()
                    == evidence["content_sha256"]
                    and source["provenance"] == evidence["provenance"]
                )
            except (ValueError, TypeError, AttributeError):
                verified = False

        result.append({
            "evidence": evidence,
            "source": source,
            "verified": verified,
        })

    return result
