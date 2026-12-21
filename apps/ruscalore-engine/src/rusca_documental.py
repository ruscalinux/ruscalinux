# SPDX-License-Identifier: GPL-3.0-or-later
"""Local documentary elaboration.
Copyright (C) 2026 Nunzio Curcuruto.
"""

import os
from pathlib import Path

from rusca_embeddings import EmbeddingClient
from rusca_generation import GenerationClient
from rusca_knowledge_readonly import ReadOnlyKnowledgeStore
from rusca_rag import CulturalAssistant


MODEL_ID = (
    "950f4a8e5e19477a6d3c26d2f162233c"
    "20002c601f75e4b002e3239997821167"
)


def read_key(name):
    key = Path(os.environ[name]).read_text().strip()
    if not key:
        raise ValueError("Empty authentication key")
    return key


def answer_documental(question, database, *, clients=None):
    if clients is None:
        embedding = EmbeddingClient(port=18083, dimensions=1024, api_key=read_key("RUSCALORE_KEY_FILE"))
        generation = GenerationClient(port=18085, timeout=600, api_key=read_key("RUSCALORE_LLM_KEY_FILE"))
        model_id, dimensions = MODEL_ID, 1024
    else:
        generation, embedding, model_id, dimensions = clients

    with ReadOnlyKnowledgeStore(
        database, model_id, dimensions
    ) as store:
        assistant = CulturalAssistant(
            store,
            embedding,
            generation,
            retrieval_mode="hybrid",
        )

        return assistant.answer(
            question,
            limit=4,
            max_tokens=1024,
        )
