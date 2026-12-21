"""Deterministic formative decision policy.

Experimental RuscaLore component.

Consumes previously validated judgments.
Does not perform inference, database access,
revision, exclusion or approval.
"""

POLICY_VERSION = "0.1"

RELEVANCE_VALUES = frozenset({
    "relevant",
    "irrelevant",
})

SEMANTIC_VALUES = frozenset({
    "consistent",
    "contradiction",
    "uncertain",
    "not_applicable",
})

UNDERSTANDING_VALUES = frozenset({
    "demonstrated",
    "partial",
    "not_demonstrated",
    "not_applicable",
})

ACTIONS = frozenset({
    "preserve",
    "deepen",
    "diagnostic_question",
    "propose_selective_revision",
    "clarify",
    "human_review",
    "candidate_for_exclusion",
})


class PolicyError(ValueError):
    """Invalid policy input."""


def _validate_label(value, allowed, name):

    if not isinstance(value, str):
        raise PolicyError(f"Invalid {name} type")

    if value not in allowed:
        raise PolicyError(f"Invalid {name} value")


def _validate_boolean(value, name):

    if type(value) is not bool:
        raise PolicyError(f"Invalid {name} type")


def decide(
    *,
    relevance,
    semantic,
    understanding,
    context_required,
    relevance_valid=True,
    dual_valid=True,
):
    """Return a non-executable formative proposal.

    Validation flags must be supplied by trusted
    upstream application code, never by the LLM.

    context_required must represent a verified
    formative session constraint.
    """

    _validate_boolean(
        context_required,
        "context_required",
    )

    _validate_boolean(
        relevance_valid,
        "relevance_valid",
    )

    _validate_boolean(
        dual_valid,
        "dual_valid",
    )

    if relevance_valid:
        _validate_label(
            relevance,
            RELEVANCE_VALUES,
            "relevance",
        )

    if dual_valid:

        _validate_label(
            semantic,
            SEMANTIC_VALUES,
            "semantic",
        )

        _validate_label(
            understanding,
            UNDERSTANDING_VALUES,
            "understanding",
        )

    def result(
        action,
        operational_relevance,
        reason,
        disagreement=False,
    ):

        return {
            "policy_version": POLICY_VERSION,
            "input": {
                "relevance": relevance,
                "semantic": semantic,
                "understanding": understanding,
                "context_required": context_required,
                "relevance_valid": relevance_valid,
                "dual_valid": dual_valid,
            },
            "operational_relevance":
                operational_relevance,
            "disagreement": disagreement,
            "proposed_action": action,
            "decision_reason": reason,
            "retain_for_verification":
                action != "candidate_for_exclusion",
            "preserve_original": True,
            "review_status": "pending",
            "automatic_exclusion": False,
            "automatic_revision": False,
            "automatic_approval": False,
        }

    # Priority 1: validation failures.

    if not relevance_valid or not dual_valid:

        return result(
            "human_review",
            "unresolved",
            "invalid_verifier_response",
        )

    # Priority 2: structural incompatibilities.

    if (
        (semantic == "not_applicable")
        !=
        (understanding == "not_applicable")
    ):

        return result(
            "human_review",
            "unresolved",
            "inconsistent_applicability",
        )

    if (
        semantic == "contradiction"
        and understanding != "not_demonstrated"
    ):

        return result(
            "human_review",
            "unresolved",
            "inconsistent_contradiction",
        )

    if (
        semantic == "uncertain"
        and understanding == "demonstrated"
    ):

        return result(
            "human_review",
            "unresolved",
            "inconsistent_uncertainty",
        )

    # Priority 3: disagreement.

    dual_relevance = (
        "irrelevant"
        if semantic == "not_applicable"
        else "relevant"
    )

    if relevance != dual_relevance:

        return result(
            "human_review",
            "unresolved",
            "verifier_disagreement",
            disagreement=True,
        )

    # Priority 4: contextual protection.

    if relevance == "irrelevant":

        if context_required:

            return result(
                "human_review",
                "unresolved",
                "context_protected",
            )

        return result(
            "candidate_for_exclusion",
            "irrelevant",
            "concordant_irrelevance",
        )

    # Priority 5: formative proposals.

    if semantic == "contradiction":

        return result(
            "propose_selective_revision",
            "relevant",
            "validated_contradiction",
        )

    if semantic == "uncertain":

        return result(
            "clarify",
            "relevant",
            "semantic_uncertainty",
        )

    if understanding == "demonstrated":

        return result(
            "preserve",
            "relevant",
            "demonstrated_understanding",
        )

    if understanding == "partial":

        return result(
            "deepen",
            "relevant",
            "partial_understanding",
        )

    return result(
        "diagnostic_question",
        "relevant",
        "understanding_not_demonstrated",
    )
