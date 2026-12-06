"""Contract tests for the isolated skill consumer adapter.

The adapter is a candidate for the unaccepted skill consumer contract v1. It
is not imported by the CLI, the supervised runner or either engine. These
tests pin the consumer rules the draft schema cannot express: exact version
resolution, postcondition coverage, observation freshness, historical replay
scope and run-level evidence consistency.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from jcheng_applications.skill_consumer import (
    CatalogSkillConsumer,
    SkillConsumerError,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "skill_consumer"
CATALOG = json.loads((FIXTURE / "catalog.json").read_text(encoding="utf-8"))
INVOCATION = json.loads(
    (FIXTURE / "invocation.pick.json").read_text(encoding="utf-8")
)


def _consumer() -> CatalogSkillConsumer:
    return CatalogSkillConsumer(CATALOG)


def _resolved(consumer: CatalogSkillConsumer):
    return consumer.resolve("manipulation.pick", "0.2.0", "binding.mock.piper6")


def _result(consumer: CatalogSkillConsumer, invocation: dict | None = None) -> dict:
    invocation = invocation or INVOCATION
    return dict(consumer.invoke(_resolved(consumer), invocation))


def test_exact_version_resolution_has_no_fallback() -> None:
    consumer = _consumer()
    assert _resolved(consumer).version == "0.2.0"
    archived = consumer.resolve("precision.align", "0.1.0", "binding.mock.armpi5")
    assert archived.version == "0.1.0"
    with pytest.raises(SkillConsumerError) as error:
        consumer.resolve("precision.align", "0.2.0", "binding.mock.armpi5")
    assert error.value.code == "unknown_skill_version"
    with pytest.raises(SkillConsumerError) as error:
        consumer.resolve("manipulation.pick", "0.1.0", "binding.mock.piper6")
    assert error.value.code == "unknown_skill_version"


def test_duplicate_catalog_entry_is_rejected() -> None:
    duplicated = copy.deepcopy(CATALOG)
    duplicated["skills"].append(copy.deepcopy(duplicated["skills"][0]))
    with pytest.raises(SkillConsumerError) as error:
        CatalogSkillConsumer(duplicated)
    assert error.value.code == "catalog_invalid"


def test_unknown_contract_version_is_rejected() -> None:
    newer = copy.deepcopy(CATALOG)
    newer["contract_version"] = "2.0.0"
    with pytest.raises(SkillConsumerError) as error:
        CatalogSkillConsumer(newer)
    assert error.value.code == "contract_too_new"


def test_replay_result_passes_the_consumer_rules() -> None:
    consumer = _consumer()
    result = _result(consumer)
    assert result["status"] == "replayed"
    assert result["claim_scope"] == "historical"
    assert result["execution"] == "not_attempted"
    assert result["physical"] == "not_assessed"
    assert result["evidence"]["class"] == "replay"
    verdict = consumer.validate_result(INVOCATION, result, _resolved(consumer))
    assert verdict.accepted is True
    assert "replay" in verdict.checks
    assert "postconditions" in verdict.checks


def test_observation_order_and_age_are_consumer_checked() -> None:
    consumer = _consumer()
    result = _result(consumer)
    stale = copy.deepcopy(INVOCATION)
    stale["observation"]["received_stamp"] = 100.200
    with pytest.raises(SkillConsumerError) as error:
        consumer.validate_result(stale, result, _resolved(consumer))
    assert error.value.code == "observation_stale"

    inverted = copy.deepcopy(INVOCATION)
    inverted["observation"]["received_stamp"] = 99.0
    with pytest.raises(SkillConsumerError) as error:
        consumer.validate_result(inverted, result, _resolved(consumer))
    assert error.value.code == "observation_order"

    asserted = copy.deepcopy(INVOCATION)
    asserted["observation"]["age_ms"] = 1
    with pytest.raises(SkillConsumerError) as error:
        consumer.validate_result(asserted, result, _resolved(consumer))
    assert error.value.code == "observation_age"


def test_missing_or_extra_postcondition_is_rejected() -> None:
    consumer = _consumer()
    result = _result(consumer)
    missing = copy.deepcopy(result)
    missing["postcondition_results"] = missing["postcondition_results"][:1]
    with pytest.raises(SkillConsumerError) as error:
        consumer.validate_result(INVOCATION, missing, _resolved(consumer))
    assert error.value.code == "postcondition_missing"

    extra = copy.deepcopy(result)
    extra["postcondition_results"].append(
        {
            "id": "object_at_goal",
            "status": "unknown",
            "evidence": {"class": "offline", "source": "x", "simulated": False, "note": "x"},
        }
    )
    with pytest.raises(SkillConsumerError) as error:
        consumer.validate_result(INVOCATION, extra, _resolved(consumer))
    assert error.value.code == "postcondition_unknown"


def test_run_identity_and_evidence_class_are_checked() -> None:
    consumer = _consumer()
    result = _result(consumer)
    wrong_run = copy.deepcopy(result)
    wrong_run["run_id"] = "run-other"
    with pytest.raises(SkillConsumerError) as error:
        consumer.validate_result(INVOCATION, wrong_run, _resolved(consumer))
    assert error.value.code == "run_mismatch"

    stronger = copy.deepcopy(result)
    stronger["evidence"] = {**stronger["evidence"], "class": "hardware"}
    with pytest.raises(SkillConsumerError) as error:
        consumer.validate_result(INVOCATION, stronger, _resolved(consumer))
    assert error.value.code == "mixed_evidence"


def test_replay_hash_must_match_the_resolved_record() -> None:
    consumer = _consumer()
    result = _result(consumer)
    result["replay"]["record_sha256"] = "sha256:" + "0" * 64
    with pytest.raises(SkillConsumerError) as error:
        consumer.validate_result(INVOCATION, result, _resolved(consumer))
    assert error.value.code == "replay_hash"


def test_replay_cannot_claim_a_physical_outcome() -> None:
    consumer = _consumer()
    result = _result(consumer)
    result["physical"] = "verified"
    with pytest.raises(SkillConsumerError) as error:
        consumer.validate_result(INVOCATION, result, _resolved(consumer))
    assert error.value.code == "replay_physical"


def test_mock_success_and_unverified_action_success_are_rejected() -> None:
    consumer = _consumer()
    result = _result(consumer)
    succeeded = copy.deepcopy(result)
    succeeded.update(
        {
            "claim_scope": "action",
            "status": "succeeded",
            "execution": "completed",
            "physical": "verified",
            "replay": None,
            "evidence": {"class": "mock", "simulated": True, "source": "x", "note": "x"},
        }
    )
    with pytest.raises(SkillConsumerError) as error:
        mock_invocation = copy.deepcopy(INVOCATION)
        mock_invocation["execution_context"]["evidence_class"] = "mock"
        consumer.validate_result(mock_invocation, succeeded, _resolved(consumer))
    assert error.value.code == "mock_success"

    hardware = copy.deepcopy(succeeded)
    hardware["evidence"] = {
        "class": "replay",
        "simulated": False,
        "source": "x",
        "note": "x",
    }
    with pytest.raises(SkillConsumerError) as error:
        consumer.validate_result(INVOCATION, hardware, _resolved(consumer))
    assert error.value.code == "postcondition_unverified"


def test_invocation_identity_mismatch_is_rejected() -> None:
    consumer = _consumer()
    changed = copy.deepcopy(INVOCATION)
    changed["skill"]["version"] = "0.1.0"
    with pytest.raises(SkillConsumerError) as error:
        consumer.invoke(_resolved(consumer), changed)
    assert error.value.code == "skill_mismatch"

    changed = copy.deepcopy(INVOCATION)
    changed["binding"]["content_hash"] = "sha256:" + "c" * 64
    with pytest.raises(SkillConsumerError) as error:
        consumer.invoke(_resolved(consumer), changed)
    assert error.value.code == "binding_mismatch"


def test_adapter_is_not_wired_into_a_runtime_composition() -> None:
    source = ROOT / "src" / "jcheng_applications"
    for name in ("cli.py", "supervised.py", "runner.py", "tree/runtime.py"):
        text = (source / name).read_text(encoding="utf-8")
        assert "skill_consumer" not in text, name
