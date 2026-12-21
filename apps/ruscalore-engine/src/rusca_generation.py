# SPDX-License-Identifier: GPL-3.0-or-later
"""Local authenticated language generation for RuscaLinux."""

import json
import urllib.request

from rusca_embeddings import NoRedirectHandler


class GenerationError(RuntimeError):
    """Language generation failure."""


class GenerationClient:
    """Local OpenAI-compatible generation client."""

    def __init__(
        self,
        port=18084,
        api_key=None,
        timeout=600,
    ):
        port = int(port)

        if not 1 <= port <= 65535:
            raise ValueError("Invalid TCP port")

        self.url = (
            f"http://127.0.0.1:{port}"
            "/v1/chat/completions"
        )

        self.api_key = api_key
        self.timeout = timeout

        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            NoRedirectHandler(),
        )

    def chat(
        self,
        messages,
        max_tokens=512,
        temperature=0.0,
        seed=42,
        *,
        json_schema=None,
    ):
        payload = {
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "seed": seed,
            "stream": False,
        }

        if json_schema is not None:

            if (
                not isinstance(json_schema, dict)
                or not json_schema
            ):
                raise GenerationError(
                    "JSON schema must be a non-empty object"
                )

            try:
                schema = json.loads(
                    json.dumps(
                        json_schema,
                        ensure_ascii=False,
                        allow_nan=False,
                    )
                )
            except (
                TypeError,
                ValueError,
                RecursionError,
            ) as exc:
                raise GenerationError(
                    "JSON schema is not serializable"
                ) from exc

            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": "ruscalore_response",
                    "strict": True,
                    "schema": schema,
                },
            }

        headers = {
            "Content-Type": "application/json",
        }

        if self.api_key:
            headers["Authorization"] = (
                f"Bearer {self.api_key}"
            )

        request = urllib.request.Request(
            self.url,
            data=json.dumps(
                payload,
                ensure_ascii=False,
            ).encode("utf-8"),
            headers=headers,
            method="POST",
        )

        try:
            with self.opener.open(
                request,
                timeout=self.timeout,
            ) as response:
                result = json.load(response)

        except (OSError, ValueError, RuntimeError) as exc:
            raise GenerationError(str(exc)) from exc

        try:
            choice = result["choices"][0]
            content = choice["message"]["content"]

            if not isinstance(content, str):
                raise GenerationError(
                    "Invalid generated content"
                )

            return {
                "content": content,
                "finish_reason": choice.get(
                    "finish_reason"
                ),
                "usage": result.get("usage", {}),
                "timings": result.get("timings", {}),
            }

        except (KeyError, IndexError, TypeError) as exc:
            raise GenerationError(
                "Invalid generation response"
            ) from exc
