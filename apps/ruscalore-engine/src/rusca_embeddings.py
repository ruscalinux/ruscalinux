# SPDX-License-Identifier: GPL-3.0-or-later
"""Local embedding utilities for RuscaLinux."""

import json
import math
import struct
import urllib.request
import urllib.error


class EmbeddingError(RuntimeError):
    """Embedding generation or validation failed."""


def validate_vector(vector, dimensions=None):
    if not isinstance(vector, (list, tuple)) or not vector:
        raise EmbeddingError("Invalid embedding vector")

    if dimensions is not None and len(vector) != dimensions:
        raise EmbeddingError("Unexpected embedding dimensions")

    if not all(
        isinstance(x, (int, float))
        and not isinstance(x, bool)
        and math.isfinite(x)
        for x in vector
    ):
        raise EmbeddingError("Non-finite or invalid components")

    if not any(vector):
        raise EmbeddingError("Zero embedding vector")

    return vector


def cosine_similarity(a, b):
    validate_vector(a)
    validate_vector(b, len(a))

    dot = math.fsum(x * y for x, y in zip(a, b))
    norm_a = math.hypot(*a)
    norm_b = math.hypot(*b)

    score = dot / (norm_a * norm_b)
    return max(-1.0, min(1.0, score))


def pack_vector(vector):
    validate_vector(vector)
    return struct.pack(f"<{len(vector)}f", *vector)


def unpack_vector(data, dimensions=None):
    if not data or len(data) % 4:
        raise EmbeddingError("Invalid Float32 data")

    size = len(data) // 4

    if dimensions is not None and size != dimensions:
        raise EmbeddingError("Unexpected stored dimensions")

    vector = struct.unpack(f"<{size}f", data)
    return validate_vector(vector, dimensions)


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Reject all HTTP redirects."""

    def redirect_request(
        self, req, fp, code, msg, headers, newurl
    ):
        raise EmbeddingError(
            "HTTP redirects are forbidden"
        )


class EmbeddingClient:
    """Client for a local llama-server instance."""

    def __init__(
        self,
        port=18082,
        dimensions=None,
        timeout=120,
        api_key=None,
    ):
        port = int(port)

        if not 1 <= port <= 65535:
            raise ValueError("Invalid TCP port")

        self.url = (
            f"http://127.0.0.1:{port}/v1/embeddings"
        )
        self.dimensions = dimensions
        self.timeout = timeout
        self.api_key = api_key

        # Do not use environment-configured HTTP proxies.
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), NoRedirectHandler()
        )

    def embed(self, text):
        return self.embed_many([text])[0]

    def embed_many(self, texts):
        if not isinstance(texts, (list, tuple)) or not texts:
            raise ValueError("Expected a non-empty text sequence")

        if not all(
            isinstance(t, str) and t.strip()
            for t in texts
        ):
            raise ValueError("Empty or invalid input text")

        payload = json.dumps(
            {"input": list(texts)},
            ensure_ascii=False,
        ).encode("utf-8")

        headers = {"Content-Type": "application/json"}

        if self.api_key:
            headers["Authorization"] = (
                f"Bearer {self.api_key}"
            )

        request = urllib.request.Request(
            self.url,
            data=payload,
            headers=headers,
            method="POST",
        )

        try:
            with self.opener.open(
                request, timeout=self.timeout
            ) as response:
                result = json.load(response)

        except (OSError, ValueError) as exc:
            raise EmbeddingError(str(exc)) from exc

        try:
            items = sorted(
                result["data"],
                key=lambda item: item["index"],
            )

            indices = [item["index"] for item in items]

            if indices != list(range(len(texts))):
                raise EmbeddingError(
                    "Unexpected embedding response indices"
                )

            vectors = [
                validate_vector(
                    item["embedding"],
                    self.dimensions,
                )
                for item in items
            ]

            dimensions = len(vectors[0])

            for vector in vectors:
                validate_vector(vector, dimensions)

            if self.dimensions is None:
                self.dimensions = dimensions

            return vectors

        except (KeyError, TypeError, IndexError) as exc:
            raise EmbeddingError(
                "Invalid server response"
            ) from exc
