"""E07 draft PiPER fixed-cell recipe: offline validation, plan and mock run."""

from __future__ import annotations

from pathlib import Path

from jcheng_applications.model import Authorization, build_plan, load_recipe
from jcheng_applications.runstore import RunStore
from jcheng_applications.supervised import run_supervised
from jcheng_applications.transport import GatewayEndpoint
from jcheng_applications.write_transport import HttpGateway

from mock_gateway import NOW, TOKEN, MockGatewayServer

ROOT = Path(__file__).resolve().parents[1]
RECIPE_PATH = ROOT / "recipes" / "piper-fixed-cell-transfer.yaml"
RECIPE = load_recipe(RECIPE_PATH)


def test_recipe_loads_and_plan_is_deterministic():
    assert RECIPE.name == "piper-fixed-cell-transfer"
    assert RECIPE.contract_hash.startswith("sha256:e2688e93")
    assert tuple(RECIPE.scopes) == ("arm", "gripper")
    assert [step.name for step in RECIPE.steps] == [
        "approach-pick", "grasp", "seat-fixture", "release", "retreat",
    ]
    first = build_plan(RECIPE, "trial-0001")
    second = build_plan(RECIPE, "trial-0001")
    assert first == second
    assert len(first.steps) == 5


def test_mock_run_binds_trial_run_id_session_and_operation_ids(tmp_path):
    with MockGatewayServer() as server:
        endpoint = GatewayEndpoint(
            base_url=f"http://127.0.0.1:{server.port}", token=TOKEN, timeout_s=1.0
        )
        auth = Authorization(
            operator="operator",
            session_id="session-trial-0001",
            scopes=frozenset({"arm", "gripper"}),
            approved=True,
            approved_at=NOW,
        )
        result = run_supervised(
            HttpGateway(endpoint, operator_id="operator"),
            RECIPE,
            auth,
            run_id="trial-0001",
            store=RunStore(tmp_path / "runs"),
            recipe_hash="recipe-hash",
            evidence_class="L2",
        )
    report = result.report
    assert report.run_id == "trial-0001"
    assert report.session_id == "session-trial-0001"
    assert report.contract_hash.startswith("sha256:e2688e93")
    assert report.steps
    assert all(step.intent_id for step in report.steps)
