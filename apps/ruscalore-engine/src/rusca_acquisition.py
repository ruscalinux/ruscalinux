# SPDX-License-Identifier: GPL-3.0-or-later
"""Traceable cultural knowledge acquisition.
Copyright (C) 2026 Nunzio Curcuruto.
"""

STUDY_ORIGINS_SQL = """
CREATE TABLE IF NOT EXISTS study_origins (
    concept_uid TEXT PRIMARY KEY
        REFERENCES concepts(uid),
    report_filename TEXT NOT NULL,
    report_sha256 TEXT NOT NULL
        CHECK(length(report_sha256) = 64),
    revision INTEGER NOT NULL
        CHECK(revision >= 1),
    component TEXT NOT NULL
        CHECK(component = 'definition'),
    acquired_at TEXT NOT NULL,
    UNIQUE(report_sha256, component)
)
"""


def migrate_schema(db):
    """Upgrade conceptual schema inside an atomic transaction."""
    if db.in_transaction:
        raise ValueError("Transazione già attiva.")

    db.execute("BEGIN IMMEDIATE")

    try:
        row = db.execute(
            "SELECT value FROM metadata "
            "WHERE key = 'schema_version'"
        ).fetchone()

        if row is None or row[0] not in ("1", "2"):
            raise ValueError("Schema concettuale non supportato.")

        if row[0] == "1":
            db.execute(STUDY_ORIGINS_SQL)
            db.execute(
                "UPDATE metadata SET value = '2' "
                "WHERE key = 'schema_version'"
            )

        db.execute(
            "SELECT concept_uid, report_filename, "
            "report_sha256, revision, component, acquired_at "
            "FROM study_origins LIMIT 0"
        )

        row = db.execute(
            "SELECT sql FROM sqlite_master "
            "WHERE type = 'table' AND name = 'study_origins'"
        ).fetchone()

        def normalize(sql):
            return "".join(sql.lower().split()).replace(
                "ifnotexists", ""
            )

        if row is None or normalize(row[0]) != normalize(
            STUDY_ORIGINS_SQL
        ):
            raise ValueError("Struttura study_origins non conforme.")

        if db.execute("PRAGMA foreign_key_check").fetchall():
            raise ValueError("Integrità referenziale non confermata.")

        db.commit()

    except Exception:
        db.rollback()
        raise


def prepare_definition(knowledge_path, report_path, expected_sha256):
    """Prepare a definition without modifying any database."""
    import json
    from pathlib import Path
    from hashlib import sha256
    from rusca_formation import (
        verify_history, validate_report,
        verify_documentary_sources,
    )

    path = Path(report_path).resolve()
    payload = path.read_bytes()
    digest = sha256(payload).hexdigest()

    if digest != expected_sha256:
        raise ValueError("Rapporto originale modificato.")

    report = json.loads(payload.decode("utf-8"))
    card = validate_report(report)
    history = verify_history(path)

    if history[-1]["sha256"] != digest:
        raise ValueError("Genealogia non corrispondente.")

    evidence = verify_documentary_sources(
        report["sources"], knowledge_path
    )

    if evidence != report.get("documentary_evidence"):
        raise ValueError("Provenienza documentale non confermata.")

    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Rapporto modificato durante la verifica.")

    return {
        "label": card["concept"],
        "author": card["author"],
        "work": card["work"],
        "definition": card["definition"],
        "producer": report["model"],
        "report_filename": path.name,
        "report_sha256": digest,
        "revision": report["revision"],
        "documentary_evidence": evidence,
    }


def select_evidence(prepared, references):
    """Select documentary evidence explicitly reviewed."""
    if not isinstance(references, (list, tuple)):
        raise ValueError("Elenco riferimenti non valido.")

    if not references:
        raise ValueError("Selezionare almeno una fonte.")

    available = {
        item["reference"]: item
        for item in prepared["documentary_evidence"]
    }

    selected = []

    for reference in dict.fromkeys(references):
        if reference not in available:
            raise ValueError("Riferimento documentale sconosciuto.")

        selected.append(dict(available[reference]))

    return selected


def acquire_definition(
    store, report_path, expected_sha256,
    references, *, reviewer, note, approved_definition
):
    """Acquire an explicitly reviewed definition atomically."""
    from rusca_concepts import timestamp
    from hashlib import sha256
    from pathlib import Path

    knowledge_path = next(
        Path(row[2]).resolve()
        for row in store.sources.execute("PRAGMA database_list")
        if row[1] == "main" and row[2]
    )

    db = store.db

    if db.in_transaction:
        raise ValueError("Transazione già attiva.")

    db.execute("BEGIN IMMEDIATE")

    try:
        version = db.execute(
            "SELECT value FROM metadata "
            "WHERE key = 'schema_version'"
        ).fetchone()

        if version is None or version[0] != "2":
            raise ValueError("Migrazione concettuale necessaria.")

        prepared = prepare_definition(
            knowledge_path, report_path, expected_sha256
        )

        if approved_definition != prepared["definition"]:
            raise ValueError("Definizione approvata non corrispondente.")

        selected = select_evidence(prepared, references)
        uids = [item["uid"] for item in selected]

        for item in selected:
            source = store._source(item["uid"])
            if source[:3] != (
                item["uid"], item["document_sha256"],
                item["content_sha256"]
            ):
                raise ValueError("Fonte documentale modificata.")

        if db.execute(
            "SELECT 1 FROM study_origins "
            "WHERE report_sha256 = ? AND component = 'definition'",
            (expected_sha256,)
        ).fetchone():
            raise ValueError("Definizione già acquisita.")

        uid = store.add_concept(
            prepared["label"], prepared["author"],
            prepared["work"], prepared["definition"],
            uids, origin="generated",
            producer=prepared["producer"]
        )

        db.execute(
            "INSERT INTO study_origins VALUES (?, ?, ?, ?, ?, ?)",
            (uid, prepared["report_filename"], expected_sha256,
             prepared["revision"], "definition", timestamp())
        )

        store.review("concept", uid, "approved", reviewer, note)

        if prepare_definition(
            knowledge_path, report_path, expected_sha256
        ) != prepared:
            raise ValueError("Provenienza modificata.")

        recorded = [
            tuple(row) for row in db.execute(
                "SELECT source_uid, document_sha256, content_sha256 "
                "FROM evidence WHERE concept_uid = ?", (uid,)
            )
        ]

        expected = [
            (item["uid"], item["document_sha256"],
             item["content_sha256"])
            for item in selected
        ]

        if sorted(recorded) != sorted(expected):
            raise ValueError("Evidenze registrate non corrispondenti.")

        if not store.verify_sources("concept", uid):
            raise ValueError("Verifica finale delle fonti fallita.")

        if sha256(Path(report_path).read_bytes()).hexdigest() != expected_sha256:
            raise ValueError("Rapporto modificato.")

        db.commit()
        return uid

    except BaseException:
        db.rollback()
        raise
