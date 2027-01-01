"""Manifest and packaging checks."""

from __future__ import annotations

from pathlib import Path
import re

import yaml

from jcheng_applications import __version__
from jcheng_applications.model import (
    CONTRACT_HASH,
    INTERFACES_RANGE,
    SYSTEM_API_RANGE,
    load_recipe,
)

ROOT = Path(__file__).resolve().parents[1]


def test_version_matches_everywhere() -> None:
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    manifest = yaml.safe_load(
        (ROOT / "capability.yaml").read_text(encoding="utf-8")
    )
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(r'^version = "([^"]+)"', pyproject, re.MULTILINE)
    assert match, "pyproject version not found"
    assert version == __version__ == manifest["version"] == match.group(1)


def test_manifest_matches_m3_admission() -> None:
    manifest = yaml.safe_load(
        (ROOT / "capability.yaml").read_text(encoding="utf-8")
    )
    assert set(manifest) == {
        "schema_version",
        "name",
        "version",
        "contract",
        "safety",
        "hardware_access",
        "runtime",
    }
    assert manifest["schema_version"] == 1
    assert manifest["name"] == "jcheng-applications"
    assert manifest["contract"] == {
        "interfaces": INTERFACES_RANGE,
        "contract_hash": CONTRACT_HASH,
        "system_api": SYSTEM_API_RANGE,
    }
    assert manifest["safety"] == {
        "class": "motion_source",
        "scopes": ["arm", "gripper"],
        "requires_lease": True,
        "max_rate_hz": 1,
        "deadman_ms": 500,
    }
    assert manifest["hardware_access"] == "none"
    # A gateway intent source, not a DDS capability.
    assert manifest["runtime"] == {
        "ros_domains": [],
        "publishes": [],
        "subscribes": [],
    }


def test_shipped_example_recipe_matches_the_pin() -> None:
    recipe = load_recipe(ROOT / "recipes" / "example-supervised-transfer.yaml")
    assert recipe.contract_hash == CONTRACT_HASH
    assert recipe.scopes == ("arm", "gripper")
