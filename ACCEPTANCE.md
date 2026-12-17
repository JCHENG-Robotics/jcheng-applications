# Acceptance report — jcheng-applications

> Status: **pass** as of 2026-12-17 for the v0.1.0 evidence set, limited to the
> offline/mock/L3
> scope. Version 0.2.0 release candidate reuses this evidence; the contract pin
> is now `jcheng-interfaces` v0.9.0. Local gates on the 2026-12-17 tree:
> repository gate OK; 258 passed, 6 skipped.
> Operator: JerichoCheng. Reviewer: pending.
> Scope: repository scaffold, offline orchestration core, M2 read-only transport,
> M3 supervised run against the real system mock gateway, the S3
> branch/tree/WAITING/derived-plan features, client-side stop-confirmation
> receipts (S1/S2 only; physical stop never claimed), a read-only run-record
> audit, the contract pin (v0.8.0 through 2026-12-02, v0.9.0 on 2026-12-07), the offline ArmPi Ultra × ore_sorting
> reference and the eight-case mock ore-sorting task with acceptance gates.
> No hardware is used, no deployed gateway is contacted and no robot motion is
> claimed.

## Main branch (2026-12-17)

The repository gate and the full suite (258 passed, 6 skipped) pass locally on 2026-12-17. The E07 draft PiPER fixed-cell transfer recipe ([#40](https://github.com/JCHENG-Robotics/jcheng-applications/pull/40), 2026-12-17) adds `recipes/piper-fixed-cell-transfer.yaml`, a five-step placeholder `JOINT_STEP`/`GRIPPER` recipe bound to the `jcheng-interfaces` v0.9.0 contract and SCEN-01 `fixed_cell_transfer` 0.1.0. Offline tests cover recipe loading, deterministic planning and a mock-gateway supervised run binding the trial `run_id`, session and per-step intent ids. Targets are placeholders only: not calibrated, not site-authorized and not hardware evidence. No orchestration runtime changed.

## Main branch (2026-12-10)

The repository gate and the full suite (256 passed, 6 skipped) pass locally on the 2026-12-10 `origin/main` tree. Main retains the `jcheng-interfaces` v0.9.0 pin (`sha256:e2688e93…`); no code, recipe or evidence changed after the 2026-12-07 sync. The skill consumer adapter remains offline and outside the execution path.

## Main branch (2026-12-07)

Main now pins `jcheng-interfaces` v0.9.0 (`sha256:e2688e93…`) in [capability.yaml](capability.yaml) ([#37](https://github.com/JCHENG-Robotics/jcheng-applications/pull/37), 2026-12-07). The repository CI passed on the updated main commit. The dated evidence below retains its original contract version and scope. The adapter remains limited to offline evidence.

## 1. Gates

| Gate | Command | Level | Result | Evidence |
|---|---|---|---|---|
| Repository gate | `bash scripts/check_repo_gate.sh` | L0 | pass | local, 2026-12-17 |
| Unit tests (with tree extra) | `python3 -m pytest -q` | L1 | pass (258 passed, 6 skipped) | `tests/`; local run 2026-12-17 |
| Offline integration tests | `python3 -m pytest tests/integration -q` | L1/L2 | pass (32 tests, 2026-12-17) | `tests/integration/` |
| PiPER fixed-cell transfer draft recipe | `pytest -q tests/test_piper_fixed_cell_recipe.py` | L1/L3 mock | pass (2 tests: recipe load/plan determinism; mock supervised run binds `run_id`, session and per-step intent ids) | `recipes/piper-fixed-cell-transfer.yaml`; `tests/test_piper_fixed_cell_recipe.py` |
| Contract pin | `tests/test_contract.py` against `jcheng-interfaces` v0.9.0 | L0/L1 | pass (manifest, recipes and tests use `>=0.9,<0.10` and the v0.9.0 hash) | `capability.yaml`; `tests/test_contract.py` |
| Offline ArmPi Ultra × ore_sorting reference | `tests/integration/test_armpi_ore_sorting_reference.py` | L2 | pass (pinned device/scenario artifacts, capability match, plan, mock lease/stop, synthetic samples) | `docs/REFERENCE_INTEGRATION.md` |
| Eight-case mock ore-sorting task | `tests/integration/test_ore_sorting_mock_task.py` | L2 | pass (8/8 expected classifications, one-stop failures, benchmark PASS/FAIL/INCONCLUSIVE discrimination) | `docs/ORE_SORTING_MOCK_TASK.md` |
| Offline runner against a fake gateway | `pytest -q tests/test_runner.py` | L2 | pass | `tests/test_runner.py` |
| M2 read-only transport | loopback mock gateway | L2 | pass (GET only, no retry, contract mismatch refusal) | `evidence/20261126_m2_transport/` |
| M3 supervised run | real `jcheng-system` mock gateway + `MockStack` | L3 | pass (lease, idempotency, persisted hash-chained record) | `evidence/20261126_m3_supervised/` |
| S3 declared branches — linear engine | mock gateway | L3 | pass (fact index 0=0.03, branch selected, 2/2 steps) | `evidence/20261126_s3_branches/` |
| S3 declared branches — tree engine | exact linear/tree report parity | L3 | pass | `evidence/20261126_s3_tree/` |
| WAITING_FOR_OPERATOR | both engines + loopback CLI | L2–L3 | pass (CLI exit 3, no motion authority) | `evidence/20261126_waiting/` |
| Derived-plan guard | verified predecessor before any gateway call | L3 | pass (zero-request refusal) | `evidence/20261126_derived_plan/` |
| Stop confirmation receipt | both engines; legacy/S1, explicit S2, failure, no stop | L1–L3 | pass (16 tests, 2 tree-only; L3 legacy S1 on the real system mock gateway) | `tests/test_stop_confirmation.py`; `evidence/20261126_stop_confirmation/` |
| Run-record audit | complete, stop levels, tampered, unparseable, incomplete, missing, unsafe id | L1 | pass (7 tests; read-only, no store creation) | `tests/test_audit.py`; `evidence/20261126_record_audit/` |
| M4 target gate | hardware needs L5 + hardware capability; mock/L5 mismatch; zero submissions on refusal | L1 | pass (4 tests) | `tests/test_m4_target.py`; `evidence/20261127_m4_target/` |
| P0 C1–C5 (system dependency) | `jcheng-system` concurrency probe | L3 | pass (zero double terminals) | `jcheng-system/e2e/reports/20261126_concurrency_probe_r2/` |
| Hardware | — | L5 | not run | — |

## 2. Verified claims

| Claim | Level | Evidence |
|---|---|---|
| The manifest declares `hardware_access: none`, pins the v0.9.0 contract hash and has no runtime surface | L0 | `capability.yaml`; `tests/test_contract.py` |
| The offline ArmPi reference validates a pinned device snapshot and scenario requirements pair, matches required capabilities and produces a deterministic plan with synthetic mock execution | L2 | `tests/integration/test_armpi_ore_sorting_reference.py`; `docs/REFERENCE_INTEGRATION.md` |
| The eight-case mock task classifies normal, no-target, unreachable, grasp-failure, timeout, authorization-failure, stop-request and capability-unmet cases as expected, with one stop on failure and no success claim outside `normal` | L2 | `tests/integration/test_ore_sorting_mock_task.py`; `docs/ORE_SORTING_MOCK_TASK.md` |
| The benchmark CLI distinguishes PASS, FAIL and INCONCLUSIVE using explicitly synthetic test thresholds; the observed suite stays inconclusive | L2 | `tests/integration/test_ore_sorting_mock_task.py` |
| Recipes validate deterministically and plans produce stable idempotency keys | L1 | `tests/test_recipe.py` |
| The runner refuses missing authorization, scope gaps, contract mismatch, non-`ARMED_IDLE` safety and missing lease before submitting | L2 | `tests/test_runner.py` |
| A failed, timed-out, unknown or unverified step requests one stop and is never retried | L2 | `tests/test_runner.py` |
| M2 reads gateway health/contract/state/safety with GET only, bounded timeouts, no retry and no fallback | L2 | `tests/test_transport.py` |
| M3 acquires and releases a lease, submits one recipe with stable keys and persists a hash-chained run record | L3 | `evidence/20261126_m3_supervised/` |
| Declared branches select deterministically on both engines with exact report parity | L3 | `tests/test_branches.py`; `tests/test_tree_branches.py` |
| A terminal WAITING_FOR_OPERATOR reports exit 3 and grants no motion authority | L3 | `tests/test_waiting.py` |
| `--derived-from` verifies the predecessor hash chain and requires a new recipe version, run id and authorization before any gateway call | L3 | `tests/test_derived.py` |
| The system P0 C2 double-terminal failure is resolved on the mock (C1–C5, stress loop) | L3 | system probe evidence |
| A legacy stop response records S1 only; S2 requires `backend_confirmed`; `physical_stop` is only `unverified`; a failed stop records no level | L1–L3 | `tests/test_stop_confirmation.py`; `evidence/20261126_stop_confirmation/` (real system mock gateway) |
| `verify` audits a run record read-only: chain, terminal entry, stop levels; missing/tampered/incomplete exit 1; no network or store creation | L1 | `tests/test_audit.py`; `evidence/20261126_record_audit/` |
| A hardware run requires `--target hardware`, L5 and a gateway advertising `hardware`; mismatches are refused before the lease or any submission | L1 | `tests/test_m4_target.py`; `evidence/20261127_m4_target/` |
| The draft PiPER fixed-cell recipe loads and plans deterministically, and a mock-gateway supervised run binds the trial `run_id`, session and per-step intent ids; targets are placeholders only | L1/L3 mock | `tests/test_piper_fixed_cell_recipe.py`; `recipes/piper-fixed-cell-transfer.yaml` |

## 3. Not verified

| Item | Reason | Risk |
|---|---|---|
| ArmPi reach, payload, gripper aperture and camera resolution | Match is `matched_with_unverified`; only DOF is matched | The offline reference cannot claim the cell meets the scenario |
| Cross-repo artifact contract and capability vocabulary | `jcheng.device_snapshot.v1` / `jcheng.scenario_requirements.v1` and the capability IDs are not converged | The reference is a local fixture pair, not a stable ecosystem interface |
| Ore-sorting task evaluation | `task_evaluation.evaluated: false`; no real data or business threshold | Mock classifications and benchmark discrimination are not a task-accuracy result |
| Deployed `armpi_debug_gateway` C1–C5 | Not probed | M4 cannot start until the deployed gateway repeats the contract |
| Hardware execution | No L5 session | No real-arm or chassis claim |
| Named/gripper facts | Requires a `jcheng-interfaces` proposal | Gripper-dependent branches cannot be expressed yet |
| R5 stop confirmation in the contract | Proposal only; schema review pending | The client supports the optional fields, but a deployed gateway cannot be required to send S2 yet |
| Lease/safety generation enforcement | v0.8.0 is pinned and the fields are transported unchanged; this client does not yet gate on `ControlLease.generation` | A stale lease relies on the gateway to reject it with `LEASE_GENERATION_STALE` |
| Live operator channel / resumption | Not implemented | WAITING is terminal; resumption is a new authorized run |
| py_trees promotion | Optional extra; licence review open | Tree engine is not the default |
| Operator authentication | Owned by `jcheng-studio` | This repository trusts the supplied authorization record |
| PiPER fixed-cell recipe physical execution | Targets are placeholders; no calibration, site authorization or hardware session | The recipe is not a hardware program and yields no seat, grasp or transfer result |

## 4. Limitations

- v0.1.0 is an offline/mock application. It is not used by the running robot.
- The ArmPi reference and the eight-case task are synthetic and offline; they
  make no hardware, deployment, grasp-accuracy or scenario-acceptance claim.
- The deployed gateway and hardware remain M4; no L5 claim is made.
- The tree engine is opt-in; the default is the linear engine.
- A completion claim always depends on the gateway's `bus_verified` value.
- No motion authority and no e-stop. The system layer's stop latch is a software
  stop; the platform has no e-stop, brake, encoder or self-collision model.
- Mock and fake-gateway results are never reported as hardware validation.
- The PiPER fixed-cell transfer recipe is a draft placeholder bound to the
  SCEN-01 declaration; it is not calibrated, not site-authorized and does not
  execute on hardware. A physical seat verdict comes from the independent
  perception witness, never from this recipe or gateway acceptance.

## 5. Sign-off

| Role | Name | Date |
|---|---|---|
| Operator | JerichoCheng | 2026-11-26 |
| Reviewer | pending | — |

## 6. Machine-readable report

None. Per-run reports, when produced, must validate against
`jcheng-interfaces/schemas/acceptance-report.v1.schema.json`.
