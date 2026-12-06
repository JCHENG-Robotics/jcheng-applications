#!/usr/bin/env python3
"""Run the OCU offline 10-step task and failure/recovery matrix.

Writes hash-chained application run records under ``runs/`` and a summary JSON.
No HTTP, DDS, device or motion path is used.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from jcheng_applications.offline_demo import run_matrix, run_nominal_batch


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="evidence/20261206_ocu_task")
    args = parser.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    report = run_matrix(record_dir=out / "runs")
    (out / "offline-task.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    batch = run_nominal_batch(10, record_dir=out / "runs-batch")
    (out / "nominal-batch.json").write_text(json.dumps(batch, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    lines = [
        "# OCU offline task evidence — 2026-12-06",
        "",
        "> Offline mock gateway only. A `COMPLETED` is a protocol result, not a",
        "> robot action. The software stop is not an e-stop.",
        "",
        "Method and limitations: [`docs/ocu/D1-OFFLINE-TASK.md`](../../docs/ocu/D1-OFFLINE-TASK.md).",
        "",
        f"- nominal: {report['success']['state']}, {report['success']['steps']} steps",
        f"- failure cases: {len(report['failure_cases'])}",
        f"- nominal batch: {batch['successes']}/{batch['count']} succeeded with 10 steps",
        f"- positive recovery: {report['positive_recovery']['recovery']['action']} "
        f"-> {report['positive_recovery']['recovery_run']['state'] if report['positive_recovery']['recovery_run'] else 'none'}",
        f"- violations: {len(report['violations'])}",
        "",
        "| case | state | steps | stops | recovery |",
        "|---|---|---:|---:|---|",
    ]
    for entry in report["failure_cases"]:
        lines.append(
            f"| {entry['case']} | {entry['summary']['state']} | {entry['summary']['steps']} | "
            f"{entry['stop_calls']} | {entry['recovery']['action']}: {entry['recovery']['reason']} |"
        )
    lines += ["", "## Violations", ""]
    lines.extend(f"- {item}" for item in report["violations"]) if report["violations"] else lines.append("None.")
    lines += [
        "",
        "## Files",
        "",
        "- `offline-task.json`: matrix, policy, per-case terminal state and recovery decision",
        "- `runs/`: 13 hash-chained application run records (success, 10 failures, positive control, recovery)",
        "- `nominal-batch.json`, `runs-batch/`: 10 repeated nominal 10-step runs (control-flow smoke)",
        "",
        "## Not claimed",
        "",
        "- Motion, task success, cycle time or reliability; all outcomes are scripted.",
        "- Skills integration; see `docs/ocu/SKILLS-INTEGRATION-READINESS.md`.",
    ]
    (out / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out}; violations={len(report['violations'])}")
    return 1 if report["violations"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
