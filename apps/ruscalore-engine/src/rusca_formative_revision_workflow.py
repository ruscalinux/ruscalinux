"""Supervised formative revision workflow.

No inference, network access or database writes.
Human decisions and external responses are explicit inputs.
"""

import copy
import hashlib
import json

from datetime import datetime, timezone
from pathlib import Path

from rusca_formation import (
    sha256_file,
    parse_card,
    load_sources,
    verify_documentary_sources,
)

from rusca_formative_execution import verify_record
from rusca_formative_session import verify_session
from rusca_formative_assessment import assess

from rusca_formative_revision import (
    create_authorization,
    verify_authorization,
    build_request,
    validate_and_apply,
    verify_patch,
    save_record,
    load_record,
)


WORKFLOW_VERSION = "0.1"


class WorkflowError(ValueError):
    """Invalid workflow transition or evidence."""


def _require(condition, message):

    if not condition:
        raise WorkflowError(message)


def _digest(value):

    try:

        return hashlib.sha256(
            json.dumps(
                value,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            ).encode("utf-8")
        ).hexdigest()

    except (
        TypeError,
        ValueError,
        UnicodeError,
        RecursionError,
    ) as exc:

        raise WorkflowError(
            "Invalid serializable value"
        ) from exc


def _text(value, name):

    _require(
        type(value) is str and bool(value.strip()),
        f"Invalid {name}",
    )

    return value


def _pending(record):

    for flag in (
        "automatic_exclusion",
        "automatic_revision",
        "automatic_approval",
    ):

        _require(
            record.get(flag) is False,
            f"Invalid automatic flag: {flag}",
        )

    _require(
        record.get("review_status") == "pending",
        "Unexpected review status",
    )


def _database_state(knowledge, formation):

    return {
        "knowledge_sha256": sha256_file(knowledge),
        "formation_sha256": sha256_file(formation),
    }


def _verified_execution(
    execution,
    expected_sha256,
    knowledge,
    formation,
    correction_uid,
):

    execution = copy.deepcopy(execution)

    _require(
        verify_record(execution, expected_sha256),
        "Execution integrity failure",
    )

    _pending(execution)

    assessment = execution["assessment"]

    _pending(assessment)
    _pending(assessment["proposal"])

    original = assessment["original_elaboration"]

    _require(
        assessment["correction"]["uid"]
        == correction_uid,
        "Incorrect correction UID",
    )

    verified = verify_session(
        execution["session"],
        knowledge,
        formation,
        elaboration=original,
        correction_uid=correction_uid,
        expected_session_sha256=(
            execution["session_sha256"]
        ),
    )

    _require(
        verified == assessment["verified_session"],
        "Session verification mismatch",
    )

    _require(
        verified["context_required"] is True,
        "Correction not required by session",
    )

    source_uids = (
        execution["session"]["payload"]["source_uids"]
    )

    sources = load_sources(
        knowledge,
        source_uids,
    )

    evidence = verify_documentary_sources(
        sources,
        knowledge,
    )

    _require(
        evidence == assessment["documentary_evidence"],
        "Documentary evidence mismatch",
    )

    responses = assessment["original_responses"]

    reconstructed = assess(
        knowledge,
        formation,
        session=execution["session"],
        expected_session_sha256=(
            execution["session_sha256"]
        ),
        elaboration=original,
        correction_uid=correction_uid,
        relevance_response=responses["relevance"],
        dual_response=responses["dual"],
    )

    _require(
        reconstructed == assessment,
        "Assessment reconstruction mismatch",
    )

    _require(
        not assessment["validation_errors"],
        "Invalid verifier responses",
    )

    return assessment, sources


def _stage(name, previous_sha256, **payload):

    return {
        "workflow_version": WORKFLOW_VERSION,
        "stage": name,
        "previous_stage_sha256": previous_sha256,
        "created_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "automatic_exclusion": False,
        "automatic_revision": False,
        "automatic_approval": False,
        "response_origin_verified": False,
        "model_identity_verified": False,
        "independent_validation": False,
        **copy.deepcopy(payload),
    }


def _load(path, expected, stage):

    record = load_record(
        path,
        expected_sha256=expected,
    )

    _require(
        record.get("workflow_version")
        == WORKFLOW_VERSION,
        "Unsupported workflow version",
    )

    _require(
        record.get("stage") == stage,
        "Incorrect workflow stage",
    )

    for flag in (
        "automatic_exclusion",
        "automatic_revision",
        "automatic_approval",
    ):

        _require(
            record.get(flag) is False,
            "Unexpected automatic operation",
        )

    return record


def _prepare_context(
    knowledge,
    formation,
    parent_execution,
    expected_parent_sha256,
    correction_uid,
):

    assessment, sources = _verified_execution(
        parent_execution,
        expected_parent_sha256,
        knowledge,
        formation,
        correction_uid,
    )

    contradiction = assessment["validated_dual"]

    _require(
        isinstance(contradiction, dict)
        and contradiction.get("verdict")
        == "contradiction"
        and contradiction.get("understanding")
        == "not_demonstrated",
        "No validated contradiction",
    )

    policy = assessment["proposal"]

    _require(
        policy["proposed_action"] in (
            "human_review",
            "propose_selective_revision",
        ),
        "Revision incompatible with policy",
    )

    return assessment, sources, contradiction


