# SPDX-License-Identifier: GPL-3.0-or-later
"""Formative retrieval for RuscaLore.
Copyright (C) 2026 Nunzio Curcuruto.
"""

from rusca_rag import CulturalAssistant


class FormativeAssistant(CulturalAssistant):

    def __init__(self, *args, formation_store, **kwargs):
        super().__init__(*args, **kwargs)
        self.formation = formation_store

    def formative_candidates(self, sources):
        uids = list(dict.fromkeys(
            source["uid"] for source in sources
        ))

        if not uids:
            return []

        candidates = []

        for correction in self.formation.retrieve(uids):
            evidence = self.formation.verify_sources(
                correction["uid"]
            )

            candidates.append({
                "uid": correction["uid"],
                "category": correction["category"],
                "content": correction["content"],
                "source_uids": [
                    item["source_uid"] for item in evidence
                ],
            })

        return candidates
