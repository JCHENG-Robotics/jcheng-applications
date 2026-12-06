# Skill consumer adapter (isolated candidate)

> Status: **candidate for an unaccepted contract**, 2026-12-06. Not imported
> by the CLI, `run_supervised`, the linear engine, the tree runtime or any
> gateway composition. It is an offline adapter and contract-test target, not
> a production integration.

## 1. Why it is isolated

`jcheng-skills` `SCHEMA_OWNERSHIP.md` says its skill schemas are
repository-local and an external repository must not parse them until a
`jcheng-interfaces` proposal is accepted. The consumer contract is a merged
*proposal* (interfaces PR #38), not an accepted contract. The applications
repository therefore:

- does **not** import `jcheng_skills`;
- does **not** read the skills `.schema.json` files;
- reads a local JSON catalog fixture that carries only the fields the consumer
  needs;
- exposes a structural `SkillConsumerPort` separate from `GatewayPort`.

When the contract is accepted and tagged, the adapter can be re-pointed at the
accepted schema and a real catalog in a separate reviewed change.

## 2. Module and port

`src/jcheng_applications/skill_consumer.py`:

| Symbol | Role |
|---|---|
| `SkillConsumerPort` | Structural port: `resolve(skill_id, version, binding_id)` and `invoke(resolved, invocation)` |
| `CatalogSkillConsumer` | Offline exact-match catalog; no fallback to the highest version |
| `ResolvedSkill` | The exact skill/binding/provider/profile identity and required postconditions |
| `ConsumerVerdict` | Accepted flag, reason and the checks that ran |
| `SkillConsumerError` | Stable `code` for a resolution or contract violation |
| `build_invocation` | Build a candidate invocation for a resolved skill |
| `consumer_result` | Translate a `skill-result.v1` replay result to the candidate shape |
| `application_action` | Map a validated result to `continue`/`failed`/`rejected`/`cancelled`/`operator_required` |

The adapter is transport-free. It has no device, DDS domain, gateway call or
network path.

## 3. Consumer rules

The draft JSON Schema cannot express these; the adapter enforces them:

| Rule | Rejection code |
|---|---|
| Exact `(skill.id, skill.version, binding.id)`; unknown version is an error | `unknown_skill_version` |
| Contract version `1.0.0`; a newer catalog is rejected | `contract_too_new` |
| Invocation/result skill, binding, binding hash and provider must equal the resolution | `skill_mismatch`, `binding_mismatch`, `provider_mismatch` |
| `run_id` and `invocation_id` on the result must equal the invocation | `run_mismatch`, `invocation_mismatch` |
| Observation `received_stamp >= source_stamp`; no missing `generation`; consumer age within `max_age_ms`; a caller `age_ms` that disagrees with the stamps is rejected | `observation_order`, `observation_age`, `observation_stale` |
| Every required postcondition is present; an extra ID is rejected; duplicate IDs are rejected | `postcondition_missing`, `postcondition_unknown`, `postcondition_duplicate` |
| `succeeded` needs `measurement/action`, `execution: completed`, `physical: verified`, non-mock evidence and all postconditions verified | `mock_success`, `postcondition_unverified`, `status` |
| `replayed` needs `historical`, `not_attempted`, replay evidence, no failure, no verified physical state and a matching replay record hash | `replay_scope`, `replay_execution`, `replay_evidence`, `replay_physical`, `replay_hash` |
| Run evidence class must equal the result class | `mixed_evidence` |
| `unknown` requires manual recovery; `rejected` cannot claim execution or a physical assessment | `unknown_recovery`, `rejected_execution`, `rejected_physical` |

The adapter does not invent a postcondition ID. The required set is carried by
the resolved catalog entry and must come from the skill definition.

## 4. Catalog source and mapping

The resolution input is a read-only export from the producer:

```bash
# in jcheng-skills
PYTHONPATH=src python3 -m jcheng_skills export-catalog --root . --output catalog.json
```

The export has 38 `(skill, version, binding)` entries: exact versions, the
canonical binding hash, profile identity, provider id/version/kind/evidence
class, claim scope and the required postconditions. It contains no replay
record and no mutable state. `tests/fixtures/skill_consumer/catalog-export.json`
is a pinned sample used by the tests.

`consumer_result` is a documented version adapter, not a semantic repair:

- it accepts only a `jcheng.skill.result.v1` `replayed` result;
- it requires the producer's `physical` to be `not_assessed` and requires
  `record_sha256` and `dataset_sha256` in the replay block;
- it maps every required postcondition to `not_assessed` because a replay has
  no current observation;
- the recorded outcome stays in the replay block.

A producer that claims `physical: verified` on a replay, omits a hash or returns
a non-replay status is rejected with `producer_contract`/`unsupported_producer`.

The replay identity is checked against the invocation replay block when the
catalog has no record; a catalog with a record uses that record. The record is
not duplicated into the resolution export.

## 5. Application action

| Result status | Application action | Why |
|---|---|---|
| `succeeded`, `simulated_success`, `replayed` | `continue` | The step produced a terminal result; a replay is evidence, not a new execution |
| `failed` | `failed` | The step failed; no retry |
| `rejected` | `rejected` | The request was refused before execution |
| `cancelled` | `cancelled` | Cancellation is not a safe object state |
| `unknown`, missing status, `manual_recovery_required` | `operator_required` | The physical state is unknown; an operator must inspect |

`application_action` never retries. The linear engine has no cancel entry
point and refuses a deadline; the tree supervisor has cancel/deadline. The
parity boundary is documented in `docs/TASK_ENGINE.md` §16.3.1 and must not be
described as identical cancellation capability.

## 6. Tests

`tests/test_skill_consumer.py` (25 tests):

- exact resolution, archived version, unknown version, no fallback;
- duplicate catalog entry and unsupported contract version;
- exported catalog entries, binding hash stability and provider/binding
  resolution;
- replay result passes all consumer rules;
- stale, inverted and caller-asserted observation age;
- missing and extra postconditions;
- run identity and mixed evidence;
- replay hash and replay physical claim;
- mock success and unverified action success;
- producer replay mapping and producer contract gaps;
- application action for success/failure/rejection/cancel/unknown/operator;
- invocation identity mismatch;
- static check that no runtime composition imports the adapter.

Run:

```bash
python3 -m pytest -q tests/test_skill_consumer.py
```

## 7. What it does not do

- It does not execute a skill, call a provider, open a camera or touch a
  device.
- It does not acquire a lease, submit `ExecuteMotion`, request a stop or grant
  any authority.
- It does not parse the skills repository's schemas.
- It is not a CLI command and is not wired into `run_supervised`.
- It is not acceptance evidence for the contract; the review dossier
  `jcheng-interfaces` PR #40 records the open conditions.

## 8. Wiring after acceptance

1. Interfaces moves the schema under `schemas/`, regenerates the manifest,
   tags the contract and records the acceptance.
2. Skills adopts the accepted schema and publishes a catalog with exact
   versions, binding hashes and provider records.
3. Applications adds a composition root that constructs the adapter from the
   tagged contract and a reviewed catalog; the existing `GatewayPort` remains
   the only motion path, and a skill result remains intent/evidence, not a
   motion permission.
