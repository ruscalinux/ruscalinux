"""RuscaLore: persistent formative corrections."""

import hashlib
import json
import sqlite3
import uuid

from datetime import datetime, timezone
from pathlib import Path

from rusca_formation import (
    load_sources,
    verify_documentary_sources,
    FormationError,
)


SCHEMA_VERSION = "2"

CATEGORIES = frozenset({
    "linguistic",
    "logical",
    "conceptual",
    "factual",
    "interpretative",
    "methodological",
})

ORIGINS = frozenset({
    "human",
    "model",
    "assistant_proposed",
})


class FormativeError(ValueError):
    """Invalid formative operation."""


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def required_text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise FormativeError(
            f"Invalid text: {field}"
        )
    return value


def canonical_json(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def content_digest(value):
    return hashlib.sha256(
        canonical_json(value).encode("utf-8")
    ).hexdigest()


SCHEMA = """
CREATE TABLE metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE corrections (
    uid TEXT PRIMARY KEY,
    category TEXT NOT NULL CHECK (
        category IN (
            'linguistic',
            'logical',
            'conceptual',
            'factual',
            'interpretative',
            'methodological'
        )
    ),
    origin TEXT NOT NULL CHECK (
        origin IN (
            'human',
            'model',
            'assistant_proposed'
        )
    ),
    producer TEXT NOT NULL,
    content TEXT NOT NULL,
    content_sha256 TEXT NOT NULL,
    context TEXT NOT NULL,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (
            status IN (
                'pending',
                'approved',
                'rejected'
            )
        )
);

CREATE TABLE evidence (
    correction_uid TEXT NOT NULL
        REFERENCES corrections(uid),
    source_uid TEXT NOT NULL,
    document_sha256 TEXT NOT NULL,
    content_sha256 TEXT NOT NULL,
    position INTEGER NOT NULL
        CHECK (position >= 0),
    PRIMARY KEY (correction_uid, source_uid),
    UNIQUE (correction_uid, position)
);

CREATE TABLE reviews (
    id INTEGER PRIMARY KEY,
    correction_uid TEXT NOT NULL
        REFERENCES corrections(uid),
    decision TEXT NOT NULL CHECK (
        decision IN ('approved', 'rejected')
    ),
    reviewer TEXT NOT NULL,
    note TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE applications (
    id INTEGER PRIMARY KEY,
    correction_uid TEXT NOT NULL
        REFERENCES corrections(uid),
    experiment TEXT NOT NULL,
    model TEXT NOT NULL,
    report_sha256 TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (correction_uid, report_sha256)
);

CREATE INDEX evidence_source_idx
    ON evidence(source_uid);

CREATE INDEX corrections_status_idx
    ON corrections(status);

CREATE INDEX reviews_correction_idx
    ON reviews(correction_uid);

CREATE INDEX applications_correction_idx
    ON applications(correction_uid);
"""


class FormativeStore:

    def __init__(self, path, knowledge_path):
        self.path = Path(path).resolve()
        self.knowledge_path = Path(
            knowledge_path
        ).resolve()

        if self.path == self.knowledge_path:
            raise FormativeError(
                "Database paths must be different"
            )

        if not self.knowledge_path.is_file():
            raise FormativeError(
                "Documentary database not found"
            )

        self.corpus_sha256 = hashlib.sha256(
            self.knowledge_path.read_bytes()
        ).hexdigest()

        self.db = None

        try:
            self.db = sqlite3.connect(
                self.path,
                timeout=10,
            )

            self.db.row_factory = sqlite3.Row

            self.db.execute(
                "PRAGMA foreign_keys = ON"
            )

            self._initialize()

        except Exception:
            self.close()
            raise

    def _initialize(self):
        tables = {
            row[0]
            for row in self.db.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type = 'table'"
            )
        }

        if not tables:
            try:
                self.db.executescript(
                    "BEGIN IMMEDIATE;\n" + SCHEMA
                )

                self.db.executemany(
                    "INSERT INTO metadata "
                    "(key, value) VALUES (?, ?)",
                    [
                        (
                            "schema_version",
                            SCHEMA_VERSION,
                        ),
                        (
                            "corpus_sha256",
                            self.corpus_sha256,
                        ),
                        (
                            "created_at",
                            timestamp(),
                        ),
                    ],
                )

                self.db.commit()

            except Exception:
                self.db.rollback()
                raise

        else:
            expected = {
                "metadata",
                "corrections",
                "evidence",
                "reviews",
                "applications",
            }

            if not expected.issubset(tables):
                raise FormativeError(
                    "Invalid formative database"
                )

        metadata = dict(
            self.db.execute(
                "SELECT key, value FROM metadata"
            ).fetchall()
        )

        if metadata.get(
            "schema_version"
        ) != SCHEMA_VERSION:
            raise FormativeError(
                "Unsupported schema version"
            )

        if metadata.get(
            "corpus_sha256"
        ) != self.corpus_sha256:
            raise FormativeError(
                "Documentary corpus mismatch"
            )

    def _prepare_sources(self, source_uids):
        current = hashlib.sha256(
            self.knowledge_path.read_bytes()
        ).hexdigest()

        if current != self.corpus_sha256:
            raise FormativeError(
                "Documentary corpus changed"
            )

        try:
            sources = load_sources(
                self.knowledge_path,
                source_uids,
            )

            evidence = verify_documentary_sources(
                sources,
                self.knowledge_path,
            )

        except FormationError as exc:
            raise FormativeError(
                str(exc)
            ) from exc

        current = hashlib.sha256(
            self.knowledge_path.read_bytes()
        ).hexdigest()

        if current != self.corpus_sha256:
            raise FormativeError(
                "Documentary corpus changed"
            )

        return evidence

    def _get(self, uid):
        required_text(uid, "uid")

        row = self.db.execute(
            "SELECT * FROM corrections WHERE uid = ?",
            (uid,),
        ).fetchone()

        if row is None:
            raise FormativeError(
                "Unknown correction"
            )

        return dict(row)

    @staticmethod
    def _payload(row):
        return {
            "category": row["category"],
            "origin": row["origin"],
            "producer": row["producer"],
            "content": row["content"],
            "context": row["context"],
        }

    def add_correction(
        self,
        content,
        source_uids,
        *,
        category,
        origin,
        producer,
        context,
    ):
        required_text(content, "content")
        required_text(producer, "producer")
        required_text(context, "context")

        if not isinstance(
            category, str
        ) or category not in CATEGORIES:
            raise FormativeError(
                "Invalid category"
            )

        if not isinstance(
            origin, str
        ) or origin not in ORIGINS:
            raise FormativeError(
                "Invalid origin"
            )

        evidence = self._prepare_sources(
            source_uids
        )

        uid = str(uuid.uuid4())

        payload = {
            "category": category,
            "origin": origin,
            "producer": producer,
            "content": content,
            "context": context,
        }

        digest = content_digest({
            "correction": payload,
            "evidence": [
                {
                    "source_uid": item["uid"],
                    "document_sha256":
                        item["document_sha256"],
                    "content_sha256":
                        item["content_sha256"],
                    "position": position,
                }
                for position, item in enumerate(evidence)
            ],
        })

        with self.db:
            self.db.execute(
                """
                INSERT INTO corrections (
                    uid,
                    category,
                    origin,
                    producer,
                    content,
                    content_sha256,
                    context,
                    created_at,
                    status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    uid,
                    category,
                    origin,
                    producer,
                    content,
                    digest,
                    context,
                    timestamp(),
                    "pending",
                ),
            )

            self.db.executemany(
                """
                INSERT INTO evidence (
                    correction_uid,
                    source_uid,
                    document_sha256,
                    content_sha256,
                    position
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (
                        uid,
                        item["uid"],
                        item["document_sha256"],
                        item["content_sha256"],
                        position,
                    )
                    for position, item
                    in enumerate(evidence)
                ],
            )

        return uid

    def verify_sources(self, uid):
        correction = self._get(uid)

        stored = [
            dict(row)
            for row in self.db.execute(
                """
                SELECT
                    source_uid,
                    document_sha256,
                    content_sha256,
                    position
                FROM evidence
                WHERE correction_uid = ?
                ORDER BY position
                """,
                (uid,),
            )
        ]

        if not stored:
            raise FormativeError(
                "Correction without evidence"
            )

        if content_digest({
            "correction": self._payload(correction),
            "evidence": stored,
        }) != correction["content_sha256"]:
            raise FormativeError(
                "Correction or evidence changed"
            )

        current = self._prepare_sources([
            row["source_uid"]
            for row in stored
        ])

        expected = [
            {
                "source_uid": item["uid"],
                "document_sha256":
                    item["document_sha256"],
                "content_sha256":
                    item["content_sha256"],
                "position": position,
            }
            for position, item in enumerate(current)
        ]

        if stored != expected:
            raise FormativeError(
                "Correction evidence changed"
            )

        return [
            {
                key: value
                for key, value in item.items()
                if key != "position"
            }
            for item in stored
        ]

    def review(
        self,
        uid,
        decision,
        reviewer,
        note,
    ):
        required_text(reviewer, "reviewer")
        required_text(note, "note")

        if decision not in (
            "approved",
            "rejected",
        ):
            raise FormativeError(
                "Invalid review decision"
            )

        with self.db:
            self.db.execute("BEGIN IMMEDIATE")

            self._get(uid)

            if decision == "approved":
                self.verify_sources(uid)

            self.db.execute(
                """
                INSERT INTO reviews (
                    correction_uid,
                    decision,
                    reviewer,
                    note,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    uid,
                    decision,
                    reviewer,
                    note,
                    timestamp(),
                ),
            )

            self.db.execute(
                "UPDATE corrections "
                "SET status = ? WHERE uid = ?",
                (decision, uid),
            )

    def _verify_approval(self, uid):
        correction = self._get(uid)

        if correction["status"] != "approved":
            raise FormativeError(
                "Correction not approved"
            )

        review = self.db.execute(
            """
            SELECT decision
            FROM reviews
            WHERE correction_uid = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (uid,),
        ).fetchone()

        if review is None or (
            review["decision"] != "approved"
        ):
            raise FormativeError(
                "Approval history mismatch"
            )

        return self.verify_sources(uid)

    def list_corrections(
        self,
        approved_only=True,
    ):
        if type(approved_only) is not bool:
            raise FormativeError(
                "Invalid approval filter"
            )

        query = "SELECT * FROM corrections"

        if approved_only:
            query += " WHERE status = 'approved'"

        query += " ORDER BY created_at, uid"

        rows = [
            dict(row)
            for row in self.db.execute(query)
        ]

        if approved_only:
            for row in rows:
                self._verify_approval(row["uid"])

        return rows

    def retrieve(self, source_uids):
        self._prepare_sources(source_uids)

        placeholders = ",".join(
            "?" for _ in source_uids
        )

        rows = self.db.execute(
            f"""
            SELECT DISTINCT c.*
            FROM corrections AS c
            JOIN evidence AS e
                ON e.correction_uid = c.uid
            WHERE c.status = 'approved'
                AND e.source_uid IN ({placeholders})
            ORDER BY c.created_at, c.uid
            """,
            tuple(source_uids),
        ).fetchall()

        requested = set(source_uids)
        result = []

        for row in rows:
            evidence = self._verify_approval(
                row["uid"]
            )

            linked = {
                item["source_uid"]
                for item in evidence
            }

            if linked.issubset(requested):
                result.append(dict(row))

        return result

    def record_application(
        self,
        uid,
        *,
        experiment,
        model,
        report_sha256,
    ):
        required_text(experiment, "experiment")
        required_text(model, "model")

        if (
            not isinstance(report_sha256, str)
            or len(report_sha256) != 64
            or any(
                char not in "0123456789abcdef"
                for char in report_sha256
            )
        ):
            raise FormativeError(
                "Invalid report SHA256"
            )

        with self.db:
            self.db.execute("BEGIN IMMEDIATE")

            self._verify_approval(uid)

            self.db.execute(
                """
                INSERT INTO applications (
                    correction_uid,
                    experiment,
                    model,
                    report_sha256,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    uid,
                    experiment,
                    model,
                    report_sha256,
                    timestamp(),
                ),
            )

    def close(self):
        if self.db is not None:
            self.db.close()
            self.db = None

    def __enter__(self):
        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback,
    ):
        self.close()
