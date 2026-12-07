"""RSH-07 — contract identity reconciliation (applications side).

The deployed contract is jcheng-interfaces 0.8.0 with the pinned hash. The
applications client declared a ``>=0.9,<0.10`` range but also pinned minor 6, so
its range check rejected the real 0.8 contract. These tests pin the reconciled
behaviour.

Offline only: no gateway, no motion, no network.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from jcheng_applications.gateway import ContractInfo, contract_in_range
from jcheng_applications.model import (
    CONTRACT_HASH,
    CONTRACT_MINOR,
    INTERFACES_RANGE,
    SYSTEM_API_RANGE,
)

ROOT = Path(__file__).resolve().parents[1]


def _info(minor: int, contract_hash: str = CONTRACT_HASH) -> ContractInfo:
    return ContractInfo(
        major=0,
        minor=minor,
        patch=0,
        contract_hash=contract_hash,
        profile_hash="p",
        system_version="s",
    )


def test_declared_minor_matches_the_range_floor() -> None:
    match = re.fullmatch(r">=(\d+)\.(\d+),<(\d+)\.(\d+)", INTERFACES_RANGE)
    assert match is not None
    assert int(match.group(1)) == 0
    assert int(match.group(2)) == CONTRACT_MINOR


def test_deployed_0_9_contract_is_accepted() -> None:
    assert contract_in_range(_info(9)) is True


def test_old_0_8_contract_is_rejected() -> None:
    assert contract_in_range(_info(8)) is False


def test_hash_mismatch_is_rejected_even_in_range() -> None:
    assert contract_in_range(_info(9, "sha256:" + "0" * 64)) is False


def test_capability_manifest_agrees_with_the_model() -> None:
    manifest = yaml.safe_load((ROOT / "capability.yaml").read_text(encoding="utf-8"))
    assert manifest["contract"]["interfaces"] == INTERFACES_RANGE
    assert manifest["contract"]["contract_hash"] == CONTRACT_HASH
    assert manifest["contract"]["system_api"] == SYSTEM_API_RANGE
