# SPDX-License-Identifier: GPL-3.0-or-later
"""Local context management for RuscaLinux.
Copyright (C) 2026 Nunzio Curcuruto.
"""

import json
from urllib.request import Request


class ContextBudget:

    def __init__(self, client, capacity=8192, reserve=256):
        if not 0 <= reserve < capacity:
            raise ValueError("Invalid context budget")
        self.client = client
        self.capacity = capacity
        self.reserve = reserve

    def request(self, endpoint, payload):
        if endpoint not in ("apply-template", "tokenize"):
            raise ValueError("Unsupported endpoint")

        headers = {"Content-Type": "application/json"}
        if self.client.api_key:
            headers["Authorization"] = (
                f"Bearer {self.client.api_key}"
            )

        url = self.client.url.rsplit("/v1/", 1)[0]
        request = Request(
            url + "/" + endpoint,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers=headers,
            method="POST",
        )

        with self.client.opener.open(request, timeout=30) as response:
            return json.load(response)

    def count(self, messages):
        prompt = self.request("apply-template", {
            "messages": messages,
            "add_generation_prompt": True,
        })["prompt"]

        tokens = self.request("tokenize", {
            "content": prompt,
            "add_special": True,
            "parse_special": True,
        })["tokens"]

        if not isinstance(tokens, list) or not all(
            type(token) is int for token in tokens
        ):
            raise ValueError("Invalid tokenizer response")

        return len(tokens)

    def fits(self, messages, max_tokens):
        if max_tokens <= 0:
            raise ValueError("Invalid generation budget")
        return (
            self.count(messages) + max_tokens + self.reserve
            <= self.capacity
        )


def fit_items(budget, messages, items, heading, max_tokens):
    accepted = []
    omitted = []

    if not budget.fits(messages, max_tokens):
        raise ValueError("Contesto documentale troppo esteso.")

    for item in items:
        trial = [dict(message) for message in messages]
        trial[1]["content"] += (
            "\n\n" + heading + "\n"
            + json.dumps(accepted + [item], ensure_ascii=False)
        )

        if budget.fits(trial, max_tokens):
            accepted.append(item)
        else:
            omitted.append(item)

    return accepted, omitted
