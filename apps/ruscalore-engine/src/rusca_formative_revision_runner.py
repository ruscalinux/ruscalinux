"""Persistent supervised revision transport.

No automatic retries or human decisions.
The generation client is explicitly supplied by the caller.
"""

import copy
import hashlib
import json
import os

from datetime import datetime, timezone
from pathlib import Path

from rusca_generation import GenerationError

from rusca_formative_revision import (
    save_record,
    load_record,
)

from rusca_formative_revision_workflow import (
    _prepared_context,
    apply_response,
)


RUNNER_VERSION = "0.1"


class RunnerError(ValueError):
    """Invalid or interrupted runner operation."""


def _require(condition, message):

    if not condition:
        raise RunnerError(message)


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


def _now():

    return datetime.now(timezone.utc).isoformat()


def _record(stage, **payload):

    return {
        "runner_version": RUNNER_VERSION,
        "stage": stage,
        "created_at": _now(),
        "automatic_retry": False,
        "automatic_approval": False,
        "response_origin_verified": False,
        "model_identity_verified": False,
        **copy.deepcopy(payload),
    }


def _load(path, expected, stage):

    record = load_record(
        path,
        expected_sha256=expected,
    )

    _require(
        record.get("runner_version") == RUNNER_VERSION,
        "Unsupported runner version",
    )

    _require(
        record.get("stage") == stage,
        "Incorrect runner stage",
    )

    for flag in (
        "automatic_retry",
        "automatic_approval",
        "response_origin_verified",
        "model_identity_verified",
    ):

        _require(
            record.get(flag) is False,
            f"Invalid flag: {flag}",
        )

    return record


def _available(path):

    _require(
        not os.path.lexists(path),
        f"Destination already exists: {path}",
    )


def _prepared(
    path,
    expected,
    knowledge,
    formation,
):

    prepared = load_record(
        path,
        expected_sha256=expected,
    )

    _require(
        prepared.get("stage") == "prepared",
        "Expected prepared workflow",
    )

    _require(
        prepared.get("workflow_version") == "0.1",
        "Unsupported workflow version",
    )

    for flag in (
        "automatic_exclusion",
        "automatic_revision",
        "automatic_approval",
    ):

        _require(
            prepared.get(flag) is False,
            f"Invalid workflow flag: {flag}",
        )

    _prepared_context(
        prepared,
        knowledge,
        formation,
    )

    return prepared


def run_revision(
    directory,
    *,
    prepared_path,
    expected_prepared_sha256,
    knowledge,
    formation,
    generation_client,
    declared_model,
    execution_mode,
):

    """Run one explicitly requested generation attempt.

    An existing attempt is never executed again.
    """

    _require(
        execution_mode in ("simulated", "live"),
        "Invalid execution mode",
    )

    _require(
        type(declared_model) is str
        and bool(declared_model.strip()),
        "Invalid declared model",
    )

    directory = Path(directory)

    _require(
        directory.is_dir()
        and not directory.is_symlink(),
        "Invalid attempt directory",
    )

    attempt_path = directory / "attempt.json"
    response_path = directory / "response.json"
    failure_path = directory / "failure.json"

    for path in (
        attempt_path,
        response_path,
        failure_path,
    ):

        _available(path)

    prepared = _prepared(
        prepared_path,
        expected_prepared_sha256,
        knowledge,
        formation,
    )

    _require(
        not (
            prepared["historical_replay"]
            and execution_mode == "live"
        ),
        "Live generation forbidden during replay",
    )

    request = copy.deepcopy(
        prepared["request"]
    )

    attempt = _record(
        "attempt",
        prepared_sha256=expected_prepared_sha256,
        request=request,
        request_sha256=_digest(request),
        declared_model=declared_model,
        execution_mode=execution_mode,
        historical_replay=prepared["historical_replay"],
        status="dispatch_pending",
    )

    # Exclusive durable creation precedes the client call.
    attempt_sha256 = save_record(
        attempt_path,
        attempt,
    )

    try:

        response = generation_client.chat(
            copy.deepcopy(request["messages"]),
            **copy.deepcopy(request["parameters"]),
        )

    except GenerationError:

        failure = _record(
            "failure",
            attempt_sha256=attempt_sha256,
            prepared_sha256=expected_prepared_sha256,
            error="generation_error",
            status="failed",
        )

        failure_sha256 = save_record(
            failure_path,
            failure,
        )

        return {
            "status": "failed",
            "attempt_sha256": attempt_sha256,
            "failure_sha256": failure_sha256,
        }

    try:

        response = copy.deepcopy(response)

        response_sha256 = _digest(response)

    except (
        TypeError,
        ValueError,
        UnicodeError,
        RecursionError,
    ):

        failure = _record(
            "failure",
            attempt_sha256=attempt_sha256,
            prepared_sha256=expected_prepared_sha256,
            error="invalid_response_serialization",
            status="failed",
        )

        failure_sha256 = save_record(
            failure_path,
            failure,
        )

        return {
            "status": "failed",
            "attempt_sha256": attempt_sha256,
            "failure_sha256": failure_sha256,
        }

    result = _record(
        "response",
        attempt_sha256=attempt_sha256,
        prepared_sha256=expected_prepared_sha256,
        request_sha256=attempt["request_sha256"],
        response=response,
        response_sha256=response_sha256,
        execution_mode=execution_mode,
        historical_replay=prepared["historical_replay"],
        status="received",
    )

    # Save the original response before interpreting it.
    result_sha256 = save_record(
        response_path,
        result,
    )

    return {
        "status": "received",
        "attempt_sha256": attempt_sha256,
        "response_record_sha256": result_sha256,
    }


