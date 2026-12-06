# Skills Generation-1 integration readiness — OCU position

> Status: **PARTIAL / BLOCKED on an approved contract.** This document records
> the boundary only. It does not implement, copy or depend on the Skills
> repository, and it does not mark integration as complete.

## 1. What is stable today

| Interface | Owner | State | OCU use |
|---|---|---|---|
| `GatewayPort` / `MotionCommand` / `MotionResult` | `jcheng-applications` + `jcheng-interfaces` | stable repository-local contract, pinned hash | task orchestration and recovery tests |
| `SkillIntent` mapping and `/jcheng/intent/skill` | `jcheng-learning` M3 | stable shape; domain-42 deployment incomplete | not used by the OCU offline task |
| `ExecuteMotion` / lease / safety latch | `jcheng-system` | the only motion authority | untouched |
| Scenario evaluation profile | `jcheng-scenarios` | declarative, no runtime consumer | benchmark applicability only |

## 2. What is not stable

- **Skills Generation-1 is under active development in a separate task.** Its
  repository, branch, worktree and PR are out of scope for OCU and were not
  modified.
- No Skills public API is approved in `jcheng-interfaces`. There is no tagged
  contract hash that OCU can pin.
- The only cross-repo Skills artifact visible to OCU is a draft benchmark suite
  in another task's PR; it is not an approved interface and OCU does not depend
  on it.
- The skills execution framework's retry, timeout and error semantics are not
  frozen.

## 3. Integration conditions (future task)

1. `jcheng-interfaces` publishes a tagged skill-proposal/result contract with a
   manifest hash; OCU pins it.
2. The system layer defines the admission path for a skill proposal (lease,
   scope, rate, deadman, stop latch) and its rejection codes.
3. The application layer accepts one proposal at a time and maps a rejection to
   a bounded recovery decision; no retry of a possibly-executed motion.
4. The benchmark has an approved replay-agreement suite with a committed
   corpus, a threshold and an evidence bundle — not a draft declaration.
5. A failure-injection run proves that a malformed, stale or unauthorized
   proposal cannot reach `ExecuteMotion`.
6. A cross-repo integration test runs entirely on mock/simulation and produces
   a structured record with both SHAs.

## 4. What OCU can offer the future integration

- A bounded, operator-authorized recovery policy that already distinguishes
  pre-motion rejection from indeterminate execution.
- A 10-step orchestration recipe and a 10-case failure matrix that a skill
  executor can reuse as a conformance target.
- The unified benchmark v2 run manifest and adapters, which can consume a skill
  replay result once its schema is approved.

## 5. Non-claims

- Skills integration is **not** complete.
- No Skills code was read as an implementation dependency, copied, or merged.
- No public contract was defined on the Skills task's behalf.
