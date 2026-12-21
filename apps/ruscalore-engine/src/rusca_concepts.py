# SPDX-License-Identifier: GPL-3.0-or-later
"""Persistent conceptual memory for RuscaLore."""

from contextlib import contextmanager
import hashlib
import json
import re
import sqlite3
import uuid

from pathlib import Path
from datetime import datetime, timezone


SCHEMA_VERSION = "1"


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def required_text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Non-empty text required")
    return value.strip()


class ConceptStore:
    """Conceptual memory with documentary provenance."""

    def __init__(self, path, knowledge_path):
        path = Path(path).resolve()
        knowledge_path = Path(knowledge_path).resolve()

        if path == knowledge_path:
            raise ValueError("Databases must be separate")

        self.sources = sqlite3.connect(
            knowledge_path.as_uri() + "?mode=ro",
            uri=True,
        )
        self.sources.row_factory = sqlite3.Row

        try:
            self.db = sqlite3.connect(path)
            self.db.row_factory = sqlite3.Row
            self.db.execute("PRAGMA foreign_keys = ON")
            self._initialize()
        except Exception:
            self.sources.close()
            if hasattr(self, "db"):
                self.db.close()
            raise

    def _initialize(self):
        row = self.sources.execute(
            "SELECT value FROM metadata "
            "WHERE key = 'schema_version'"
        ).fetchone()

        if row is None or row[0] != "2":
            raise ValueError("Unsupported documentary schema")

        tables = self.db.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type = 'table'"
        ).fetchall()

        if tables:
            row = self.db.execute(
                "SELECT value FROM metadata "
                "WHERE key = 'schema_version'"
            ).fetchone()

            if row is None or row[0] not in ("1", "2"):
                raise ValueError("Unsupported conceptual schema")

            return

        self.db.executescript("""
            BEGIN;

            CREATE TABLE metadata (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            INSERT INTO metadata VALUES (
                'schema_version', '1'
            );

            CREATE TABLE concepts (
                uid TEXT PRIMARY KEY,
                label TEXT NOT NULL,
                author TEXT NOT NULL,
                work TEXT NOT NULL,
                definition TEXT NOT NULL,
                language TEXT NOT NULL,
                origin TEXT NOT NULL
                    CHECK(origin IN ('human', 'generated')),
                producer TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending'
                    CHECK(status IN (
                        'pending', 'approved', 'rejected'
                    )),
                created_at TEXT NOT NULL
            );

            CREATE TABLE relations (
                uid TEXT PRIMARY KEY,
                subject_uid TEXT NOT NULL
                    REFERENCES concepts(uid),
                predicate TEXT NOT NULL,
                object_uid TEXT NOT NULL
                    REFERENCES concepts(uid),
                explanation TEXT NOT NULL,
                origin TEXT NOT NULL
                    CHECK(origin IN ('human', 'generated')),
                producer TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending'
                    CHECK(status IN (
                        'pending', 'approved', 'rejected'
                    )),
                created_at TEXT NOT NULL,
                CHECK(subject_uid != object_uid)
            );

            CREATE TABLE evidence (
                uid TEXT PRIMARY KEY,
                concept_uid TEXT REFERENCES concepts(uid),
                relation_uid TEXT REFERENCES relations(uid),
                source_uid TEXT NOT NULL,
                document_sha256 TEXT NOT NULL,
                content_sha256 TEXT NOT NULL,
                provenance TEXT NOT NULL,
                CHECK(
                    (concept_uid IS NOT NULL) !=
                    (relation_uid IS NOT NULL)
                )
            );

            CREATE TABLE reviews (
                uid TEXT PRIMARY KEY,
                concept_uid TEXT REFERENCES concepts(uid),
                relation_uid TEXT REFERENCES relations(uid),
                decision TEXT NOT NULL
                    CHECK(decision IN (
                        'approved', 'rejected'
                    )),
                reviewer TEXT NOT NULL,
                note TEXT NOT NULL,
                created_at TEXT NOT NULL,
                CHECK(
                    (concept_uid IS NOT NULL) !=
                    (relation_uid IS NOT NULL)
                )
            );

            CREATE INDEX concepts_label_idx
                ON concepts(label);

            CREATE INDEX concepts_status_idx
                ON concepts(status);

            CREATE INDEX evidence_concept_idx
                ON evidence(concept_uid);

            CREATE INDEX evidence_relation_idx
                ON evidence(relation_uid);

            COMMIT;
        """)

    def _source(self, uid):
        uid = required_text(uid)

        row = self.sources.execute("""
            SELECT uid, content, provenance
            FROM units
            WHERE uid = ?
        """, (uid,)).fetchone()

        if row is None:
            raise ValueError("Unknown documentary source")

        provenance = json.loads(row["provenance"])

        if provenance.get("generated") is not False:
            raise ValueError("Generated source not accepted")

        digest = provenance.get("document_sha256", "")

        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("Invalid source digest")

        content_digest = hashlib.sha256(
            row["content"].encode("utf-8")
        ).hexdigest()

        return (
            uid,
            digest,
            content_digest,
            row["provenance"],
        )

    @contextmanager
    def _transaction(self):
        name = "rusca_" + uuid.uuid4().hex
        self.db.execute(f"SAVEPOINT {name}")
        try:
            yield
            self.db.execute(f"RELEASE SAVEPOINT {name}")
        except BaseException:
            self.db.execute(f"ROLLBACK TO SAVEPOINT {name}")
            self.db.execute(f"RELEASE SAVEPOINT {name}")
            raise

    def _prepare_sources(self, source_uids):
        if not isinstance(source_uids, (list, tuple)):
            raise ValueError("Source list required")

        if not source_uids:
            raise ValueError("At least one source required")

        return [
            self._source(uid)
            for uid in dict.fromkeys(source_uids)
        ]

    def _add_evidence(self, kind, uid, sources):
        concept_uid = uid if kind == "concept" else None
        relation_uid = uid if kind == "relation" else None

        for source in sources:
            self.db.execute("""
                INSERT INTO evidence VALUES (
                    ?, ?, ?, ?, ?, ?, ?
                )
            """, (
                uuid.uuid4().hex,
                concept_uid,
                relation_uid,
                *source,
            ))

    def add_concept(
        self, label, author, work, definition,
        source_uids, *, language="it",
        origin, producer
    ):
        values = [
            required_text(value)
            for value in (
                label, author, work, definition,
                language, origin, producer
            )
        ]

        if origin not in ("human", "generated"):
            raise ValueError("Invalid origin")

        sources = self._prepare_sources(source_uids)
        uid = uuid.uuid4().hex

        with self._transaction():
            self.db.execute("""
                INSERT INTO concepts (
                    uid, label, author, work,
                    definition, language, origin,
                    producer, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (uid, *values, timestamp()))

            self._add_evidence("concept", uid, sources)

        return uid

    def add_relation(
        self, subject_uid, predicate, object_uid,
        explanation, source_uids, *, origin, producer
    ):
        values = [
            required_text(value)
            for value in (
                subject_uid, predicate, object_uid,
                explanation, origin, producer
            )
        ]

        if origin not in ("human", "generated"):
            raise ValueError("Invalid origin")

        sources = self._prepare_sources(source_uids)
        uid = uuid.uuid4().hex

        with self._transaction():
            self.db.execute("""
                INSERT INTO relations (
                    uid, subject_uid, predicate,
                    object_uid, explanation,
                    origin, producer, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (uid, *values, timestamp()))

            self._add_evidence("relation", uid, sources)

        return uid

    def _target(self, kind):
        if kind == "concept":
            return "concepts", "concept_uid"

        if kind == "relation":
            return "relations", "relation_uid"

        raise ValueError("Invalid knowledge type")

    def verify_sources(self, kind, uid):
        _, column = self._target(kind)

        rows = self.db.execute(f"""
            SELECT source_uid, document_sha256,
                   content_sha256, provenance
            FROM evidence
            WHERE {column} = ?
        """, (uid,)).fetchall()

        if not rows:
            return False

        try:
            return all(
                tuple(row) == self._source(row["source_uid"])
                for row in rows
            )
        except ValueError:
            return False

    def review(self, kind, uid, decision, reviewer, note):
        table, _ = self._target(kind)

        if decision not in ("approved", "rejected"):
            raise ValueError("Invalid review decision")

        reviewer = required_text(reviewer)
        note = required_text(note)

        with self._transaction():
            if decision == "approved":
                if not self.verify_sources(kind, uid):
                    raise ValueError("Source verification failed")

                if kind == "relation":
                    row = self.db.execute("""
                        SELECT s.status, o.status
                        FROM relations AS r
                        JOIN concepts AS s
                            ON s.uid = r.subject_uid
                        JOIN concepts AS o
                            ON o.uid = r.object_uid
                        WHERE r.uid = ?
                    """, (uid,)).fetchone()

                    if row is None or tuple(row) != (
                        "approved", "approved"
                    ):
                        raise ValueError(
                            "Both concepts must be approved"
                        )

            cursor = self.db.execute(f"""
                UPDATE {table}
                SET status = ?
                WHERE uid = ?
            """, (decision, uid))

            if cursor.rowcount != 1:
                raise ValueError("Unknown knowledge item")

            self.db.execute("""
                INSERT INTO reviews VALUES (
                    ?, ?, ?, ?, ?, ?, ?
                )
            """, (
                uuid.uuid4().hex,
                uid if kind == "concept" else None,
                uid if kind == "relation" else None,
                decision,
                reviewer,
                note,
                timestamp(),
            ))

    def list_concepts(self, approved_only=True):
        query = "SELECT * FROM concepts"

        if approved_only:
            query += " WHERE status = 'approved'"

        query += " ORDER BY label, uid"

        return [
            dict(row)
            for row in self.db.execute(query)
            if not approved_only
            or self.verify_sources("concept", row["uid"])
        ]

    def list_relations(self, approved_only=True):
        query = """
            SELECT r.*
            FROM relations AS r
            JOIN concepts AS s ON s.uid = r.subject_uid
            JOIN concepts AS o ON o.uid = r.object_uid
        """

        if approved_only:
            query += """
                WHERE r.status = 'approved'
                AND s.status = 'approved'
                AND o.status = 'approved'
            """

        query += " ORDER BY r.uid"

        return [
            dict(row)
            for row in self.db.execute(query)
            if not approved_only or (
                self.verify_sources("relation", row["uid"])
                and self.verify_sources(
                    "concept", row["subject_uid"]
                )
                and self.verify_sources(
                    "concept", row["object_uid"]
                )
            )
        ]

    def close(self):
        self.db.close()
        self.sources.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
