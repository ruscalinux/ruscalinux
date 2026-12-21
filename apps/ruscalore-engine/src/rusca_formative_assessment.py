
"""Experimental formative assessment integration.

Validates verifier outputs against a verified session.
Produces non-executable policy proposals.
"""

import copy

from rusca_formation import (
    load_sources,
    parse_card,
    verify_documentary_sources,
    sha256_file,
)

from rusca_formative import FormativeError
from rusca_formative_verify import validate_verdict
from rusca_formative_session import verify_session
from rusca_formative_policy import decide


ASSESSMENT_VERSION = "0.1"


class AssessmentError(ValueError):
    """Invalid assessment context."""


def _response_object(response):

    if not isinstance(response, dict):
        raise AssessmentError("Invalid response")

    if response.get("finish_reason") != "stop":
        raise AssessmentError("Incomplete response")

    content = response.get("content")

    if not isinstance(content, str):
        raise AssessmentError("Invalid response content")

    result = parse_card(content)

    if not isinstance(result, dict):
        raise AssessmentError("Invalid response object")

    return result


def _validate_relevance(response, correction):

    result = _response_object(response)

    if set(result) != {
        "relevance",
        "correction_uid",
        "reason",
    }:
        raise AssessmentError("Invalid relevance fields")

    if any(type(v) is not str for v in result.values()):
        raise AssessmentError("Invalid relevance types")

    if result["correction_uid"] != correction["uid"]:
        raise AssessmentError("Incorrect correction UID")

    if result["relevance"] not in {
        "relevant", "irrelevant"
    }:
        raise AssessmentError("Invalid relevance label")

    if not result["reason"].strip():
        raise AssessmentError("Missing relevance reason")

    return result


def _validate_dual(response, correction, text, sources):

    result = _response_object(response)

    fields = {
        "verdict",
        "correction_uid",
        "reason",
        "claim_quote",
        "source_quote",
        "understanding",
        "understanding_reason",
    }

    if set(result) != fields:
        raise AssessmentError("Invalid dual fields")

    if any(type(v) is not str for v in result.values()):
        raise AssessmentError("Invalid dual types")

    if result["understanding"] not in {
        "demonstrated",
        "partial",
        "not_demonstrated",
        "not_applicable",
    }:
        raise AssessmentError("Invalid understanding label")

    if not result["understanding_reason"].strip():
        raise AssessmentError("Missing understanding reason")

    original = {
        key: value
        for key, value in result.items()
        if key not in {
            "understanding",
            "understanding_reason",
        }
    }

    validate_verdict(
        original,
        correction,
        text,
        sources,
    )

    return result


def _correction_sources(record, documentary_evidence):

    evidence = record["evidence"]

    if not isinstance(evidence, list) or not evidence:
        raise AssessmentError("Missing formative evidence")

    documentary = {
        item["uid"]: item
        for item in documentary_evidence
    }

    if len(documentary) != len(documentary_evidence):
        raise AssessmentError("Duplicate documentary evidence")

    source_uids = []

    for item in evidence:

        if not isinstance(item, dict) or set(item) != {
            "source_uid",
            "document_sha256",
            "content_sha256",
        }:
            raise AssessmentError("Invalid formative evidence")

        uid = item["source_uid"]

        if uid not in documentary:
            raise AssessmentError("Unlinked formative evidence")

        if uid in source_uids:
            raise AssessmentError("Duplicate formative evidence")

        original = documentary[uid]

        for field in (
            "document_sha256",
            "content_sha256",
        ):

            if item[field] != original[field]:
                raise AssessmentError(
                    "Formative evidence digest mismatch"
                )

        source_uids.append(uid)

    return source_uids


def assess(
    knowledge_path,
    formation_path,
    *,
    session,
    expected_session_sha256,
    elaboration,
    correction_uid,
    relevance_response,
    dual_response,
):

    session = copy.deepcopy(session)
    relevance_response = copy.deepcopy(relevance_response)
    dual_response = copy.deepcopy(dual_response)

    initial = (
        sha256_file(knowledge_path),
        sha256_file(formation_path),
    )

    verified = verify_session(
        session,
        knowledge_path,
        formation_path,
        elaboration=elaboration,
        correction_uid=correction_uid,
        expected_session_sha256=expected_session_sha256,
    )

    if not verified["context_required"]:
        raise AssessmentError(
            "Correction not assigned to verified session"
        )

    payload = session["payload"]

    records = [
        item
        for item in payload["context"]["required_corrections"]
        if item["uid"] == correction_uid
    ]

    if len(records) != 1:
        raise AssessmentError("Invalid correction assignment")

    record = records[0]

    sources = load_sources(
        knowledge_path,
        payload["source_uids"],
    )

    evidence = verify_documentary_sources(
        sources,
        knowledge_path,
    )

    if evidence != payload["context"]["documentary_evidence"]:
        raise AssessmentError("Documentary evidence changed")

    correction = {
        "uid": record["uid"],
        "category": record["category"],
        "content": record["content"],
        "content_sha256": record["content_sha256"],
        "source_uids": _correction_sources(
            record,
            evidence,
        ),
    }

    linked_sources = [
        item
        for item in sources
        if item["uid"] in correction["source_uids"]
    ]

    if len(linked_sources) != len(correction["source_uids"]):
        raise AssessmentError("Missing linked sources")

    relevance = None
    dual = None
    errors = {}

    try:

        relevance = _validate_relevance(
            relevance_response,
            correction,
        )

    except (ValueError, FormativeError) as error:

        errors["relevance"] = str(error)

    try:

        dual = _validate_dual(
            dual_response,
            correction,
            elaboration,
            linked_sources,
        )

    except (ValueError, FormativeError) as error:

        errors["dual"] = str(error)

    proposal = decide(
        relevance=(
            relevance["relevance"]
            if relevance is not None else None
        ),
        semantic=(
            dual["verdict"]
            if dual is not None else None
        ),
        understanding=(
            dual["understanding"]
            if dual is not None else None
        ),
        context_required=verified["context_required"],
        relevance_valid=relevance is not None,
        dual_valid=dual is not None,
    )

    if verify_session(
        session,
        knowledge_path,
        formation_path,
        elaboration=elaboration,
        correction_uid=correction_uid,
        expected_session_sha256=expected_session_sha256,
    ) != verified:

        raise AssessmentError("Session changed")

    if initial != (
        sha256_file(knowledge_path),
        sha256_file(formation_path),
    ):

        raise AssessmentError("Database state changed")

    return {
        "assessment_version": ASSESSMENT_VERSION,
        "verified_session": verified,
        "correction": correction,
        "documentary_evidence": evidence,
        "original_elaboration": elaboration,
        "original_responses": {
            "relevance": relevance_response,
            "dual": dual_response,
        },
        "validated_relevance": relevance,
        "validated_dual": dual,
        "validation_errors": errors,
        "proposal": proposal,
        "response_origin_verified": False,
        "review_status": "pending",
        "automatic_exclusion": False,
        "automatic_revision": False,
        "automatic_approval": False,
    }
