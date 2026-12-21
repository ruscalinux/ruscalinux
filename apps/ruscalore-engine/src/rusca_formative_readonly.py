# SPDX-License-Identifier: GPL-3.0-or-later
"""Read-only formative knowledge access.
Copyright (C) 2026 Nunzio Curcuruto.
"""

import hashlib
import sqlite3
from pathlib import Path
from rusca_formative import FormativeStore


class ReadOnlyFormativeStore(FormativeStore):

    def __init__(self, path, knowledge_path):
        self.path = Path(path).resolve()
        self.knowledge_path = Path(knowledge_path).resolve()

        if self.path == self.knowledge_path:
            raise ValueError("Invalid database paths")

        self.corpus_sha256 = hashlib.sha256(
            self.knowledge_path.read_bytes()
        ).hexdigest()

        self.db = None

        try:
            self.db = sqlite3.connect(
                self.path.as_uri() + "?mode=ro",
                uri=True,
                timeout=10,
            )
            self.db.row_factory = sqlite3.Row
            self.db.execute("PRAGMA query_only=ON")
            self.db.execute("PRAGMA foreign_keys=ON")
            self._initialize()

        except Exception:
            self.close()
            raise
