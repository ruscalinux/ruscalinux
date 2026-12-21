# SPDX-License-Identifier: GPL-3.0-or-later
"""Read-only cultural knowledge access.
Copyright (C) 2026 Nunzio Curcuruto.
"""

import sqlite3
from pathlib import Path
from rusca_knowledge import KnowledgeStore


class ReadOnlyKnowledgeStore(KnowledgeStore):

    def __init__(self, path, model_id, dimensions):
        self.dimensions = dimensions
        uri = Path(path).resolve().as_uri() + "?mode=ro"
        self.db = sqlite3.connect(uri, uri=True)
        self.db.row_factory = sqlite3.Row

        try:
            self.db.execute("PRAGMA query_only=ON")

            metadata = dict(self.db.execute(
                "SELECT key, value FROM metadata"
            ))

            expected = {
                "schema_version": "2",
                "model_id": model_id,
                "dimensions": str(dimensions),
                "vector_format": "float32-le",
            }

            for key, value in expected.items():
                if metadata.get(key) != value:
                    raise ValueError(
                        f"Incompatible metadata: {key}"
                    )

        except Exception:
            self.db.close()
            raise

    def add(self, *args, **kwargs):
        raise PermissionError("Read-only knowledge store")

    def add_unit(self, *args, **kwargs):
        raise PermissionError("Read-only knowledge store")
