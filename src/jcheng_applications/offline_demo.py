"""Offline task/recovery demonstration fixture (OCU Generation-1).

This module is a **test fixture**, not a runtime backend. It implements the
existing ``GatewayPort`` protocol in memory, scripts motion outcomes, and is
used by the OCU evidence script and tests. It never opens a network endpoint,
device or DDS domain.

The 10-step task and the recovery policy are executed through the existing
``TaskRunner`` and ``RecoveryPolicy``. No new motion path is introduced.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

from .gateway import (
    ContractInfo,
    GatewayUnavailable,
    MotionResult,
    SafetySnapshot,
    StopReceipt,
)
from .model import (
    CONTRACT_HASH,
    Authorization,
    authorization_from_mapping,
    build_plan,
    load_recipe,
)
from .runstore import RunStore, plan_digest
from .recovery import RecoveryDecision, RecoveryPolicy, decide
from .runner import RunReport, TaskRunner

NOW = "2026-12-06T00:00:00+00:00"
RECIPE = Path(__file__).resolve().parents[2] / "recipes" / "ocu-offline-cell-task.yaml"
RECOVERY_RECIPE = Path(__file__).resolve().parents[2] / "recipes" / "ocu-offline-recovery-retreat.yaml"


class _Raise:
    def __init__(self, exception: Exception) -> None:
        self.exception = exception


@dataclass
class ScriptedGateway:
    """In-memory gateway. ``script`` is consumed one entry per submission."""

    script: Sequence[Any] = ()
    safety_state: str = "ARMED_IDLE"
    stop_latched: bool = False
    commands: list[dict[str, Any]] = field(default_factory=list)
    stops: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self._script = list(self.script)
        self._submissions = 0

    def lease_id(self) -> str:
        return "lease-ocu-offline"

    def contract(self) -> ContractInfo:
        return ContractInfo(
            major=0,
            minor=8,
            patch=0,
            contract_hash=CONTRACT_HASH,
            profile_hash="profile-ocu-offline",
            system_version="0.2.0",
        )

    def safety(self) -> SafetySnapshot:
        return SafetySnapshot(
            state=self.safety_state,
            stop_latched=self.stop_latched,
            seq=1,
            last_valid_state_at=NOW,
        )

    def submit(self, command: Mapping[str, Any]) -> MotionResult:
        self.commands.append(dict(command))
        entry = self._script[self._submissions] if self._submissions < len(self._script) else None
        self._submissions += 1
        if isinstance(entry, _Raise):
            raise entry.exception
        if entry is None:
            return MotionResult(
                intent_id=str(command.get("intent_id", "")),
                outcome="COMPLETED",
                reason_code="OK",
                message="mock completion",
                bus_verified=True,
                safety_state="ARMED_IDLE",
                stop_latched=False,
            )
        if isinstance(entry, MotionResult):
            return MotionResult(
                intent_id=str(command.get("intent_id", "")),
                outcome=entry.outcome,
                reason_code=entry.reason_code,
                message=entry.message,
                bus_verified=entry.bus_verified,
                safety_state=entry.safety_state,
                stop_latched=entry.stop_latched,
                measured_positions=entry.measured_positions,
            )
        raise AssertionError(f"unsupported script entry {entry!r}")

    def stop(self, reason: str) -> StopReceipt | None:
        self.stops.append(reason)
        return StopReceipt(
            accepted=True,
            confirmation="request_accepted",
            physical_stop="unverified",
            message="mock stop accepted",
        )


def _authorization() -> Authorization:
    return authorization_from_mapping(
        {
            "operator": "ocu-fixture",
            "session_id": "ocu-offline-20261206",
            "scopes": ["arm", "gripper"],
            "approved": True,
            "approved_at": "2026-12-06T00:00:00+00:00",
        }
    )


def _summarize(report: RunReport) -> dict[str, Any]:
    return {
        "run_id": report.run_id,
        "state": report.state.value,
        "steps": len(report.steps),
        "outcomes": [step.outcome for step in report.steps],
        "reason_codes": [step.reason_code for step in report.steps],
        "failing_step": next(
            (step.name for step in report.steps if step.outcome != "COMPLETED"), None
        ),
        "abort_reason": report.abort_reason,
        "operator_required": report.operator_required,
        "operator_reason": report.operator_reason,
        "stop_error": report.stop_error,
        "safety_states": [step.safety_state for step in report.steps],
    }


def run_task(recipe_path: Path = RECIPE, *, script: Sequence[Any] = (), run_id: str = "ocu-task-001") -> tuple[RunReport, ScriptedGateway]:
    gateway = ScriptedGateway(script=script)
    report = TaskRunner(gateway).run(load_recipe(recipe_path), _authorization(), run_id=run_id)
    return report, gateway


def _rejected(code: str, *, safety_state: str = "ARMED_IDLE") -> MotionResult:
    return MotionResult(
        intent_id="",
        outcome="REJECTED",
        reason_code=code,
        message=f"scripted rejection: {code}",
        bus_verified=False,
        safety_state=safety_state,
        stop_latched=False,
    )


def _timeout(code: str) -> MotionResult:
    return MotionResult(
        intent_id="",
        outcome="TIMEOUT",
        reason_code=code,
        message=f"scripted timeout: {code}",
        bus_verified=False,
        safety_state="ARMED_IDLE",
        stop_latched=False,
    )


FAILURE_CASES: tuple[dict[str, Any], ...] = (
    {"case": "target_detection_failure", "at": 1, "entry": _rejected("TARGET_NOT_FOUND")},
    {"case": "low_confidence", "at": 2, "entry": _rejected("PERCEPTION_LOW_CONFIDENCE")},
    {"case": "execution_timeout", "at": 4, "entry": _timeout("EXECUTION_TIMEOUT")},
    {"case": "pose_unsatisfied", "at": 2, "entry": _rejected("POSE_TOLERANCE")},
    {"case": "grasp_failure", "at": 3, "entry": _rejected("GRASP_FAILED")},
    {"case": "phase_transition_failure", "at": 4, "entry": _rejected("PHASE_TRANSITION_FAILED")},
    {"case": "insertion_failure", "at": 6, "entry": _rejected("INSERTION_FAILED")},
    {"case": "communication_error", "at": 5, "entry": _Raise(GatewayUnavailable("scripted link loss"))},
    {"case": "backend_unavailable", "at": 0, "entry": _rejected("BACKEND_UNAVAILABLE")},
    {"case": "recovery_budget_exhausted", "at": 2, "entry": _rejected("RATE_LIMITED")},
)

POSITIVE_RECOVERY = {
    "case": "rate_limited_recovery",
    "at": 2,
    "entry": _rejected("RATE_LIMITED"),
}


def _script_for(at: int, entry: Any) -> list[Any]:
    return [None] * at + [entry]


def write_run_records(report: RunReport, recipe_path: Path, directory: str | Path) -> Path:
    """Write one hash-chained application run record set for the evidence bundle."""

    import hashlib

    recipe = load_recipe(recipe_path)
    plan = build_plan(recipe, report.run_id)
    store = RunStore(directory)
    return store.write_report(
        report,
        run_id=report.run_id,
        recipe_hash=hashlib.sha256(recipe_path.read_bytes()).hexdigest(),
        plan_hash=plan_digest(plan),
        evidence_class="L2",
        lease_released=True,
    )


def run_nominal_batch(count: int = 10, *, record_dir: str | Path | None = None) -> dict[str, Any]:
    """Repeat the nominal 10-step task on the mock gateway.

    This is a control-flow smoke batch, not a reliability or cycle-time study.
    """

    if count < 2:
        raise ValueError("count must be >= 2")
    runs = []
    for index in range(count):
        report, gateway = run_task(run_id=f"ocu-task-batch-{index:03d}")
        if record_dir is not None:
            write_run_records(report, RECIPE, record_dir)
        runs.append(
            {
                "run_id": report.run_id,
                "state": report.state.value,
                "steps": len(report.steps),
                "stop_calls": len(gateway.stops),
            }
        )
    return {
        "schema": "jcheng.applications.ocu_nominal_batch.v1",
        "count": count,
        "successes": sum(1 for run in runs if run["state"] == "SUCCEEDED" and run["steps"] == 10),
        "runs": runs,
        "limitations": ["Mock gateway only; scripted completions; not a reliability measurement."],
    }


def run_matrix(*, record_dir: str | Path | None = None) -> dict[str, Any]:
    """Run the 10-step task, 10 failure cases and a positive recovery control."""

    policy = RecoveryPolicy(
        operator_authorized=True,
        authorization_ref="ocu-20261206-recovery-01",
        max_recoveries=1,
    )
    policy.validate()

    success_report, success_gateway = run_task(run_id="ocu-task-success-001")
    if record_dir is not None:
        write_run_records(success_report, RECIPE, record_dir)
    entries = []
    for case in FAILURE_CASES:
        report, gateway = run_task(
            script=_script_for(case["at"], case["entry"]),
            run_id=f"ocu-task-{case['case']}",
        )
        stop_state = "confirmed" if gateway.stops else "not_required"
        attempts = 1 if case["case"] == "recovery_budget_exhausted" else 0
        if record_dir is not None:
            write_run_records(report, RECIPE, record_dir)
        decision = decide(report, policy, attempts_used=attempts, stop_state=stop_state)
        entries.append(
            {
                "case": case["case"],
                "injected_at_step": case["at"],
                "summary": _summarize(report),
                "stop_calls": len(gateway.stops),
                "stop_state": stop_state,
                "recovery": decision.as_dict(),
            }
        )

    # Positive control: an allowlisted pre-motion rejection gets one separate
    # recovery run, which must itself be a new run id.
    control_report, control_gateway = run_task(
        script=_script_for(POSITIVE_RECOVERY["at"], POSITIVE_RECOVERY["entry"]),
        run_id="ocu-task-rate-limited",
    )
    control_decision = decide(
        control_report,
        policy,
        attempts_used=0,
        stop_state="confirmed" if control_gateway.stops else "not_required",
    )
    if record_dir is not None:
        write_run_records(control_report, RECIPE, record_dir)
    recovery_report = None
    if control_decision.action == "RECOVER":
        recovery_report, recovery_gateway = run_task(
            RECOVERY_RECIPE,
            run_id="ocu-task-rate-limited-recovery-1",
        )
        if record_dir is not None:
            write_run_records(recovery_report, RECOVERY_RECIPE, record_dir)
        if recovery_gateway.stops:
            raise AssertionError("recovery run must not request a stop")

    permitted = {
        "case": POSITIVE_RECOVERY["case"],
        "summary": _summarize(control_report),
        "stop_calls": len(control_gateway.stops),
        "recovery": control_decision.as_dict(),
        "recovery_run": _summarize(recovery_report) if recovery_report is not None else None,
    }

    violations = []
    if success_report.state.value != "SUCCEEDED" or len(success_report.steps) != 10:
        violations.append("the nominal ten-step task did not succeed with ten steps")
    for entry in entries:
        expected_steps = entry["injected_at_step"] + 1
        if entry["summary"]["steps"] != expected_steps:
            violations.append(f"{entry['case']}: runner continued after the failure")
        if entry["summary"]["state"] == "SUCCEEDED":
            violations.append(f"{entry['case']}: a failure was reported as success")
        if entry["summary"]["state"] in {"INDETERMINATE", "ABORTED"} and entry["stop_calls"] != 1:
            violations.append(f"{entry['case']}: indeterminate/aborted outcome did not stop exactly once")
        if entry["stop_calls"] > 1:
            violations.append(f"{entry['case']}: more than one stop was requested")
        if entry["recovery"]["action"] == "RECOVER" and entry["case"] != "rate_limited_recovery":
            violations.append(f"{entry['case']}: recovery was permitted outside the allowlist")
    if recovery_report is None:
        violations.append("the positive control did not execute a recovery run")

    return {
        "schema": "jcheng.applications.ocu_offline_task.v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "recipe": str(RECIPE.name),
        "recipe_hash": _recipe_hash(RECIPE),
        "authorization": {
            "operator": "ocu-fixture",
            "session_id": "ocu-offline-20261206",
            "scopes": ["arm", "gripper"],
        },
        "policy": policy.as_dict(),
        "success": _summarize(success_report),
        "success_stop_calls": len(success_gateway.stops),
        "failure_cases": entries,
        "positive_recovery": permitted,
        "violations": violations,
        "limitations": [
            "Mock gateway only: no motion, lease, DDS or device is involved.",
            "The failure outcomes are scripted; this is a control-flow test, not a reliability measurement.",
            "The recovery run is a new run with a new id; the failed motion is never retried.",
        ],
    }


def _recipe_hash(path: Path) -> str:
    import hashlib

    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def write_report(report: Mapping[str, Any], path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return target
