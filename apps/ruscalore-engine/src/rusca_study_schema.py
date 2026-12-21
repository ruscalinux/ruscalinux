# SPDX-License-Identifier: GPL-3.0-or-later
"""Structured cultural study generation.
Copyright (C) 2026 Nunzio Curcuruto.
"""


def object_schema(properties):
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def card_schema(concept, author, work, count):
    text = {"type": "string"}
    refs = {
        "type": "array",
        "items": {
            "type": "string",
            "enum": [f"F{i+1}" for i in range(count)],
        },
        "minItems": 1,
    }

    item = object_schema({
        "description": text,
        "sources": refs,
    })

    relation = object_schema({
        "predicate": text,
        "target": text,
        "explanation": text,
        "sources": refs,
    })

    def items(schema):
        return {
            "type": "array",
            "items": schema,
            "maxItems": 6,
        }

    return object_schema({
        "concept": {"type": "string", "enum": [concept]},
        "author": {"type": "string", "enum": [author]},
        "work": {"type": "string", "enum": [work]},
        "definition": text,
        "characteristics": items(item),
        "distinctions": items(item),
        "relations": items(relation),
        "sources": refs,
        "uncertainties": {
            "type": "array",
            "items": text,
        },
    })


class StructuredStudyClient:

    def __init__(self, client, schema):
        self.client = client
        self.schema = schema

    def chat(self, messages, **parameters):
        return self.client.chat(
            messages,
            json_schema=self.schema,
            **parameters,
        )
