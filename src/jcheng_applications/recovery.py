"""Bounded, operator-authorized recovery policy for offline task runs.

The policy never retries a motion command. It decides whether a **new**,
separate recovery run is permitted after a failed run has reached a terminal
state and, where a stop was requested, the stop receipt was confirmed.

The defaults are deliberately narrow:

- only a pre-motion ``REJECTED`` step with an allowlisted reason code;
- never ``INDETERMINATE`` (TIMEOUT/UNKNOWN), never a latched stop, never an
  unreachable backend;
- at most one recovery run per failed run;
- an explicit operator authorization reference is required.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

PERMITTED_REASONS = frozenset({"RATE_LIMITED", "MOTION_BUSY", "LEASE_BUSY"})
LATCHED_STATES = frozenset({"STOP_LATCHED", "FAULT"})
STOP_STATES = frozenset({"not_required", "confirmed", "unconfirmed"})


class RecoveryPolicyError(ValueError):
    """The recovery policy or its inputs are invalid."""


@dataclass(frozen=True)
class RecoveryPolicy:
    operator_authorized: bool
    authorization_ref: str
    max_recoveries: int = 1
    allowed_reason_codes: frozenset[str] = PERMITTED_REASONS

    def validate(self) -> None:
        if self.operator_authorized is not True:
            raise RecoveryPolicyError("recovery requires explicit operator authorization")
        if not self.authorization_ref.strip():
            raise RecoveryPolicyError("authorization_ref must not be empty")
        if not 1 <= self.max_recoveries <= 2:
            raise RecoveryPolicyError("max_recoveries must be 1 or 2")
        if not self.allowed_reason_codes:
            raise RecoveryPolicyError("allowed_reason_codes must not be empty")
        unknown = set(self.allowed_reason_codes) - PERMITTED_REASONS
        if unknown:
            raise RecoveryPolicyError(f"reason codes not permitted for automatic recovery: {sorted(unknown)}")

    def as_dict(self) -> dict[str, Any]:
        return {
            "operator_authorized": self.operator_authorized,
            "authorization_ref": self.authorization_ref,
            "max_recoveries": self.max_recoveries,
            "allowed_reason_codes": sorted(self.allowed_reason_codes),
        }


@dataclass(frozen=True)
class RecoveryDecision:
    action: str
    reason: str
    attempts_used: int
    failing_step: str | None = None
    failing_reason_code: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "action": self.action,
            "reason": self.reason,
            "attempts_used": self.attempts_used,
            "failing_step": self.failing_step,
            "failing_reason_code": self.failing_reason_code,
        }


def _step_dicts(report: Any) -> list[Mapping[str, Any]]:
    if isinstance(report, Mapping):
        steps = report.get("steps", ())
    else:
        steps = getattr(report, "steps", ())
    if not isinstance(steps, (list, tuple)):
        steps = ()
    out = []
    for step in steps:
        if isinstance(step, Mapping):
            out.append(step)
        else:
            out.append(
                {
                    "name": getattr(step, "name", None),
                    "outcome": getattr(step, "outcome", None),
                    "reason_code": getattr(step, "reason_code", None),
                    "safety_state": getattr(step, "safety_state", None),
                }
            )
    return out


def decide(
    report: Any,
    policy: RecoveryPolicy,
    *,
    attempts_used: int,
    stop_state: str,
) -> RecoveryDecision:
    """Return ``RECOVER`` or ``ABORT`` with a machine-readable reason.

    ``report`` may be a ``RunReport`` or a mapping with ``state`` and ``steps``.
    ``stop_state`` is ``not_required`` for a pre-motion rejection, ``confirmed``
    for a stop receipt, or ``unconfirmed`` when a stop was requested but not
    confirmed.
    """

    policy.validate()
    if stop_state not in STOP_STATES:
        raise RecoveryPolicyError(f"stop_state must be one of {sorted(STOP_STATES)}")
    if attempts_used < 0:
        raise RecoveryPolicyError("attempts_used must be >= 0")
    if isinstance(report, Mapping):
        state = str(report.get("state", ""))
        steps = _step_dicts(report)
        abort_reason = report.get("abort_reason")
        operator_required = bool(report.get("operator_required", False))
    else:
        state_enum = getattr(report, "state", None)
        state = str(getattr(state_enum, "value", state_enum))
        steps = _step_dicts(report)
        abort_reason = getattr(report, "abort_reason", None)
        operator_required = bool(getattr(report, "operator_required", False))

    failing = next((step for step in steps if step.get("outcome") != "COMPLETED"), None)
    common = {
        "attempts_used": attempts_used,
        "failing_step": failing.get("name") if failing else None,
        "failing_reason_code": failing.get("reason_code") if failing else None,
    }

    if state == "SUCCEEDED":
        return RecoveryDecision("ABORT", "no_recovery_needed", **common)
    if attempts_used >= policy.max_recoveries:
        return RecoveryDecision("ABORT", "recovery_budget_exhausted", **common)
    if state == "INDETERMINATE" or operator_required:
        return RecoveryDecision("ABORT", "indeterminate_requires_operator", **common)
    if any(step.get("safety_state") in LATCHED_STATES for step in steps):
        return RecoveryDecision("ABORT", "safety_latched", **common)
    if abort_reason and "stop" in str(abort_reason).lower() and stop_state == "unconfirmed":
        return RecoveryDecision("ABORT", "stop_unconfirmed", **common)
    if stop_state == "unconfirmed":
        return RecoveryDecision("ABORT", "stop_unconfirmed", **common)
    if failing is None:
        return RecoveryDecision("ABORT", "no_failing_step", **common)
    if failing.get("outcome") != "REJECTED":
        return RecoveryDecision("ABORT", "only_pre_motion_rejection_is_recoverable", **common)
    if failing.get("reason_code") not in policy.allowed_reason_codes:
        return RecoveryDecision("ABORT", "reason_not_allowlisted", **common)
    return RecoveryDecision("RECOVER", "bounded_recovery_permitted", **common)