def prepare(
    destination,
    *,
    knowledge,
    formation,
    parent_execution,
    expected_parent_sha256,
    correction_uid,
    start,
    end,
    reviewer,
    statement,
    scope,
    historical_replay=False,
):

    _require(
        type(historical_replay) is bool,
        "Invalid replay flag",
    )

    before = _database_state(
        knowledge, formation
    )

    assessment, sources, contradiction = (
        _prepare_context(
            knowledge,
            formation,
            parent_execution,
            expected_parent_sha256,
            correction_uid,
        )
    )

    original = assessment["original_elaboration"]

    authorization = create_authorization(
        original_text=original,
        correction_uid=correction_uid,
        start=start,
        end=end,
        reviewer=reviewer,
        statement=statement,
        scope=scope,
        parent_execution_sha256=(
            expected_parent_sha256
        ),
    )

    context = {
        "authorization": authorization,
        "expected_authorization_sha256":
            authorization["authorization_sha256"],
        "original_text": original,
        "correction": assessment["correction"],
        "sources": sources,
        "parent_execution_sha256":
            expected_parent_sha256,
    }

    request = build_request(
        validated_contradiction=contradiction,
        **context,
    )

    payload = _stage(
        "prepared",
        None,
        database_state=before,
        parent_execution=parent_execution,
        parent_execution_sha256=(
            expected_parent_sha256
        ),
        correction_uid=correction_uid,
        authorization=authorization,
        request=request,
        historical_replay=historical_replay,
        review_status="pending",
        authorization_identity_authenticated=False,
    )

    _require(
        _database_state(knowledge, formation)
        == before,
        "Database changed",
    )

    return save_record(destination, payload)


def _prepared_context(
    prepared,
    knowledge,
    formation,
):

    _require(
        prepared["database_state"]
        == _database_state(knowledge, formation),
        "Database state changed",
    )

    assessment, sources, contradiction = (
        _prepare_context(
            knowledge,
            formation,
            prepared["parent_execution"],
            prepared["parent_execution_sha256"],
            prepared["correction_uid"],
        )
    )

    authorization = prepared["authorization"]

    context = {
        "authorization": authorization,
        "expected_authorization_sha256":
            authorization["authorization_sha256"],
        "original_text":
            assessment["original_elaboration"],
        "correction": assessment["correction"],
        "sources": sources,
        "parent_execution_sha256":
            prepared["parent_execution_sha256"],
    }

    request = build_request(
        validated_contradiction=contradiction,
        **context,
    )

    _require(
        request == prepared["request"],
        "Request reconstruction mismatch",
    )

    return context


def _response_patch(response, context):

    _require(
        isinstance(response, dict),
        "Invalid revision response",
    )

    _require(
        response.get("finish_reason") == "stop",
        "Incomplete revision response",
    )

    content = _text(
        response.get("content"),
        "response content",
    )

    proposal = parse_card(content)

    patch = validate_and_apply(
        proposal,
        **context,
    )

    _require(
        verify_patch(
            patch,
            expected_patch_sha256=(
                patch["patch_sha256"]
            ),
            proposal=proposal,
            **context,
        ),
        "Patch verification failure",
    )

    return proposal, patch


def apply_response(
    destination,
    *,
    prepared_path,
    expected_prepared_sha256,
    knowledge,
    formation,
    response,
):

    prepared = _load(
        prepared_path,
        expected_prepared_sha256,
        "prepared",
    )

    context = _prepared_context(
        prepared, knowledge, formation
    )

    response = copy.deepcopy(response)

    proposal, patch = _response_patch(
        response, context
    )

    payload = _stage(
        "patched",
        expected_prepared_sha256,
        prepared=prepared,
        response=response,
        response_sha256=_digest(response),
        proposal=proposal,
        patch=patch,
        historical_replay=(
            prepared["historical_replay"]
        ),
        review_status="pending",
    )

    _require(
        _database_state(knowledge, formation)
        == prepared["database_state"],
        "Database changed",
    )

    return save_record(destination, payload)


def _check_embedded(record, expected, stage):

    _require(
        isinstance(record, dict),
        "Invalid embedded stage",
    )

    payload = dict(record)

    actual = payload.pop(
        "record_sha256", None
    )

    _require(
        actual == expected
        and _digest(payload) == expected,
        "Embedded stage integrity failure",
    )

    _require(
        record.get("stage") == stage
        and record.get("workflow_version")
        == WORKFLOW_VERSION,
        "Invalid embedded stage type",
    )

    return record


