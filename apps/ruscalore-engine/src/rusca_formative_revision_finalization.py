# SPDX-License-Identifier: GPL-3.0-or-later
"""Exclusive supervised finalization of persistent revisions.

No generation, automatic decisions or database writes.
Declared live mode is not authenticated model provenance.
"""

import copy
import hashlib
import json
import os
import fcntl
import tempfile

from pathlib import Path

from rusca_formative_revision import (
    load_record,
    save_record,
)

from rusca_formative_revision_workflow import (
    register_decision,
    _patched_context,
    _database_state,
)

from rusca_formative_revision_runner import (
    _load as load_revision_stage,
)

from rusca_formative_verification_runner import (
    _check as check_verification_stage,
)

from rusca_formative_execution import (
    verify_record,
    PROFILES,
)


FINALIZATION_VERSION = "0.1"


class FinalizationError(ValueError):
    """Invalid or conflicting finalization."""


def _require(condition, message):

    if not condition:
        raise FinalizationError(message)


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


def _read(path, expected):

    path = Path(path)

    _require(
        path.is_file() and not path.is_symlink(),
        "Invalid evidence file",
    )

    return load_record(
        path,
        expected_sha256=expected,
    )


def _directory(path):

    path = Path(path)

    _require(
        path.is_dir() and not path.is_symlink(),
        "Invalid evidence directory",
    )

    return path


def _check_revision_transport(
    directory,
    prepared,
    patched,
    attempt_sha256,
    response_record_sha256,
):

    directory = _directory(directory)

    _require(
        not os.path.lexists(directory / "failure.json"),
        "Revision transport failed",
    )

    attempt = _read(
        directory / "attempt.json",
        attempt_sha256,
    )

    response = _read(
        directory / "response.json",
        response_record_sha256,
    )

    # Reuse the runner's version and flag validation.
    _require(
        attempt == load_revision_stage(
            directory / "attempt.json",
            attempt_sha256,
            "attempt",
        ),
        "Invalid revision attempt",
    )

    _require(
        response == load_revision_stage(
            directory / "response.json",
            response_record_sha256,
            "response",
        ),
        "Invalid revision response",
    )

    _require(
        attempt["execution_mode"]
        == response["execution_mode"]
        == "live",
        "Simulated revision cannot be finalized",
    )

    _require(
        attempt["historical_replay"]
        is response["historical_replay"]
        is prepared["historical_replay"]
        is False,
        "Historical replay cannot be finalized",
    )

    _require(
        attempt["status"] == "dispatch_pending"
        and response["status"] == "received",
        "Invalid transport status",
    )

    _require(
        attempt["prepared_sha256"]
        == response["prepared_sha256"]
        == prepared["record_sha256"],
        "Prepared association mismatch",
    )

    _require(
        response["attempt_sha256"] == attempt_sha256,
        "Revision attempt association mismatch",
    )

    _require(
        attempt["request"] == prepared["request"],
        "Revision request mismatch",
    )

    _require(
        _digest(attempt["request"])
        == attempt["request_sha256"]
        == response["request_sha256"],
        "Revision request integrity failure",
    )

    _require(
        response["response"] == patched["response"]
        and _digest(response["response"])
        == response["response_sha256"]
        == patched["response_sha256"],
        "Revision response mismatch",
    )

    _require(
        type(attempt["declared_model"]) is str
        and bool(attempt["declared_model"].strip()),
        "Invalid declared model",
    )

    return {
        "attempt_sha256": attempt_sha256,
        "response_record_sha256":
            response_record_sha256,
        "declared_model": attempt["declared_model"],
    }


def _check_verification_transport(
    directory,
    expected_sha256,
    verified,
    prepared,
    patch,
):

    directory = _directory(directory)

    final = _read(
        directory / "verification.json",
        expected_sha256,
    )

    check_verification_stage(final, "completed")

    _require(
        final["execution_mode"] == "live",
        "Simulated verification cannot be finalized",
    )

    _require(
        final["review_status"] == "pending",
        "Invalid verification review status",
    )

    execution = final["execution"]

    _require(
        execution == verified["verification"]
        and final["execution_sha256"]
        == verified["verification_sha256"],
        "Verification execution mismatch",
    )

    _require(
        verify_record(
            execution,
            final["execution_sha256"],
        ),
        "Invalid verification execution",
    )

    context_sha256 = final["context_sha256"]

    context = _read(
        directory / "context.json",
        context_sha256,
    )

    check_verification_stage(context, "context")

    _require(
        context["execution_mode"] == "live",
        "Simulated verification context",
    )

    _require(
        context["session"] == execution["session"]
        and context["session_sha256"]
        == execution["session_sha256"]
        and context["declared_model"]
        == execution["declared_model"],
        "Verification context mismatch",
    )

    _require(
        context["correction_uid"]
        == prepared["correction_uid"]
        and context["elaboration"]
        == patch["revised_text"]
        and context["databases"]
        == prepared["database_state"],
        "Verification subject mismatch",
    )

    _require(
        context["profiles_sha256"] == _digest(PROFILES),
        "Verification profiles changed",
    )

    associations = final["associations"]

    _require(
        len(associations) == 2
        and len(execution["attempts"]) == 2,
        "Incomplete verification transport",
    )

    for verifier, association, executed in zip(
        ("relevance", "dual"),
        associations,
        execution["attempts"],
    ):

        _require(
            not os.path.lexists(
                directory / f"{verifier}-failure.json"
            ),
            "Verification failure record exists",
        )

        _require(
            association["verifier"] == verifier
            and executed["request"]["verifier"] == verifier,
            "Verifier order mismatch",
        )

        attempt = _read(
            directory / f"{verifier}-attempt.json",
            association["attempt_sha256"],
        )

        response = _read(
            directory / f"{verifier}-response.json",
            association["response_record_sha256"],
        )

        check_verification_stage(attempt, "attempt")
        check_verification_stage(response, "response")

        _require(
            attempt["verifier"]
            == response["verifier"]
            == verifier,
            "Verifier association mismatch",
        )

        _require(
            attempt["context_sha256"]
            == response["context_sha256"]
            == context_sha256,
            "Verifier context association mismatch",
        )

        request = {
            "messages": executed["request"]["messages"],
            "parameters": executed["request"]["parameters"],
        }

        _require(
            attempt["request"] == request
            and _digest(request)
            == attempt["request_sha256"]
            == response["request_sha256"],
            "Verifier request mismatch",
        )

        profile = copy.deepcopy(PROFILES[verifier])

        profile["parameters"]["json_schema"][
            "properties"
        ]["correction_uid"]["enum"] = [
            prepared["correction_uid"]
        ]

        _require(
            request["parameters"] == profile["parameters"]
            and request["messages"][0]["content"]
            == profile["system_prompt"],
            "Verifier profile mismatch",
        )

        _require(
            response["attempt_sha256"]
            == association["attempt_sha256"],
            "Verifier attempt association mismatch",
        )

        _require(
            response["response"] == executed["response"]
            and _digest(response["response"])
            == response["response_sha256"]
            == association["response_sha256"]
            == executed["response_sha256"],
            "Verifier response mismatch",
        )

    return {
        "verification_sha256": expected_sha256,
        "context_sha256": context_sha256,
        "execution_sha256": final["execution_sha256"],
        "associations": copy.deepcopy(associations),
    }


