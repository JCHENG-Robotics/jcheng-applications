# OCU-D1 — offline task orchestration and bounded recovery

> Offline, mock-gateway only. No HTTP server, DDS domain, device or motion path
> is used. A mock `COMPLETED` is a protocol result, not a robot action.

## 1. Ten-step flow

`recipes/ocu-offline-cell-task.yaml` is a 10-step recipe exercised through the
existing `TaskRunner` and the existing `GatewayPort` protocol:

| # | Step | Kind | Scope |
|---:|---|---|---|
| 1 | `load-home` | HOME | arm |
| 2 | `approach-pick` | JOINT_STEP | arm |
| 3 | `pre-grasp` | JOINT_STEP | arm |
| 4 | `grasp-close` | GRIPPER | gripper |
| 5 | `lift` | JOINT_STEP | arm |
| 6 | `transfer` | JOINT_STEP | arm |
| 7 | `insert` | JOINT_STEP | arm |
| 8 | `release` | GRIPPER | gripper |
| 9 | `retreat` | JOINT_STEP | arm |
| 10 | `park` | HOME | arm |

The recipe uses placeholder joint targets and the pinned contract hash. It is
not calibrated and is never sent to a robot. The covered flow is: receive a
recipe → preflight authorization/contract/safety/lease → deterministic plan →
one submission per step → classify each result → stop on failure → record a
terminal state.

## 2. Failure matrix

Each case injects one scripted result at a step and asserts that the runner
stops, records a terminal state, and never continues to later steps.

| Case | Injected at | Runner state | Stops | Recovery decision |
|---|---:|---|---:|---|
| target detection failure | 2 | FAILED | 1 | ABORT `reason_not_allowlisted` |
| perception low confidence | 3 | FAILED | 1 | ABORT `reason_not_allowlisted` |
| execution timeout | 5 | INDETERMINATE | 1 | ABORT `indeterminate_requires_operator` |
| pose tolerance | 3 | FAILED | 1 | ABORT `reason_not_allowlisted` |
| grasp failure | 4 | FAILED | 1 | ABORT `reason_not_allowlisted` |
| phase transition failure | 5 | FAILED | 1 | ABORT `reason_not_allowlisted` |
| insertion failure | 7 | FAILED | 1 | ABORT `reason_not_allowlisted` |
| communication error | 6 | INDETERMINATE | 1 | ABORT `indeterminate_requires_operator` |
| backend unavailable | 1 | FAILED | 1 | ABORT `reason_not_allowlisted` |
| recovery budget exhausted | 3 | FAILED | 1 | ABORT `recovery_budget_exhausted` |

A positive control injects `RATE_LIMITED` at step 3, which is a pre-motion
`REJECTED` reason in the allowlist. The policy permits exactly one **new**
recovery run (`recipes/ocu-offline-recovery-retreat.yaml`, 3 steps), and that
run succeeds. The failed motion itself is never retried.

## 3. Recovery rules

`jcheng_applications.recovery.RecoveryPolicy`:

- requires `operator_authorized=true` and a non-empty `authorization_ref`;
- permits at most 1–2 recovery runs (the demo uses 1);
- allows only `RATE_LIMITED`, `MOTION_BUSY`, `LEASE_BUSY`;
- allows recovery only for a `REJECTED` step (the system rejected before
  motion), never for `TIMEOUT`, `UNKNOWN`, `ABORTED`, a latched stop or a
  backend exception;
- requires a confirmed stop when a stop was requested (`unconfirmed` blocks);
- returns `ABORT` with a stable reason when any condition fails.

The application layer does not own the stop latch, lease or limits. A recovery
run is a separate run with a new `run_id`; it receives a fresh preflight.

## 4. Evidence

`evidence/20261206_ocu_task/offline-task.json` and `runs/` (13 hash-chained run
records) contain the matrix and the positive recovery control.
`nominal-batch.json` and `runs-batch/` contain 10 repeated nominal 10-step runs
(control-flow smoke only, not a reliability or cycle-time study).

The mock gateway is `jcheng_applications.offline_demo.ScriptedGateway`, a test
fixture in the source tree. It implements the protocol in memory and is not a
runtime backend.

## 5. Known limitations

- Scripted outcomes: this tests control flow, not perception, motion or
  reliability.
- No application-owned safe state; the system layer owns the latch.
- The recipe is placeholder geometry and is not hardware-authorized.
- The 10-step run does not prove task success; it proves the orchestration
  contract under a mock.
- A pre-existing contract-identity inconsistency is visible: the code constants
  report contract version 0.6.0 and range `>=0.8,<0.9` with the 0.8.0 hash. The
  mock uses the same 0.6.0 identity as the existing tests. This inconsistency
  should be resolved in a contract-adoption change, not widened here.
