# SPDX-License-Identifier: GPL-3.0-or-later
"""Cultural revision integration.
Copyright (C) 2026 Nunzio Curcuruto.
"""

from uuid import uuid4

from pathlib import Path
from rusca_runtime import NeuralSession
from rusca_study_schema import card_schema, StructuredStudyClient
from rusca_formation import load_report, validate_report, revise, sha256_file


def revise_study(database, previous_path, observations, *, expected_sha256, model):
    observations = observations.strip()
    if not observations:
        raise ValueError("Inserisci le osservazioni critiche.")

    if sha256_file(previous_path) != expected_sha256:
        raise ValueError("Il rapporto originale è stato modificato.")

    previous = load_report(previous_path)
    card = validate_report(previous)

    with NeuralSession() as session:
        client = session.generation(model)
        client = StructuredStudyClient(
            client,
            card_schema(
                card["concept"],
                card["author"],
                card["work"],
                len(previous["sources"]),
            ),
        )

        report = revise(
            database,
            client,
            previous_path,
            [observations],
            model=Path(model).name,
            experiment=f"revision-{uuid4()}",
        )

        if (
            report["parent_sha256"] != expected_sha256
            or sha256_file(previous_path) != expected_sha256
        ):
            raise ValueError("Integrità del rapporto non confermata.")

        return report
