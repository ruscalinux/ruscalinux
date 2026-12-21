# SPDX-License-Identifier: GPL-3.0-or-later
"""Documentary retrieval of approved cultural concepts.
Copyright (C) 2026 Nunzio Curcuruto.
"""


def concept_candidates(store, sources):
    available = {source["uid"] for source in sources}

    if not available:
        return []

    candidates = []

    for concept in store.list_concepts():
        evidence = store.db.execute(
            "SELECT source_uid FROM evidence "
            "WHERE concept_uid = ? ORDER BY source_uid",
            (concept["uid"],)
        )

        required = sorted({
            row["source_uid"] for row in evidence
        })

        if not required or not set(required).issubset(available):
            continue

        candidates.append({
            "uid": concept["uid"],
            "label": concept["label"],
            "author": concept["author"],
            "work": concept["work"],
            "definition": concept["definition"],
            "source_uids": required,
        })

    return candidates


def rank_candidates(question, candidates, limit=8):
    import re
    import unicodedata

    if type(limit) is not int or limit < 1:
        raise ValueError("Invalid candidate limit")

    def terms(text):
        text = unicodedata.normalize("NFKC", text).casefold()
        return set(re.findall(r"\b\w{3,}\b", text))

    query = terms(question)

    def ranking(candidate):
        label = terms(candidate["label"])
        definition = terms(candidate["definition"])

        score = (
            3 * len(query & label)
            + len(query & definition)
        )

        return (-score, candidate["uid"])

    return sorted(candidates, key=ranking)[:limit]
