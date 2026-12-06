# OCU offline task evidence — 2026-12-06

> Offline mock gateway only. A `COMPLETED` is a protocol result, not a
> robot action. The software stop is not an e-stop.

Method and limitations: [`docs/ocu/D1-OFFLINE-TASK.md`](../../docs/ocu/D1-OFFLINE-TASK.md).

- nominal: SUCCEEDED, 10 steps
- failure cases: 10
- nominal batch: 10/10 succeeded with 10 steps
- positive recovery: RECOVER -> SUCCEEDED
- violations: 0

| case | state | steps | stops | recovery |
|---|---|---:|---:|---|
| target_detection_failure | FAILED | 2 | 1 | ABORT: reason_not_allowlisted |
| low_confidence | FAILED | 3 | 1 | ABORT: reason_not_allowlisted |
| execution_timeout | INDETERMINATE | 5 | 1 | ABORT: indeterminate_requires_operator |
| pose_unsatisfied | FAILED | 3 | 1 | ABORT: reason_not_allowlisted |
| grasp_failure | FAILED | 4 | 1 | ABORT: reason_not_allowlisted |
| phase_transition_failure | FAILED | 5 | 1 | ABORT: reason_not_allowlisted |
| insertion_failure | FAILED | 7 | 1 | ABORT: reason_not_allowlisted |
| communication_error | INDETERMINATE | 6 | 1 | ABORT: indeterminate_requires_operator |
| backend_unavailable | FAILED | 1 | 1 | ABORT: reason_not_allowlisted |
| recovery_budget_exhausted | FAILED | 3 | 1 | ABORT: recovery_budget_exhausted |

## Violations

None.

## Files

- `offline-task.json`: matrix, policy, per-case terminal state and recovery decision
- `runs/`: 13 hash-chained application run records (success, 10 failures, positive control, recovery)
- `nominal-batch.json`, `runs-batch/`: 10 repeated nominal 10-step runs (control-flow smoke)

## Not claimed

- Motion, task success, cycle time or reliability; all outcomes are scripted.
- Skills integration; see `docs/ocu/SKILLS-INTEGRATION-READINESS.md`.
