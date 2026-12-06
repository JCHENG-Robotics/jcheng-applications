"""SGC parity check: linear vs tree for the six semantic outcomes.

T-C06 already compares full ``RunReport`` objects for twelve scripted cases.
This test names the SGC six directly so the verdict is not inferred from a
different list, and it records the one intentional asymmetry: cancellation is
a tree-supervisor capability; the linear engine has no cancel entry point and
refuses a deadline instead of pretending to support it.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

pytest.importorskip("py_trees")

from jcheng_applications.model import Authorization, load_recipe  # noqa: E402
from jcheng_applications.runstore import RunStore  # noqa: E402
from jcheng_applications.supervised import run_supervised  # noqa: E402
from jcheng_applications.tree.runtime import RunSupervisor  # noqa: E402
from jcheng_applications.transport import GatewayEndpoint  # noqa: E402
from jcheng_applications.write_transport import HttpGateway  # noqa: E402

from mock_gateway import NOW, TOKEN, MockGatewayServer, completed  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RECIPE = load_recipe(ROOT / "recipes" / "example-supervised-transfer.yaml")
FIXED = datetime(2026, 12, 6, 0, 0, 0, tzinfo=timezone.utc)


def _gateway(port: int) -> HttpGateway:
    endpoint = GatewayEndpoint(
        base_url=f"http://127.0.0.1:{port}", token=TOKEN, timeout_s=1.0
    )
    return HttpGateway(endpoint, operator_id="operator")


def _auth() -> Authorization:
    return Authorization(
        operator="operator",
        session_id="session-sgc",
        scopes=frozenset({"arm", "gripper"}),
        approved=True,
        approved_at=NOW,
    )


def _run(server: MockGatewayServer, store: RunStore, engine: str):
    return run_supervised(
        _gateway(server.port),
        RECIPE,
        _auth(),
        run_id="run-1",
        store=store,
        recipe_hash="recipe-hash",
        evidence_class="L2",
        engine=engine,
        clock=lambda: FIXED,
    )


CASES = {
    "success": ([completed(), completed()], "SUCCEEDED"),
    "failure": (
        [completed(outcome="REJECTED", code="LIMIT_VIOLATION", bus_verified=False)],
        "FAILED",
    ),
    "timeout": (
        [completed(outcome="TIMEOUT", code="EXECUTE_TIMEOUT", bus_verified=False)],
        "INDETERMINATE",
    ),
    "unknown": (
        [completed(outcome="UNKNOWN", code="NO_TERMINAL", bus_verified=False)],
        "INDETERMINATE",
    ),
    "operator_takeover": (
        [completed(safety_state="STOP_LATCHED", stop_latched=True)],
        "ABORTED",
    ),
}


@pytest.mark.parametrize("case", sorted(CASES))
def test_five_outcomes_have_exact_report_parity(
    case: str, tmp_path: Path
) -> None:
    script, expected = CASES[case]
    with MockGatewayServer() as server:
        server.probe.results = [dict(item) for item in script]
        linear = _run(server, RunStore(tmp_path / "linear"), "linear")

        server.probe.results = [dict(item) for item in script]
        tree = _run(server, RunStore(tmp_path / "tree"), "tree")

    assert linear.report.state.value == expected, case
    assert tree.report == linear.report, case
    if expected in ("INDETERMINATE", "ABORTED"):
        assert linear.report.operator_required is True, case
        assert tree.report.operator_required is True, case
    if expected in ("FAILED", "INDETERMINATE", "ABORTED"):
        assert linear.report.stop_error is None, case


def test_cancel_is_tree_only_and_fails_closed_in_linear(tmp_path: Path) -> None:
    with MockGatewayServer() as server:
        with pytest.raises(ValueError, match="deadline_s requires the tree engine"):
            run_supervised(
                _gateway(server.port),
                RECIPE,
                _auth(),
                run_id="run-1",
                store=RunStore(tmp_path / "linear"),
                recipe_hash="recipe-hash",
                evidence_class="L2",
                engine="linear",
                deadline_s=1.0,
                clock=lambda: FIXED,
            )

    stops: list[str] = []

    def sink(reason: str) -> None:
        stops.append(reason)

    supervisor = RunSupervisor(sink)
    supervisor.start()
    supervisor.request_stop("operator cancel")
    supervisor.close()
    assert supervisor.halted is True
    assert supervisor.reason == "operator cancel"
    assert stops == ["operator cancel"]
    assert supervisor.stop_error is None

    from jcheng_applications.runner import TaskRunner

    assert not hasattr(TaskRunner, "cancel")
