# SPDX-License-Identifier: GPL-3.0-or-later
"""Persistent formative verification transport.

Reuses the original execution engine.
No automatic retries or approvals.
"""

import copy
import hashlib
import json
import os
import fcntl

from pathlib import Path

from rusca_generation import GenerationError
from rusca_formation import sha256_file

from rusca_formative_execution import (
    execute,
    verify_record,
    PROFILES,
)

from rusca_formative_session import verify_session

from rusca_formative_revision import (
    save_record,
    load_record,
)


VERIFICATION_RUNNER_VERSION = "0.1"


class VerificationRunnerError(RuntimeError):
    """Unsafe or incomplete verification operation."""


def _require(condition, message):

    if not condition:
        raise VerificationRunnerError(message)


def _digest(value):

    return hashlib.sha256(
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()


def _exists(path):

    return os.path.lexists(path)


def _read(path, expected=None):

    _require(
        path.is_file() and not path.is_symlink(),
        "Invalid persistent record",
    )

    if expected is None:

        raw = json.loads(
            path.read_text(encoding="utf-8")
        )

        expected = raw["record_sha256"]

    return load_record(
        path,
        expected_sha256=expected,
    )


def _record(stage, **payload):

    return {
        "verification_runner_version":
            VERIFICATION_RUNNER_VERSION,
        "stage": stage,
        "automatic_retry": False,
        "automatic_approval": False,
        "response_origin_verified": False,
        "model_identity_verified": False,
        **copy.deepcopy(payload),
    }


def _check(record, stage):

    _require(
        record.get("verification_runner_version")
        == VERIFICATION_RUNNER_VERSION,
        "Unsupported runner version",
    )

    _require(
        record.get("stage") == stage,
        "Incorrect persistent stage",
    )

    for flag in (
        "automatic_retry",
        "automatic_approval",
        "response_origin_verified",
        "model_identity_verified",
    ):

        _require(
            record.get(flag) is False,
            "Unexpected record flag",
        )


class PersistentClient:

    def __init__(
        self,
        directory,
        client,
        context_sha256,
        correction_uid,
    ):

        self.directory = directory
        self.client = client
        self.context_sha256 = context_sha256
        self.correction_uid = correction_uid
        self.position = 0
        self.associations = []

    def chat(self, messages, **parameters):

        _require(
            self.position < 2,
            "Unexpected additional verifier",
        )

        verifier = ("relevance", "dual")[self.position]

        profile = copy.deepcopy(PROFILES[verifier])

        profile["parameters"]["json_schema"][
            "properties"
        ]["correction_uid"]["enum"] = [
            self.correction_uid
        ]

        _require(
            parameters == profile["parameters"],
            "Verifier parameters changed",
        )

        _require(
            messages[0]["content"]
            == profile["system_prompt"],
            "Verifier prompt changed",
        )

        request = {
            "messages": copy.deepcopy(messages),
            "parameters": copy.deepcopy(parameters),
        }

        attempt_path = (
            self.directory / f"{verifier}-attempt.json"
        )

        response_path = (
            self.directory / f"{verifier}-response.json"
        )

        failure_path = (
            self.directory / f"{verifier}-failure.json"
        )

        _require(
            not _exists(failure_path),
            f"Previous {verifier} failure",
        )

        if _exists(attempt_path):

            attempt = _read(attempt_path)

            _check(attempt, "attempt")

            _require(
                attempt["context_sha256"]
                == self.context_sha256
                and attempt["verifier"] == verifier
                and attempt["request"] == request
                and attempt["request_sha256"]
                == _digest(request),
                "Persistent request mismatch",
            )

            _require(
                _exists(response_path),
                f"Unresolved {verifier} attempt",
            )

        else:

            _require(
                not _exists(response_path),
                "Orphan response",
            )

            attempt_sha256 = save_record(
                attempt_path,
                _record(
                    "attempt",
                    verifier=verifier,
                    context_sha256=self.context_sha256,
                    request=request,
                    request_sha256=_digest(request),
                ),
            )

            try:

                response = self.client.chat(
                    copy.deepcopy(messages),
                    **copy.deepcopy(parameters),
                )

                response = copy.deepcopy(response)

                response_sha256 = _digest(response)

            except GenerationError as exc:

                save_record(
                    failure_path,
                    _record(
                        "failure",
                        verifier=verifier,
                        attempt_sha256=attempt_sha256,
                        error="generation_error",
                    ),
                )

                raise VerificationRunnerError(
                    f"{verifier} generation failed"
                ) from exc

            except (
                TypeError,
                ValueError,
                UnicodeError,
                RecursionError,
            ) as exc:

                save_record(
                    failure_path,
                    _record(
                        "failure",
                        verifier=verifier,
                        attempt_sha256=attempt_sha256,
                        error="invalid_response",
                    ),
                )

                raise VerificationRunnerError(
                    f"{verifier} response invalid"
                ) from exc

            save_record(
                response_path,
                _record(
                    "response",
                    verifier=verifier,
                    context_sha256=self.context_sha256,
                    attempt_sha256=attempt_sha256,
                    request_sha256=_digest(request),
                    response=response,
                    response_sha256=response_sha256,
                ),
            )

            attempt = _read(
                attempt_path,
                attempt_sha256,
            )

        result = _read(response_path)

        _check(result, "response")

        _require(
            result["verifier"] == verifier
            and result["context_sha256"]
            == self.context_sha256
            and result["attempt_sha256"]
            == attempt["record_sha256"]
            and result["request_sha256"]
            == attempt["request_sha256"]
            and result["response_sha256"]
            == _digest(result["response"]),
            "Persistent response mismatch",
        )

        self.associations.append({
            "verifier": verifier,
            "attempt_sha256": attempt["record_sha256"],
            "response_record_sha256":
                result["record_sha256"],
            "response_sha256":
                result["response_sha256"],
        })

        self.position += 1

        return copy.deepcopy(result["response"])


def run_verification(
    directory,
    *,
    knowledge,
    formation,
    session,
    expected_session_sha256,
    elaboration,
    correction_uid,
    declared_model,
    generation_client,
    execution_mode,
    resume=False,
    expected_context_sha256=None,
):

    """Run or explicitly resume a persistent verification.

    Returns the original execution format inside a sealed
    transport record.
    """

    _require(
        execution_mode in ("simulated", "live"),
        "Invalid execution mode",
    )

    _require(
        type(resume) is bool,
        "Invalid resume flag",
    )

    _require(
        isinstance(declared_model, str)
        and bool(declared_model.strip()),
        "Invalid declared model",
    )

    directory = Path(directory)

    _require(
        directory.is_dir()
        and not directory.is_symlink(),
        "Invalid verification directory",
    )

    fd = os.open(
        directory,
        os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
    )

    try:

        try:

            fcntl.flock(
                fd,
                fcntl.LOCK_EX | fcntl.LOCK_NB,
            )

        except BlockingIOError as exc:

            raise VerificationRunnerError(
                "Verification directory busy"
            ) from exc

        return _run_locked(
            directory,
            knowledge=knowledge,
            formation=formation,
            session=session,
            expected_session_sha256=expected_session_sha256,
            elaboration=elaboration,
            correction_uid=correction_uid,
            declared_model=declared_model,
            generation_client=generation_client,
            execution_mode=execution_mode,
            resume=resume,
            expected_context_sha256=expected_context_sha256,
        )

    finally:

        os.close(fd)


def _run_locked(
    directory,
    *,
    knowledge,
    formation,
    session,
    expected_session_sha256,
    elaboration,
    correction_uid,
    declared_model,
    generation_client,
    execution_mode,
    resume,
    expected_context_sha256,
):

    session = copy.deepcopy(session)

    initial = {
        "knowledge_sha256": sha256_file(knowledge),
        "formation_sha256": sha256_file(formation),
    }

    verified = verify_session(
        session,
        knowledge,
        formation,
        elaboration=elaboration,
        correction_uid=correction_uid,
        expected_session_sha256=expected_session_sha256,
    )

    _require(
        verified["context_required"] is True,
        "Unassigned correction",
    )

    context = _record(
        "context",
        session=session,
        session_sha256=expected_session_sha256,
        elaboration=elaboration,
        correction_uid=correction_uid,
        declared_model=declared_model,
        execution_mode=execution_mode,
        databases=initial,
        profiles_sha256=_digest(PROFILES),
    )

    context_path = directory / "context.json"
    final_path = directory / "verification.json"

    _require(
        not _exists(final_path),
        "Verification already finalized",
    )

    if resume:

        _require(
            isinstance(expected_context_sha256, str),
            "Expected context digest required",
        )

        saved = _read(
            context_path,
            expected_context_sha256,
        )

        _check(saved, "context")

        context_sha256 = saved.pop("record_sha256")

        _require(
            saved == context,
            "Verification context changed",
        )

    else:

        _require(
            not any(directory.iterdir()),
            "New verification requires empty directory",
        )

        context_sha256 = save_record(
            context_path,
            context,
        )

    adapter = PersistentClient(
        directory,
        generation_client,
        context_sha256,
        correction_uid,
    )

    execution = execute(
        knowledge,
        formation,
        adapter,
        session=session,
        expected_session_sha256=expected_session_sha256,
        elaboration=elaboration,
        correction_uid=correction_uid,
        declared_model=declared_model,
    )

    _require(
        adapter.position == 2,
        "Incomplete verification",
    )

    _require(
        verify_record(
            execution,
            execution["execution_sha256"],
        ),
        "Invalid final execution",
    )

    _require(
        initial == {
            "knowledge_sha256": sha256_file(knowledge),
            "formation_sha256": sha256_file(formation),
        },
        "Database state changed",
    )

    for attempt, association in zip(
        execution["attempts"],
        adapter.associations,
    ):

        _require(
            attempt["request"]["verifier"]
            == association["verifier"]
            and attempt["response_sha256"]
            == association["response_sha256"],
            "Final execution association mismatch",
        )

    final_sha256 = save_record(
        final_path,
        _record(
            "completed",
            context_sha256=context_sha256,
            execution_mode=execution_mode,
            associations=adapter.associations,
            execution=execution,
            execution_sha256=execution["execution_sha256"],
            review_status="pending",
        ),
    )

    return {
        "context_sha256": context_sha256,
        "verification_sha256": final_sha256,
        "execution_sha256": execution["execution_sha256"],
    }
