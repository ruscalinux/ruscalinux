# SPDX-License-Identifier: GPL-3.0-or-later
"""Formative relevance classification.
Copyright (C) 2026 Nunzio Curcuruto.
"""

import copy
import json

from rusca_formative_execution import PROFILES
from rusca_formative_assessment import _validate_relevance


def classify_relevance(client, question, correction, sources):
    profile = copy.deepcopy(PROFILES["relevance"])
    parameters = profile["parameters"]

    schema = parameters["json_schema"]
    schema["properties"]["correction_uid"]["enum"] = [
        correction["uid"]
    ]

    payload = {
        "elaboration": question,
        "correction": correction,
        "documentary_sources": [
            source for source in sources
            if source["uid"] in correction["source_uids"]
        ],
    }

    response = client.chat(
        [
            {
                "role": "system",
                "content": profile["system_prompt"],
            },
            {
                "role": "user",
                "content": json.dumps(
                    payload, ensure_ascii=False
                ),
            },
        ],
        **parameters,
    )

    return _validate_relevance(response, correction)
