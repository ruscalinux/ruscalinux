# SPDX-License-Identifier: GPL-3.0-or-later
"""Read-only conceptual memory.
Copyright (C) 2026 Nunzio Curcuruto.
"""

import sqlite3
from pathlib import Path
from rusca_concepts import ConceptStore


class ReadOnlyConceptStore(ConceptStore):

    def __init__(self, path, knowledge_path):
        path = Path(path).resolve()
        knowledge_path = Path(knowledge_path).resolve()

        if path == knowledge_path:
            raise ValueError("Databases must be separate")

        self.sources = None
        self.db = None

        try:
            self.sources = self.open_readonly(knowledge_path)
            self.db = self.open_readonly(path)

            for connection, versions in (
                (self.sources, ("2",)),
                (self.db, ("1", "2")),
            ):
                row = connection.execute(
                    "SELECT value FROM metadata "
                    "WHERE key = 'schema_version'"
                ).fetchone()

                if row is None or row[0] not in versions:
                    raise ValueError("Unsupported database schema")

        except BaseException:
            for connection in (self.db, self.sources):
                if connection is not None:
                    connection.close()
            raise

    @staticmethod
    def open_readonly(path):
        connection = sqlite3.connect(
            path.as_uri() + "?mode=ro", uri=True
        )
        try:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA query_only=ON")
            connection.execute("PRAGMA foreign_keys=ON")
            return connection
        except BaseException:
            connection.close()
            raise

    def add_concept(self, *args, **kwargs):
        raise PermissionError("Read-only conceptual memory")

    def add_relation(self, *args, **kwargs):
        raise PermissionError("Read-only conceptual memory")

    def review(self, *args, **kwargs):
        raise PermissionError("Read-only conceptual memory")