def _patched_context(
    patched,
    knowledge,
    formation,
):

    prepared = _check_embedded(
        patched["prepared"],
        patched["previous_stage_sha256"],
        "prepared",
    )

    context = _prepared_context(
        prepared, knowledge, formation
    )

    _require(
        _digest(patched["response"])
        == patched["response_sha256"],
        "Revision response integrity failure",
    )

    proposal, patch = _response_patch(
        patched["response"],
        context,
    )

    _require(
        proposal == patched["proposal"]
        and patch == patched["patch"],
        "Patch reconstruction mismatch",
    )

    _require(
        patched["historical_replay"]
        is prepared["historical_replay"],
        "Replay flag mismatch",
    )

    return prepared, patch


def _verification_result(
    prepared,
    patch,
    verification,
    expected_verification_sha256,
    knowledge,
    formation,
):

    assessment, sources = _verified_execution(
        verification,
        expected_verification_sha256,
        knowledge,
        formation,
        prepared["correction_uid"],
    )

    parent = prepared["parent_execution"]

    _require(
        verification["execution_uid"]
        != parent["execution_uid"],
        "Original execution reused",
    )

    _require(
        verification["session_sha256"]
        != parent["session_sha256"],
        "Original session reused",
    )

    _require(
        assessment["original_elaboration"]
        == patch["revised_text"],
        "Verification refers to different text",
    )

    for field in (
        "source_uids",
        "required_correction_uids",
    ):

        _require(
            verification["session"]["payload"][field]
            == parent["session"]["payload"][field],
            "Verification context changed",
        )

    _require(
        assessment["correction"]
        == parent["assessment"]["correction"],
        "Formative correction changed",
    )

    _require(
        assessment["documentary_evidence"]
        == parent["assessment"]["documentary_evidence"],
        "Verification evidence changed",
    )

    policy = assessment["proposal"]

    passed = (
        policy["proposed_action"] == "preserve"
        and policy["disagreement"] is False
        and policy["input"]["relevance"]
        == "relevant"
        and policy["input"]["semantic"]
        == "consistent"
        and policy["input"]["understanding"]
        == "demonstrated"
    )

    return bool(passed)


def register_verification(
    destination,
    *,
    patched_path,
    expected_patched_sha256,
    knowledge,
    formation,
    verification,
    expected_verification_sha256,
):

    patched = _load(
        patched_path,
        expected_patched_sha256,
        "patched",
    )

    prepared, patch = _patched_context(
        patched, knowledge, formation
    )

    verification = copy.deepcopy(verification)

    passed = _verification_result(
        prepared,
        patch,
        verification,
        expected_verification_sha256,
        knowledge,
        formation,
    )

    payload = _stage(
        "verified",
        expected_patched_sha256,
        patched=patched,
        verification=verification,
        verification_sha256=(
            expected_verification_sha256
        ),
        verification_passed=passed,
        eligible_for_human_approval=passed,
        historical_replay=(
            prepared["historical_replay"]
        ),
        review_status="pending",
    )

    _require(
        _database_state(knowledge, formation)
        == prepared["database_state"],
        "Database changed",
    )

    return save_record(destination, payload)


def register_decision(
    destination,
    *,
    verified_path,
    expected_verified_sha256,
    knowledge,
    formation,
    reviewer,
    statement,
    decision,
):

    verified = _load(
        verified_path,
        expected_verified_sha256,
        "verified",
    )

    patched = _check_embedded(
        verified["patched"],
        verified["previous_stage_sha256"],
        "patched",
    )

    prepared, patch = _patched_context(
        patched, knowledge, formation
    )

    passed = _verification_result(
        prepared,
        patch,
        verified["verification"],
        verified["verification_sha256"],
        knowledge,
        formation,
    )

    _require(
        passed is verified["verification_passed"]
        and passed is verified[
            "eligible_for_human_approval"
        ],
        "Verification result mismatch",
    )

    _require(
        verified["historical_replay"]
        is prepared["historical_replay"],
        "Replay flag mismatch",
    )

    _require(
        prepared["historical_replay"] is False,
        "New decision forbidden during historical replay",
    )

    reviewer = _text(reviewer, "reviewer")
    statement = _text(statement, "statement")

    _require(
        reviewer == prepared["authorization"]["reviewer"],
        "Reviewer differs from authorization",
    )

    _require(
        decision in ("approved", "rejected"),
        "Invalid human decision",
    )

    if decision == "approved":

        _require(
            passed,
            "Formative verification not passed",
        )

    payload = _stage(
        "reviewed",
        expected_verified_sha256,
        verified=verified,
        reviewer=reviewer,
        statement=statement,
        decision=decision,
        decision_origin="human_declared",
        reviewer_identity_authenticated=False,
        historical_replay=False,
        review_status=decision,
        original_text=patch["original_text"],
        reviewed_text=patch["revised_text"],
        preserved_characters=(
            patch["preserved_characters"]
        ),
        global_semantic_preservation_verified=False,
        model_weights_modified=False,
    )

    _require(
        _database_state(knowledge, formation)
        == prepared["database_state"],
        "Database changed",
    )

    return save_record(destination, payload)
