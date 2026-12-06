"""Isolated consumer adapter candidate for the skill consumer contract v1.

**Not an accepted contract and not wired into any runtime.** No CLI command,
``run_supervised``, engine or gateway composition imports this module. It
exists so the applications side can be exercised offline against the
representative golden vectors and so the review can point at a concrete
consumer implementation.

The adapter is transport-free: it reads a local JSON catalog and a local
record bundle. It does not open a device, a DDS domain or a network path, and
it does not import ``jcheng_skills``. The skills repository keeps its
repository-local schemas until the contract is accepted.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Any, Mapping, Protocol

SUPPORTED_SCHEMA = "jcheng.skill-consumer.v1"
SUPPORTED_CONTRACT_VERSION = "1.0.0"

POSTCONDITION_STATUSES = frozenset(
    {"verified", "not_verified", "unknown", "not_assessed", "simulated"}
)
CLAIM_SCOPES = frozenset({"measurement", "action", "historical"})
EVIDENCE_CLASSES = frozenset({"mock", "offline", "replay", "hardware"})
STATUSES = frozenset(
    {
        "succeeded",
        "failed",
        "unknown",
        "rejected",
        "cancelled",
        "simulated_success",
        "replayed",
    }
)


class SkillConsumerError(Exception):
    """A resolution or contract violation; ``code`` is stable for tests."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class ResolvedSkill:
    """The exact catalog entry selected for one invocation."""

    skill_id: str
    version: str
    binding_id: str
    binding_hash: str
    provider_id: str
    provider_version: str
    provider_kind: str
    evidence_class: str
    claim_scope: str
    required_postconditions: tuple[str, ...]
    profile_id: str
    profile_version: str
    record: Mapping[str, Any] | None


@dataclass(frozen=True)
class ConsumerVerdict:
    accepted: bool
    reason: str
    checks: tuple[str, ...] = field(default_factory=tuple)


APPLICATION_ACTIONS = frozenset(
    {"continue", "failed", "rejected", "cancelled", "operator_required"}
)


def application_action(result: Mapping[str, Any]) -> str:
    """Map a validated skill result to the application's next action.

    The application never retries automatically. ``unknown``, a missing
    terminal status, or an explicit ``manual_recovery_required`` hands control
    to the operator; ``cancelled`` is not a safe object state.
    """

    if result.get("manual_recovery_required") is True:
        return "operator_required"
    status = result.get("status")
    if status in {"succeeded", "simulated_success", "replayed"}:
        return "continue"
    if status == "failed":
        return "failed"
    if status == "rejected":
        return "rejected"
    if status == "cancelled":
        return "cancelled"
    return "operator_required"


