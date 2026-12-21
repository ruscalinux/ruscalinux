# SPDX-License-Identifier: GPL-3.0-or-later
"""Persistent local knowledge index for RuscaLinux."""

import json
import re
import sqlite3

from rusca_embeddings import (
    cosine_similarity,
    pack_vector,
    unpack_vector,
    validate_vector,
)


class KnowledgeStore:
    """SQLite-based lexical and semantic knowledge store."""

    def __init__(self, path, model_id, dimensions):
        self.dimensions = dimensions
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row

        try:
            self._initialize(model_id)
        except Exception:
            self.db.close()
            raise

    def _initialize(self, model_id):
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS metadata (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS units (
                id INTEGER PRIMARY KEY,
                uid TEXT NOT NULL UNIQUE,
                author TEXT NOT NULL,
                title TEXT NOT NULL,
                section TEXT NOT NULL,
                content TEXT NOT NULL,
                embedding BLOB NOT NULL,
                provenance TEXT NOT NULL DEFAULT '{}'
            );

            CREATE VIRTUAL TABLE IF NOT EXISTS units_fts
            USING fts5(
                author,
                title,
                section,
                content,
                tokenize='unicode61'
            );
        """)

        expected = {
            "schema_version": "2",
            "model_id": model_id,
            "dimensions": str(self.dimensions),
            "vector_format": "float32-le",
        }

        with self.db:
            for key, value in expected.items():
                row = self.db.execute(
                    "SELECT value FROM metadata WHERE key = ?",
                    (key,),
                ).fetchone()

                if row is None:
                    self.db.execute(
                        "INSERT INTO metadata VALUES (?, ?)",
                        (key, value),
                    )
                elif row["value"] != value:
                    raise ValueError(
                        f"Incompatible index metadata: {key}"
                    )

    def add(
        self, uid, author, title,
        section, content, vector, provenance=None
    ):
        if not uid.strip() or not content.strip():
            raise ValueError("Empty identifier or content")

        validate_vector(vector, self.dimensions)
        blob = pack_vector(vector)

        provenance_json = json.dumps(
            provenance or {},
            ensure_ascii=False,
            sort_keys=True,
            allow_nan=False,
        )

        with self.db:
            cursor = self.db.execute("""
                INSERT INTO units (
                    uid, author, title,
                    section, content, embedding, provenance
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(uid) DO UPDATE SET
                    author = excluded.author,
                    title = excluded.title,
                    section = excluded.section,
                    content = excluded.content,
                    embedding = excluded.embedding,
                    provenance = excluded.provenance
                RETURNING id
            """, (
                uid, author, title,
                section, content, blob, provenance_json
            ))

            row_id = cursor.fetchone()[0]
            cursor.close()

            self.db.execute(
                "DELETE FROM units_fts WHERE rowid = ?",
                (row_id,),
            )

            self.db.execute("""
                INSERT INTO units_fts (
                    rowid, author, title, section, content
                ) VALUES (?, ?, ?, ?, ?)
            """, (
                row_id, author, title, section, content
            ))

    @staticmethod
    def _decode_row(row):
        item = dict(row)
        item["provenance"] = json.loads(
            item["provenance"]
        )
        return item

    def add_unit(self, unit, vector):
        """Store a reading unit with its source metadata."""

        required = (
            "uid", "document_sha256", "filename",
            "author", "title", "work", "language",
            "source_type", "source", "section",
            "word_start", "word_end", "generated",
            "content",
        )

        for field in required:
            if field not in unit:
                raise ValueError(
                    f"Missing unit field: {field}"
                )

        if not re.fullmatch(
            r"[0-9a-f]{64}",
            unit["document_sha256"],
        ):
            raise ValueError("Invalid document SHA256")

        if type(unit["generated"]) is not bool:
            raise ValueError("Invalid generated flag")

        start = unit["word_start"]
        end = unit["word_end"]

        if (
            type(start) is not int
            or type(end) is not int
            or start < 0
            or end <= start
            or end - start != len(unit["content"].split())
        ):
            raise ValueError("Invalid word positions")

        provenance = {
            key: value
            for key, value in unit.items()
            if key not in {
                "uid", "author", "title",
                "section", "content",
            }
        }

        self.add(
            uid=unit["uid"],
            author=unit["author"],
            title=unit["title"],
            section=unit["section"],
            content=unit["content"],
            vector=vector,
            provenance=provenance,
        )

    def count(self):
        return self.db.execute(
            "SELECT COUNT(*) FROM units"
        ).fetchone()[0]

    def lexical_search(self, query, limit=10):
        terms = re.findall(r"\w+", query.lower())

        if not terms:
            return []

        expression = " OR ".join(
            f'"{term}"' for term in dict.fromkeys(terms)
        )

        rows = self.db.execute("""
            SELECT
                u.id, u.uid, u.author, u.title,
                u.section, u.content, u.provenance,
                bm25(units_fts) AS score
            FROM units_fts
            JOIN units AS u ON u.id = units_fts.rowid
            WHERE units_fts MATCH ?
            ORDER BY score ASC, u.id ASC
            LIMIT ?
        """, (expression, limit))

        return [self._decode_row(row) for row in rows]

    def semantic_search(self, vector, limit=10):
        validate_vector(vector, self.dimensions)

        results = []

        rows = self.db.execute("""
            SELECT id, uid, author, title,
                   section, content, embedding, provenance
            FROM units
        """)

        for row in rows:
            item = self._decode_row(row)

            stored = unpack_vector(
                item.pop("embedding"),
                self.dimensions,
            )

            item["score"] = cosine_similarity(
                vector, stored
            )

            results.append(item)

        results.sort(
            key=lambda item: (-item["score"], item["id"])
        )

        return results[:limit]

    def hybrid_search(
        self, query, vector, limit=10, k=60
    ):
        candidates = max(limit * 4, 20)

        lexical = self.lexical_search(
            query, candidates
        )

        semantic = self.semantic_search(
            vector, candidates
        )

        combined = {}

        for method, results in (
            ("lexical", lexical),
            ("semantic", semantic),
        ):
            for rank, item in enumerate(results, 1):
                uid = item["uid"]

                if uid not in combined:
                    combined[uid] = dict(item)
                    combined[uid]["score"] = 0.0

                combined[uid]["score"] += 1 / (k + rank)
                combined[uid][method + "_rank"] = rank

        results = sorted(
            combined.values(),
            key=lambda item: (-item["score"], item["id"]),
        )

        return results[:limit]

    def close(self):
        self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
