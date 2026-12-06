"""Tests for the OCU offline task matrix and bounded recovery policy."""

from __future__ import annotations

from pathlib import Path

import pytest

from jcheng_applications.model import load_recipe
from jcheng_applications.offline_demo import (
    FAILURE_CASES,
    RECIPE,
    RECOVERY_RECIPE,
    run_matrix,
    run_task,
    write_run_records,
)
from jcheng_applications.recovery import (
    RecoveryPolicy,
    RecoveryPolicyError,
    decide,
)
from jcheng_applications.runner import RunState

ROOT = Path(__file__).resolve().parents[1]


def _policy(**overrides):
    data = {
        "operator_authorized": True,
        "authorization_ref": "test-auth",
        "max_recoveries": 1,
    }
    data.update(overrides)
    return RecoveryPolicy(**data)


def _report(state, steps, *, operator_required=False, abort_reason=None):
    return {
        "state": state,
        "steps": steps,
        "operator_required": operator_required,
        "abort_reason": abort_reason,
    }


def test_ten_step_recipe_and_recovery_recipe_validate():
    recipe = load_recipe(RECIPE)
    assert len(recipe.steps) == 10
    assert [step.name for step in recipe.steps][0] == "load-home"
    assert [step.name for step in recipe.steps][-1] == "park"
    recovery = load_recipe(RECOVERY_RECIPE)
    assert len(recovery.steps) == 3


def test_nominal_run_succeeds_with_ten_steps(tmp_path):
    report, gateway = run_task(run_id="test-success")
    assert report.state is RunState.SUCCEEDED
    assert len(report.steps) == 10
    assert gateway.stops == []
    write_run_records(report, RECIPE, tmp_path)
    assert (tmp_path / "test-success.jsonl").is_file()


def test_matrix_has_no_violations_and_bounded_recovery(tmp_path):
    report = run_matrix(record_dir=tmp_path / "runs")
    assert report["violations"] == []
    assert report["success"]["state"] == "SUCCEEDED"
    assert len(report["failure_cases"]) == len(FAILURE_CASES)
    for entry in report["failure_cases"]:
        assert entry["summary"]["state"] != "SUCCEEDED"
        assert entry["recovery"]["action"] == "ABORT"
    assert report["positive_recovery"]["recovery"]["action"] == "RECOVER"
    assert report["positive_recovery"]["recovery_run"]["state"] == "SUCCEEDED"
    assert len(list((tmp_path / "runs").glob("*.jsonl"))) == 13


def test_policy_requires_explicit_authorization():
    with pytest.raises(RecoveryPolicyError):
        _policy(operator_authorized=False).validate()
    with pytest.raises(RecoveryPolicyError):
        _policy(authorization_ref="").validate()
    with pytest.raises(RecoveryPolicyError):
        _policy(max_recoveries=3).validate()
    with pytest.raises(RecoveryPolicyError):
        _policy(allowed_reason_codes=frozenset({"TARGET_NOT_FOUND"})).validate()


def test_rejected_allowlisted_reason_is_recoverable():
    report = _report("FAILED", [{"name": "s", "outcome": "REJECTED", "reason_code": "RATE_LIMITED", "safety_state": "ARMED_IDLE"}])
    decision = decide(report, _policy(), attempts_used=0, stop_state="confirmed")
    assert decision.action == "RECOVER"
    assert decision.reason == "bounded_recovery_permitted"


def test_non_allowlisted_or_indeterminate_is_never_recovered():
    rejected = _report("FAILED", [{"name": "s", "outcome": "REJECTED", "reason_code": "GRASP_FAILED", "safety_state": "ARMED_IDLE"}])
    assert decide(rejected, _policy(), attempts_used=0, stop_state="confirmed").reason == "reason_not_allowlisted"
    timeout = _report("INDETERMINATE", [{"name": "s", "outcome": "TIMEOUT", "reason_code": "TIMEOUT", "safety_state": "ARMED_IDLE"}], operator_required=True)
    assert decide(timeout, _policy(), attempts_used=0, stop_state="confirmed").reason == "indeterminate_requires_operator"
    latch = _report("FAILED", [{"name": "s", "outcome": "REJECTED", "reason_code": "RATE_LIMITED", "safety_state": "STOP_LATCHED"}])
    assert decide(latch, _policy(), attempts_used=0, stop_state="confirmed").reason == "safety_latched"


def test_stop_unconfirmed_and_budget_exhausted_block_recovery():
    rejected = _report("FAILED", [{"name": "s", "outcome": "REJECTED", "reason_code": "RATE_LIMITED", "safety_state": "ARMED_IDLE"}])
    assert decide(rejected, _policy(), attempts_used=0, stop_state="unconfirmed").reason == "stop_unconfirmed"
    assert decide(rejected, _policy(), attempts_used=1, stop_state="confirmed").reason == "recovery_budget_exhausted"


def test_success_needs_no_recovery():
    report = _report("SUCCEEDED", [{"name": "s", "outcome": "COMPLETED", "reason_code": "OK"}])
    assert decide(report, _policy(), attempts_used=0, stop_state="not_required").reason == "no_recovery_needed"
