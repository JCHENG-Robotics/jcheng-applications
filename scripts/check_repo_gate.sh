#!/usr/bin/env bash
# Repository gate for jcheng-applications. Run locally or from CI:
#
#   bash scripts/check_repo_gate.sh
#
# It looks at tracked files and at new files that are not ignored. It touches no robot or device.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

fail() { printf 'GATE FAIL: %s\n' "$*" >&2; exit 1; }
step() { printf '== %s\n' "$*"; }
repo_files() { git -c core.quotePath=off ls-files --cached --others --exclude-standard "$@"; }

step "secrets"
rc=0
hits="$(git grep --untracked -IlE 'ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----')" || rc=$?
# 1 is "no match"; anything else is a hit or a failed scan.
[[ "$rc" -eq 1 ]] || fail "possible secret material (git grep rc=$rc): $hits"

# A sourced ROS setup injects pytest plugins that break or silently skip this
# suite; these tests need no ROS.
unset PYTHONPATH

step "no weights, recordings, run data or env files"
bad="$(repo_files | grep -E '^(datasets|models|data|runs|exports)/|\.(pt|onnx|engine|bag|mcap|db3|mp4|avi|db|sqlite|sqlite3|env)$|_openvino_model(/|$)' || true)"
[[ -z "$bad" ]] || fail "keep these outside the repository:"$'\n'"$bad"

step "no file over 5 MB"
bad="$(repo_files | while IFS= read -r f; do
  if [[ -f "$f" && "$(stat -c%s "$f")" -gt 5242880 ]]; then printf '%s\n' "$f"; fi
done)"
[[ -z "$bad" ]] || fail "files over 5 MB:"$'\n'"$bad"

step "relative links"
repo_files '*.md' | python3 -c '
import re, sys
from pathlib import Path

broken = []
for name in sys.stdin.read().splitlines():
    doc = Path(name)
    if not doc.is_file():
        continue
    for target in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf-8")):
        path = target.split("#", 1)[0].split("?", 1)[0]
        if path and not re.match(r"[a-z]+:", target) and not (doc.parent / path).exists():
            broken.append(f"{name}: {target}")
sys.exit("broken relative links:\n" + "\n".join(broken) if broken else 0)
'

step "tests"
python3 -m pytest -q

step "gate OK"
