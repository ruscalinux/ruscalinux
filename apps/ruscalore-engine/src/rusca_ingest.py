# SPDX-License-Identifier: GPL-3.0-or-later
"""Local cultural knowledge ingestion for RuscaLinux."""

import argparse
import hashlib
import json
import os
import tempfile
import time

from pathlib import Path
from rusca_reader import read_document, reading_units
from rusca_embeddings import EmbeddingClient
from rusca_knowledge import KnowledgeStore


def sha256_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(
            stream, "sha256"
        ).hexdigest()


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--document", required=True, type=Path)
    parser.add_argument("--prepared", required=True, type=Path)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--port", type=int, default=18083)

    args = parser.parse_args()

    started = time.monotonic()

    if args.database.exists():
        raise FileExistsError(
            "Database already exists"
        )

    document = read_document(args.document)

    with args.prepared.open(encoding="utf-8") as stream:
        units = [
            json.loads(line)
            for line in stream
            if line.strip()
        ]

    if not units:
        raise ValueError("No prepared units")

    if len({u["uid"] for u in units}) != len(units):
        raise ValueError("Duplicate unit identifiers")

    originals = {
        unit["uid"]: unit
        for unit in reading_units(
            document, size=300, overlap=40
        )
    }

    for unit in units:
        if unit["document_sha256"] != document.sha256:
            raise ValueError("Document SHA256 mismatch")

        original = originals.get(unit["uid"])

        if original is None:
            raise ValueError("Unknown reading unit")

        for field in (
            "content", "source",
            "word_start", "word_end",
        ):
            if unit[field] != original[field]:
                raise ValueError(
                    f"Source mismatch: {field}"
                )

        if unit["generated"] is not False:
            raise ValueError("Generated content forbidden")

        unit["filename"] = document.filename

    model_id = sha256_file(args.model)

    key = Path(
        os.environ["RUSCALORE_KEY_FILE"]
    ).read_text().strip()

    if not key:
        raise ValueError("Empty API key")

    client = EmbeddingClient(
        port=args.port,
        dimensions=1024,
        api_key=key,
    )

    print("RUSCALORE - CULTURAL INGESTION")
    print("=" * 60)

    print("Documento:", document.filename)
    print("SHA256 documento:", document.sha256)
    print("SHA256 modello:", model_id)
    print("Unità da indicizzare:", len(units))
    print("Dimensioni vettoriali: 1024")

    args.database.parent.mkdir(
        parents=True, exist_ok=True
    )

    with tempfile.TemporaryDirectory(
        prefix=".ingest-",
        dir=args.database.parent,
    ) as directory:

        temporary = Path(directory) / "index.sqlite"

        with KnowledgeStore(
            temporary, model_id, 1024
        ) as store:

            batch_size = 4

            for start in range(
                0, len(units), batch_size
            ):
                batch = units[
                    start:start + batch_size
                ]

                vectors = client.embed_many(
                    [unit["content"] for unit in batch]
                )

                for unit, vector in zip(batch, vectors):
                    store.add_unit(unit, vector)

                print(
                    f"Indicizzate: {store.count()}/{len(units)}",
                    flush=True,
                )

            assert store.count() == len(units)

            fts_count = store.db.execute(
                "SELECT COUNT(*) FROM units_fts"
            ).fetchone()[0]

            assert fts_count == len(units)

            integrity = store.db.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0]

            assert integrity == "ok"

            vector_bytes = store.db.execute(
                "SELECT SUM(length(embedding)) FROM units"
            ).fetchone()[0]

            assert vector_bytes == len(units) * 1024 * 4

        os.link(temporary, args.database)

    elapsed = time.monotonic() - started

    print("\nRISULTATI")
    print("-" * 60)

    print("Unità memorizzate:", len(units))
    print("Unità FTS5:", fts_count)
    print("Memoria vettoriale:", vector_bytes, "byte")
    print("Integrità SQLite:", integrity)
    print("Database:", args.database)
    print("Dimensione database:",
          args.database.stat().st_size, "byte")
    print("Tempo complessivo:", round(elapsed, 3), "s")

    print("\nINDICIZZAZIONE CULTURALE COMPLETATA")


if __name__ == "__main__":
    main()