def resume_patch(
    destination,
    *,
    directory,
    prepared_path,
    expected_prepared_sha256,
    expected_attempt_sha256,
    expected_response_record_sha256,
    knowledge,
    formation,
):

    """Apply a saved response without invoking a client."""

    directory = Path(directory)

    _require(
        not os.path.lexists(directory / "failure.json"),
        "Attempt has a failure record",
    )

    prepared = _prepared(
        prepared_path,
        expected_prepared_sha256,
        knowledge,
        formation,
    )

    attempt = _load(
        directory / "attempt.json",
        expected_attempt_sha256,
        "attempt",
    )

    result = _load(
        directory / "response.json",
        expected_response_record_sha256,
        "response",
    )

    _require(
        attempt["prepared_sha256"]
        == expected_prepared_sha256
        == result["prepared_sha256"],
        "Prepared record mismatch",
    )

    _require(
        result["attempt_sha256"]
        == expected_attempt_sha256,
        "Attempt association mismatch",
    )

    _require(
        attempt["request"] == prepared["request"],
        "Request reconstruction mismatch",
    )

    _require(
        _digest(attempt["request"])
        == attempt["request_sha256"]
        == result["request_sha256"],
        "Request integrity failure",
    )

    _require(
        _digest(result["response"])
        == result["response_sha256"],
        "Response integrity failure",
    )

    _require(
        result["execution_mode"]
        == attempt["execution_mode"],
        "Execution mode mismatch",
    )

    _require(
        result["historical_replay"]
        is attempt["historical_replay"]
        is prepared["historical_replay"],
        "Replay flag mismatch",
    )

    _require(
        attempt["execution_mode"] in (
            "simulated", "live"
        ),
        "Invalid execution mode",
    )

    _require(
        not (
            prepared["historical_replay"]
            and attempt["execution_mode"] == "live"
        ),
        "Live generation forbidden during replay",
    )

    _require(
        attempt["status"] == "dispatch_pending"
        and result["status"] == "received",
        "Invalid attempt status",
    )

    # A simulated response must not enter a normal
    # workflow through this runner.
    _require(
        attempt["execution_mode"] != "simulated"
        or prepared["historical_replay"] is True,
        "Simulated response requires replay workflow",
    )

    return apply_response(
        destination,
        prepared_path=prepared_path,
        expected_prepared_sha256=expected_prepared_sha256,
        knowledge=knowledge,
        formation=formation,
        response=result["response"],
    )
