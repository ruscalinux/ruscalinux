"""Verified formative session context.

Experimental RuscaLore component.
No inference, revision, approval or exclusion.
"""

import copy
import tempfile
import uuid

from pathlib import Path
from datetime import datetime, timezone

from rusca_formation import (
    load_sources,
    verify_documentary_sources,
    sha256_file,
)

from rusca_formative import (
    FormativeStore,
    content_digest,
)

SESSION_VERSION = "0.1"


class SessionError(ValueError):
    """Invalid or unverifiable formative session."""


def _text(value, name):

    if not isinstance(value, str) or not value.strip():
        raise SessionError(f"Invalid {name}")

    return value


def _uids(values, name, allow_empty=False):

    if not isinstance(values, (list, tuple)):
        raise SessionError(f"Invalid {name}")

    result = list(values)

    if not result and not allow_empty:
        raise SessionError(f"Empty {name}")

    for value in result:
        _text(value, name)

    if len(result) != len(set(result)):
        raise SessionError(f"Duplicate {name}")

    return result


def _check_database(path):

    path = Path(path).resolve()

    if not path.is_file():
        raise SessionError("Database not found")

    for suffix in ("-wal", "-shm", "-journal"):

        if Path(str(path) + suffix).exists():
            raise SessionError(
                "Database has active sidecar files"
            )

    return path


def _database_state(knowledge_path, formation_path):

    knowledge = _check_database(knowledge_path)
    formation = _check_database(formation_path)

    if knowledge.samefile(formation):
        raise SessionError("Identical databases")

    return {
        "knowledge_sha256": sha256_file(knowledge),
        "formation_sha256": sha256_file(formation),
    }


def _verified_context(
    knowledge_path,
    formation_path,
    source_uids,
    correction_uids,
):

    initial = _database_state(
        knowledge_path,
        formation_path,
    )

    sources = load_sources(
        knowledge_path,
        source_uids,
    )

    evidence = verify_documentary_sources(
        sources,
        knowledge_path,
    )

    corrections = []

    with tempfile.TemporaryDirectory(
        prefix="ruscalore-session-"
    ) as directory:

        snapshot = Path(directory) / "formation.sqlite"

        data = Path(formation_path).read_bytes()

        with snapshot.open("xb") as handle:
            handle.write(data)

        snapshot.chmod(0o600)

        if sha256_file(snapshot) != initial[
            "formation_sha256"
        ]:
            raise SessionError(
                "Invalid formative snapshot"
            )

        with FormativeStore(
            snapshot,
            knowledge_path,
        ) as store:

            available = {
                row["uid"]: row
                for row in store.retrieve(source_uids)
            }

            for uid in correction_uids:

                if uid not in available:
                    raise SessionError(
                        "Correction unavailable or unapproved"
                    )

                row = available[uid]

                corrections.append({
                    "uid": uid,
                    "category": row["category"],
                    "content": row["content"],
                    "content_sha256":
                        row["content_sha256"],
                    "evidence":
                        store.verify_sources(uid),
                })

        if sha256_file(snapshot) != initial[
            "formation_sha256"
        ]:
            raise SessionError(
                "Formative snapshot changed"
            )

        _check_database(snapshot)

    if _database_state(
        knowledge_path,
        formation_path,
    ) != initial:

        raise SessionError("Database state changed")

    return {
        "databases": initial,
        "documentary_evidence": evidence,
        "required_corrections": corrections,
    }


def create_session(
    knowledge_path,
    formation_path,
    *,
    objective,
    source_uids,
    required_correction_uids,
    elaboration,
):

    objective = _text(objective, "objective")
    elaboration = _text(elaboration, "elaboration")

    source_uids = _uids(
        source_uids,
        "source_uids",
    )

    correction_uids = _uids(
        required_correction_uids,
        "correction_uids",
        allow_empty=True,
    )

    context = _verified_context(
        knowledge_path,
        formation_path,
        source_uids,
        correction_uids,
    )

    payload = {
        "session_version": SESSION_VERSION,
        "session_uid": str(uuid.uuid4()),
        "created_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "objective": objective,
        "source_uids": source_uids,
        "required_correction_uids": correction_uids,
        "elaboration_sha256":
            content_digest(elaboration),
        "context": context,
    }

    return {
        "payload": payload,
        "session_sha256": content_digest(payload),
    }


def verify_session(
    session,
    knowledge_path,
    formation_path,
    *,
    elaboration,
    correction_uid,
    expected_session_sha256,
):

    _text(elaboration, "elaboration")
    _text(correction_uid, "correction_uid")

    if not isinstance(session, dict) or set(session) != {
        "payload", "session_sha256"
    }:
        raise SessionError("Invalid session structure")

    payload = copy.deepcopy(session["payload"])

    if not isinstance(payload, dict) or set(payload) != {
        "session_version",
        "session_uid",
        "created_at",
        "objective",
        "source_uids",
        "required_correction_uids",
        "elaboration_sha256",
        "context",
    }:
        raise SessionError("Invalid session payload")

    digest = content_digest(payload)

    if (
        digest != session["session_sha256"]
        or digest != expected_session_sha256
    ):
        raise SessionError("Session integrity failure")

    if payload["session_version"] != SESSION_VERSION:
        raise SessionError("Unsupported session version")

    _text(payload["objective"], "objective")
    _text(payload["session_uid"], "session_uid")
    _text(payload["created_at"], "created_at")

    if content_digest(elaboration) != payload[
        "elaboration_sha256"
    ]:
        raise SessionError("Elaboration changed")

    sources = _uids(
        payload["source_uids"],
        "source_uids",
    )

    corrections = _uids(
        payload["required_correction_uids"],
        "correction_uids",
        allow_empty=True,
    )

    current = _verified_context(
        knowledge_path,
        formation_path,
        sources,
        corrections,
    )

    if current != payload["context"]:
        raise SessionError("Session context changed")

    return {
        "session_uid": payload["session_uid"],
        "session_sha256": digest,
        "correction_uid": correction_uid,
        "context_verified": True,
        "context_required": correction_uid in corrections,
        "elaboration_sha256":
            payload["elaboration_sha256"],
    }