def finalize(
    archive,
    *,
    verified_path,
    expected_verified_sha256,
    revision_directory,
    expected_attempt_sha256,
    expected_response_record_sha256,
    verification_directory,
    expected_verification_sha256,
    knowledge,
    formation,
    reviewer,
    statement,
    decision,
):

    """Register one decision per authorization in an archive.

    All evidence digests must be explicitly supplied.
    No generation client is accepted.
    """

    archive = _directory(archive)

    fd = os.open(
        archive,
        os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
    )

    try:

        try:
            fcntl.flock(
                fd,
                fcntl.LOCK_EX | fcntl.LOCK_NB,
            )
        except BlockingIOError as exc:
            raise FinalizationError(
                "Finalization archive busy"
            ) from exc

        before = _database_state(
            knowledge, formation
        )

        verified = _read(
            verified_path,
            expected_verified_sha256,
        )

        _require(
            verified["stage"] == "verified",
            "Incorrect workflow stage",
        )

        patched = verified["patched"]

        prepared, patch = _patched_context(
            patched,
            knowledge,
            formation,
        )

        _require(
            verified["historical_replay"]
            is patched["historical_replay"]
            is prepared["historical_replay"]
            is False,
            "Historical replay cannot be finalized",
        )

        authorization = prepared["authorization"]

        identity = _digest({
            "authorization_uid":
                authorization["authorization_uid"],
        })

        destination = archive / f"{identity}.json"

        _require(
            not os.path.lexists(destination),
            "Authorization already finalized",
        )

        revision_evidence = _check_revision_transport(
            revision_directory,
            prepared,
            patched,
            expected_attempt_sha256,
            expected_response_record_sha256,
        )

        verification_evidence = (
            _check_verification_transport(
                verification_directory,
                expected_verification_sha256,
                verified,
                prepared,
                patch,
            )
        )

        # The existing workflow performs the complete
        # deterministic reconstruction and decision checks.
        with tempfile.TemporaryDirectory(
            prefix=".decision-stage-",
            dir=archive,
        ) as temporary:

            temporary = Path(temporary)

            snapshot = temporary / "verified.json"

            payload = copy.deepcopy(verified)
            payload.pop("record_sha256")

            snapshot_sha256 = save_record(
                snapshot,
                payload,
            )

            _require(
                snapshot_sha256 == expected_verified_sha256,
                "Verified snapshot mismatch",
            )

            reviewed_path = temporary / "reviewed.json"

            reviewed_sha256 = register_decision(
                reviewed_path,
                verified_path=snapshot,
                expected_verified_sha256=snapshot_sha256,
                knowledge=knowledge,
                formation=formation,
                reviewer=reviewer,
                statement=statement,
                decision=decision,
            )

            reviewed = _read(
                reviewed_path,
                reviewed_sha256,
            )

            _require(
                before == _database_state(
                    knowledge, formation
                ),
                "Database state changed",
            )

            final_sha256 = save_record(
                destination,
                {
                    "finalization_version":
                        FINALIZATION_VERSION,
                    "stage": "finalized",
                    "authorization_identity": identity,
                    "authorization_sha256":
                        authorization["authorization_sha256"],
                    "verified_sha256":
                        expected_verified_sha256,
                    "revision_evidence":
                        revision_evidence,
                    "verification_evidence":
                        verification_evidence,
                    "reviewed_sha256": reviewed_sha256,
                    "reviewed": reviewed,
                    "decision": decision,
                    "reviewer": reviewer,
                    "statement": statement,
                    "decision_origin": "human_declared",
                    "execution_mode": "live",
                    "historical_replay": False,
                    "reviewer_identity_authenticated": False,
                    "response_origin_verified": False,
                    "model_identity_verified": False,
                    "automatic_approval": False,
                    "automatic_revision": False,
                    "automatic_exclusion": False,
                    "model_weights_modified": False,
                    "database_modified": False,
                },
            )

        return {
            "authorization_identity": identity,
            "finalization_sha256": final_sha256,
            "filename": destination.name,
        }

    finally:

        os.close(fd)