def build_invocation(
    resolved: ResolvedSkill,
    *,
    invocation_id: str,
    run_id: str,
    observation: Mapping[str, Any],
    inputs: Mapping[str, Any],
    timeout_ms: int = 5000,
    replay: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a candidate invocation for one resolved skill."""

    document = {
        "schema_version": SUPPORTED_SCHEMA,
        "document_type": "invocation",
        "invocation_id": invocation_id,
        "run_id": run_id,
        "idempotency_key": f"{resolved.skill_id}|{resolved.version}|{invocation_id}",
        "skill": {"id": resolved.skill_id, "version": resolved.version},
        "binding": {
            "id": resolved.binding_id,
            "profile_id": resolved.profile_id,
            "profile_version": resolved.profile_version,
            "content_hash": resolved.binding_hash,
        },
        "provider": {
            "id": resolved.provider_id,
            "version": resolved.provider_version,
            "kind": resolved.provider_kind,
            "evidence_class": resolved.evidence_class,
        },
        "observation": dict(observation),
        "inputs": dict(inputs),
        "timeout_ms": timeout_ms,
        "cancellation": {"supported": False, "requested": False},
        "execution_context": {"run_id": run_id, "evidence_class": "replay"},
    }
    if replay is not None:
        document["replay"] = dict(replay)
    return document


def consumer_result(
    skill_result: Mapping[str, Any],
    invocation: Mapping[str, Any],
    resolved: ResolvedSkill,
) -> dict[str, Any]:
    """Translate a ``skill-result.v1`` replay result into the candidate shape.

    This is a documented version adapter, not a semantic repair. The producer
    now sets ``physical: not_assessed`` and exposes ``record_sha256`` and
    ``dataset_sha256``. A replay has no per-postcondition observation in the
    skills result, so every required postcondition is ``not_assessed`` here;
    the recorded outcome stays in the replay block.
    """

    if skill_result.get("schema_version") != "jcheng.skill.result.v1":
        raise SkillConsumerError(
            "unsupported_producer", "skill result is not jcheng.skill.result.v1"
        )
    if skill_result.get("status") != "replayed":
        raise SkillConsumerError(
            "unsupported_producer", "this adapter maps replay results only"
        )
    replay = skill_result.get("replay")
    if not isinstance(replay, Mapping):
        raise SkillConsumerError("replay", "producer replay block is missing")
    for key in ("record_sha256", "dataset_sha256"):
        if not isinstance(replay.get(key), str):
            raise SkillConsumerError(
                "producer_contract", f"producer replay block has no {key}"
            )
    if skill_result.get("physical") == "verified":
        raise SkillConsumerError(
            "producer_contract", "a replay result claims a verified physical state"
        )
    evidence = skill_result.get("evidence", {})
    if evidence.get("class") != "replay":
        raise SkillConsumerError(
            "producer_contract", "a replay result must carry replay evidence"
        )
    return {
        "schema_version": SUPPORTED_SCHEMA,
        "document_type": "result",
        "invocation_id": invocation["invocation_id"],
        "run_id": invocation["run_id"],
        "skill": invocation["skill"],
        "binding": invocation["binding"],
        "provider": invocation["provider"],
        "claim_scope": "historical",
        "status": "replayed",
        "execution": "not_attempted",
        "physical": "not_assessed",
        "postcondition_results": [
            {
                "id": postcondition,
                "status": "not_assessed",
                "evidence": {
                    "class": "replay",
                    "simulated": False,
                    "source": replay["source_repo"],
                    "note": replay["note"],
                },
            }
            for postcondition in resolved.required_postconditions
        ],
        "failure": None,
        "outputs": dict(skill_result.get("outputs", {})),
        "evidence": {
            "class": "replay",
            "simulated": False,
            "source": "jcheng-skills replay.recorded",
            "note": "historical replay; not a new execution",
        },
        "replay": {
            "record_id": replay["record_id"],
            "record_sha256": replay["record_sha256"],
            "dataset_id": replay["dataset_id"],
            "source_repo": replay["source_repo"],
            "source_commit": replay["source_commit"],
            "source_path": replay["source_path"],
            "recorded_status": replay["recorded_status"],
            "recorded_execution": replay["recorded_execution"],
            "recorded_physical": replay["recorded_physical"],
            "recorded_failure": replay["recorded_failure"],
            "note": replay["note"],
        },
        "auto_retry": False,
        "manual_recovery_required": False,
        "reason": "historical replay; not a new execution",
    }


class SkillConsumerPort(Protocol):
    """The structural port an applications task runner would use.

    Kept separate from ``GatewayPort``: a gateway returns a ``MotionResult``;
    a skill consumer returns a skill result mapping. The two must not be
    conflated before the contract is accepted.
    """

    def resolve(
        self, skill_id: str, version: str, binding_id: str
    ) -> ResolvedSkill: ...

    def invoke(
        self, resolved: ResolvedSkill, invocation: Mapping[str, Any]
    ) -> Mapping[str, Any]: ...


class CatalogSkillConsumer:
    """An offline catalog/record consumer used only by tests and demos."""

    def __init__(self, catalog: Mapping[str, Any]) -> None:
        contract_version = catalog.get("contract_version")
        if contract_version != SUPPORTED_CONTRACT_VERSION:
            raise SkillConsumerError(
                "contract_too_new",
                f"unsupported contract_version {contract_version!r}",
            )
        skills = catalog.get("skills")
        if not isinstance(skills, list):
            raise SkillConsumerError("catalog_invalid", "skills must be a list")
        self._entries: dict[tuple[str, str, str], Mapping[str, Any]] = {}
        for index, entry in enumerate(skills):
            if not isinstance(entry, Mapping):
                raise SkillConsumerError(
                    "catalog_invalid", f"skills[{index}] must be a mapping"
                )
            key = (
                str(entry.get("id", "")),
                str(entry.get("version", "")),
                str(entry.get("binding_id", "")),
            )
            if not all(key):
                raise SkillConsumerError(
                    "catalog_invalid",
                    f"skills[{index}] needs id, version and binding_id",
                )
            if key in self._entries:
                raise SkillConsumerError(
                    "catalog_invalid", f"duplicate catalog entry {key}"
                )
            self._entries[key] = entry

    @classmethod
    def from_path(cls, path: str | Path) -> "CatalogSkillConsumer":
        raw = Path(path).read_text(encoding="utf-8")
        return cls(json.loads(raw))

    def resolve(
        self, skill_id: str, version: str, binding_id: str
    ) -> ResolvedSkill:
        entry = self._entries.get((skill_id, version, binding_id))
        if entry is None:
            raise SkillConsumerError(
                "unknown_skill_version",
                f"no exact entry for {skill_id}@{version} on {binding_id}",
            )
        return ResolvedSkill(
            skill_id=skill_id,
            version=version,
            binding_id=binding_id,
            binding_hash=str(entry["binding_hash"]),
            provider_id=str(entry["provider"]["id"]),
            provider_version=str(entry["provider"]["version"]),
            provider_kind=str(entry["provider"]["kind"]),
            evidence_class=str(entry["provider"]["evidence_class"]),
            claim_scope=str(entry["claim_scope"]),
            required_postconditions=tuple(entry["required_postconditions"]),
            profile_id=str(entry["profile_id"]),
            profile_version=str(entry["profile_version"]),
            record=entry.get("record"),
        )

    def invoke(
        self, resolved: ResolvedSkill, invocation: Mapping[str, Any]
    ) -> Mapping[str, Any]:
        self._check_invocation(invocation, resolved)
        record = resolved.record
        if record is None:
            raise SkillConsumerError(
                "record_missing",
                "the resolution catalog carries no replay record",
            )
        return {
            "schema_version": SUPPORTED_SCHEMA,
            "document_type": "result",
            "invocation_id": invocation["invocation_id"],
            "run_id": invocation["run_id"],
            "skill": {"id": resolved.skill_id, "version": resolved.version},
            "binding": {
                "id": resolved.binding_id,
                "profile_id": resolved.profile_id,
                "profile_version": resolved.profile_version,
                "content_hash": resolved.binding_hash,
            },
            "provider": {
                "id": resolved.provider_id,
                "version": resolved.provider_version,
                "kind": resolved.provider_kind,
                "evidence_class": resolved.evidence_class,
            },
            "claim_scope": "historical",
            "status": "replayed",
            "execution": "not_attempted",
            "physical": "not_assessed",
            "postcondition_results": [
                {
                    "id": item["id"],
                    "status": item["status"],
                    "evidence": item["evidence"],
                }
                for item in record["postcondition_results"]
            ],
            "failure": None,
            "outputs": record.get("outputs", {}),
            "evidence": record["evidence"],
            "replay": {
                "record_id": record["record_id"],
                "record_sha256": record["record_sha256"],
                "dataset_id": record["dataset_id"],
                "source_repo": record["source_repo"],
                "source_commit": record["source_commit"],
                "source_path": record["source_path"],
                "recorded_status": record["recorded_status"],
                "recorded_execution": record["recorded_execution"],
                "recorded_physical": record["recorded_physical"],
                "recorded_failure": record.get("recorded_failure"),
                "note": record["note"],
            },
            "auto_retry": False,
            "manual_recovery_required": False,
            "reason": "historical replay; not a new execution",
        }

    def _check_invocation(
        self, invocation: Mapping[str, Any], resolved: ResolvedSkill
    ) -> None:
        if invocation.get("schema_version") != SUPPORTED_SCHEMA:
            raise SkillConsumerError(
                "unsupported_contract", "invocation schema_version is not v1"
            )
        if invocation.get("document_type") != "invocation":
            raise SkillConsumerError(
                "document_type", "invocation document_type must be 'invocation'"
            )
        skill = invocation.get("skill", {})
        if (
            skill.get("id") != resolved.skill_id
            or skill.get("version") != resolved.version
        ):
            raise SkillConsumerError(
                "skill_mismatch", "invocation skill does not match the resolution"
            )
        binding = invocation.get("binding", {})
        if binding.get("id") != resolved.binding_id:
            raise SkillConsumerError(
                "binding_mismatch", "invocation binding id does not match"
            )
        if binding.get("content_hash") != resolved.binding_hash:
            raise SkillConsumerError(
                "binding_mismatch", "invocation binding hash does not match"
            )
        provider = invocation.get("provider", {})
        if (
            provider.get("id") != resolved.provider_id
            or provider.get("version") != resolved.provider_version
            or provider.get("kind") != resolved.provider_kind
        ):
            raise SkillConsumerError(
                "provider_mismatch", "invocation provider does not match"
            )
        observation = invocation.get("observation", {})
        _check_observation(observation)

    def validate_result(
        self,
        invocation: Mapping[str, Any],
        result: Mapping[str, Any],
        resolved: ResolvedSkill,
    ) -> ConsumerVerdict:
        """Apply the consumer rules the draft schema cannot enforce."""

        checks: list[str] = []
        _check_identity(invocation, result, resolved)
        checks.append("identity")
        _check_observation(invocation.get("observation", {}))
        checks.append("observation")
        _check_postconditions(result, resolved)
        checks.append("postconditions")
        _check_evidence(invocation, result)
        checks.append("evidence")
        _check_status(result, resolved)
        checks.append("status")
        if result.get("status") == "replayed":
            _check_replay(result, resolved, invocation)
            checks.append("replay")
        return ConsumerVerdict(
            accepted=True,
            reason="consumer rules accepted the result",
            checks=tuple(checks),
        )


def _number(value: Any, where: str) -> float:
    if type(value) not in (int, float):
        raise SkillConsumerError("observation", f"{where} must be a number")
    return float(value)


def _check_observation(observation: Mapping[str, Any]) -> None:
    if not observation:
        raise SkillConsumerError("observation", "observation is required")
    if observation.get("valid") is not True:
        raise SkillConsumerError("observation", "observation.valid must be true")
    source = _number(observation.get("source_stamp"), "source_stamp")
    received = _number(observation.get("received_stamp"), "received_stamp")
    if received < source:
        raise SkillConsumerError(
            "observation_order", "received_stamp precedes source_stamp"
        )
    generation = observation.get("generation")
    if type(generation) is not int or generation < 0:
        raise SkillConsumerError(
            "observation_generation", "generation must be a non-negative integer"
        )
    age = (received - source) * 1000.0
    if "max_age_ms" in observation:
        max_age = observation["max_age_ms"]
        if type(max_age) is not int or not 1 <= max_age <= 60000:
            raise SkillConsumerError(
                "observation_age", "max_age_ms must be an integer in 1..60000"
            )
        if age > max_age:
            raise SkillConsumerError(
                "observation_stale",
                f"consumer age {age:.3f} ms exceeds max_age_ms {max_age}",
            )
    if "age_ms" in observation and abs(float(observation["age_ms"]) - age) > 1.0:
        raise SkillConsumerError(
            "observation_age",
            "caller age_ms is advisory and does not match the stamps",
        )


def _check_identity(
    invocation: Mapping[str, Any],
    result: Mapping[str, Any],
    resolved: ResolvedSkill,
) -> None:
    if result.get("schema_version") != SUPPORTED_SCHEMA:
        raise SkillConsumerError(
            "unsupported_contract", "result schema_version is not v1"
        )
    if result.get("document_type") != "result":
        raise SkillConsumerError(
            "document_type", "result document_type must be 'result'"
        )
    if result.get("invocation_id") != invocation.get("invocation_id"):
        raise SkillConsumerError(
            "invocation_mismatch", "result invocation_id does not match"
        )
    if result.get("run_id") != invocation.get("run_id"):
        raise SkillConsumerError("run_mismatch", "result run_id does not match")
    skill = result.get("skill", {})
    if (
        skill.get("id") != resolved.skill_id
        or skill.get("version") != resolved.version
    ):
        raise SkillConsumerError("skill_mismatch", "result skill does not match")
    binding = result.get("binding", {})
    if binding.get("id") != resolved.binding_id:
        raise SkillConsumerError("binding_mismatch", "result binding does not match")
    if binding.get("content_hash") != resolved.binding_hash:
        raise SkillConsumerError(
            "binding_mismatch", "result binding hash does not match"
        )
    provider = result.get("provider", {})
    if (
        provider.get("id") != resolved.provider_id
        or provider.get("version") != resolved.provider_version
        or provider.get("kind") != resolved.provider_kind
    ):
        raise SkillConsumerError("provider_mismatch", "result provider does not match")


def _check_postconditions(
    result: Mapping[str, Any], resolved: ResolvedSkill
) -> None:
    entries = result.get("postcondition_results")
    if not isinstance(entries, list):
        raise SkillConsumerError(
            "postconditions", "postcondition_results must be a list"
        )
    if not entries:
        raise SkillConsumerError(
            "postconditions", "postcondition_results must not be empty"
        )
    seen: list[str] = []
    for entry in entries:
        if not isinstance(entry, Mapping):
            raise SkillConsumerError(
                "postconditions", "each postcondition must be a mapping"
            )
        postcondition_id = entry.get("id")
        if postcondition_id not in resolved.required_postconditions:
            raise SkillConsumerError(
                "postcondition_unknown",
                f"postcondition {postcondition_id!r} is not declared",
            )
        if postcondition_id in seen:
            raise SkillConsumerError(
                "postcondition_duplicate",
                f"postcondition {postcondition_id!r} is repeated",
            )
        seen.append(str(postcondition_id))
        if entry.get("status") not in POSTCONDITION_STATUSES:
            raise SkillConsumerError(
                "postcondition_status",
                f"postcondition {postcondition_id!r} has an invalid status",
            )
        if not isinstance(entry.get("evidence"), Mapping):
            raise SkillConsumerError(
                "postcondition_evidence",
                f"postcondition {postcondition_id!r} has no evidence reference",
            )
    missing = [
        item for item in resolved.required_postconditions if item not in seen
    ]
    if missing:
        raise SkillConsumerError(
            "postcondition_missing",
            f"missing required postconditions: {', '.join(missing)}",
        )


def _check_status(result: Mapping[str, Any], resolved: ResolvedSkill) -> None:
    status = result.get("status")
    if status not in STATUSES:
        raise SkillConsumerError("status", f"unknown status {status!r}")
    claim = result.get("claim_scope")
    if claim not in CLAIM_SCOPES:
        raise SkillConsumerError("claim_scope", "claim_scope is invalid")
    if status == "succeeded":
        evidence = result.get("evidence", {})
        if claim not in ("measurement", "action"):
            raise SkillConsumerError(
                "claim_scope", "succeeded requires measurement or action"
            )
        if evidence.get("class") == "mock":
            raise SkillConsumerError("mock_success", "mock evidence cannot succeed")
        if result.get("execution") != "completed":
            raise SkillConsumerError(
                "status", "succeeded requires execution completed"
            )
        if result.get("physical") != "verified":
            raise SkillConsumerError("status", "succeeded requires physical verified")
        if result.get("failure") is not None:
            raise SkillConsumerError("status", "succeeded cannot carry a failure")
        unverified = [
            entry["id"]
            for entry in result["postcondition_results"]
            if entry["status"] != "verified"
        ]
        if unverified:
            raise SkillConsumerError(
                "postcondition_unverified",
                "succeeded has unverified postconditions: "
                + ", ".join(unverified),
            )
    elif status == "replayed":
        if claim != "historical":
            raise SkillConsumerError(
                "replay_scope", "replayed requires claim_scope historical"
            )
        if result.get("execution") != "not_attempted":
            raise SkillConsumerError(
                "replay_execution", "replayed cannot claim an execution"
            )
        if result.get("evidence", {}).get("class") != "replay":
            raise SkillConsumerError(
                "replay_evidence", "replayed requires replay evidence"
            )
        if result.get("physical") == "verified":
            raise SkillConsumerError(
                "replay_physical", "replayed cannot claim a verified physical state"
            )
        if result.get("manual_recovery_required") is not False:
            raise SkillConsumerError(
                "replay_recovery", "replayed must not require manual recovery"
            )
    elif status == "unknown":
        if result.get("manual_recovery_required") is not True:
            raise SkillConsumerError(
                "unknown_recovery", "unknown requires manual_recovery_required"
            )
    elif status == "rejected":
        if result.get("execution") != "not_attempted":
            raise SkillConsumerError(
                "rejected_execution", "rejected cannot claim an execution"
            )
        if result.get("physical") != "not_assessed":
            raise SkillConsumerError(
                "rejected_physical", "rejected cannot assess a physical outcome"
            )
        if result.get("failure") is None:
            raise SkillConsumerError("rejected_failure", "rejected requires a failure")
    elif status == "simulated_success":
        if result.get("evidence", {}).get("simulated") is not True:
            raise SkillConsumerError(
                "simulated_evidence", "simulated_success requires simulated evidence"
            )
        if result.get("physical") != "simulated":
            raise SkillConsumerError(
                "simulated_physical", "simulated_success requires physical simulated"
            )


def _check_evidence(
    invocation: Mapping[str, Any], result: Mapping[str, Any]
) -> None:
    run_class = invocation.get("execution_context", {}).get("evidence_class")
    result_class = result.get("evidence", {}).get("class")
    if run_class not in EVIDENCE_CLASSES:
        raise SkillConsumerError("run_evidence", "run evidence_class is invalid")
    if result_class not in EVIDENCE_CLASSES:
        raise SkillConsumerError("result_evidence", "result evidence class is invalid")
    if result_class != run_class:
        raise SkillConsumerError(
            "mixed_evidence",
            f"result class {result_class!r} is not the run class {run_class!r}",
        )


def _check_replay(
    result: Mapping[str, Any],
    resolved: ResolvedSkill,
    invocation: Mapping[str, Any],
) -> None:
    replay = result.get("replay")
    if not isinstance(replay, Mapping):
        raise SkillConsumerError("replay", "replayed requires a replay block")
    expected = resolved.record
    if expected is None:
        expected = invocation.get("replay")
    if not isinstance(expected, Mapping):
        raise SkillConsumerError(
            "record_missing",
            "neither the catalog nor the invocation carries a replay record",
        )
    if replay.get("record_id") != expected.get("record_id"):
        raise SkillConsumerError("replay_record", "replay record_id does not match")
    if replay.get("record_sha256") != expected.get("record_sha256"):
        raise SkillConsumerError(
            "replay_hash", "replay record hash does not match the expected record"
        )
    if replay.get("dataset_id") != expected.get("dataset_id"):
        raise SkillConsumerError("replay_dataset", "replay dataset_id does not match")
