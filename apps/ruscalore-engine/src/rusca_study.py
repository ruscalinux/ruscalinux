# SPDX-License-Identifier: GPL-3.0-or-later
"""Cultural study integration.
Copyright (C) 2026 Nunzio Curcuruto.
"""

from uuid import uuid4
from rusca_study_schema import card_schema, StructuredStudyClient

from pathlib import Path
from rusca_runtime import NeuralSession
from rusca_formation import study, load_sources


def study_concept(database, source_uids, concept, *, model):
    if not 1 <= len(source_uids) <= 4:
        raise ValueError("Seleziona da una a quattro fonti.")

    sources = load_sources(database, source_uids)
    identities = {
        (source["author"], source["work"])
        for source in sources
    }

    if len(identities) != 1:
        raise ValueError("Seleziona fonti della stessa opera.")

    author, work = identities.pop()

    with NeuralSession() as session:
        client = session.generation(model)
        client = StructuredStudyClient(
            client,
            card_schema(
                concept.strip(), author, work, len(sources)
            ),
        )

        return study(
            database,
            client,
            source_uids,
            concept=concept.strip(),
            author=author,
            work=work,
            model=Path(model).name,
            experiment=f"study-{uuid4()}",
        )
