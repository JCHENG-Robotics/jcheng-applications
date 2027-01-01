# License review — jcheng-applications

> Status: original code and documentation are **MIT** (owner decision,
> 2027-01-01); see [LICENSE](LICENSE). The third-party questions in section 4
> remain open.

## 1. Current facts

| Item | Fact |
|---|---|
| `LICENSE` file | MIT, `Copyright (c) 2026 Kewei (Jericho) Cheng` |
| Code in v0.1.0 | Python orchestration core, tests, a shell gate and documentation |
| Runtime dependencies | `PyYAML` (MIT); optional `tree` extra: `py_trees==2.6.0` (BSD-3), `pydot==4.0.1`, `pyparsing==3.3.3` (MIT) |
| Test dependencies | `pytest` (MIT) |
| Robot or vendor code | none copied |
| Model weights or datasets | none |
| Ported code | none; the core is new |

## 2. Decision

MIT covers this repository's original code and documentation. Two points were
not decided with it and remain open:

1. Whether recipes authored by operators are code or data for licensing and
   contribution purposes.
2. How run reports and exported evidence are handled without implying they are
   covered by the repository license.

## 3. Third-party inventory

| Dependency | Use | Known/probable license | Risk |
|---|---|---|---|
| Python standard library | code | PSF | Low |
| PyYAML | recipe parsing | MIT | Low |
| pytest | tests only | MIT | Low |
| `py_trees` 2.6.0 | optional `tree` extra for the M1.5 engine; not the default engine | BSD-3-Clause | Low; tested in an isolated venv and in CI, wheel `78155ffa…89837` |
| `pydot` (transitive of py_trees) | graph rendering only; not used by the tick path | MIT | Low; pinned 4.0.1 in the `tree` extra |
| `pyparsing` (transitive of pydot) | parser used by pydot | MIT | Low |
| HTTP/WS client | M2/M3 gateway transport | Python standard library `http.client` (PSF) | None; no third-party client |
| Recipe files | operator-authored intent sequences | Organization decision | Decide before accepting third-party recipes |

## 4. Open questions

- [x] Confirm the copyright holder and year — `Kewei (Jericho) Cheng`, 2026.
- [x] Confirm the intended license for application repositories — MIT.
- [ ] Decide whether recipe files are code or data.
- [ ] Decide whether `py_trees` 2.6.0 (BSD-3) is approved as the optional
      `tree` extra and whether a notice is required. It declares `pydot>=1.4`;
      pydot 4.0.1 and pyparsing 3.3.3 are pinned with it.
- [ ] Decide whether the tree engine may become the default engine after the
      review; it is opt-in today.
- [ ] Confirm that pydot 4.x is acceptable for py_trees 2.6 rendering; the
      tick path does not use it and rendering compatibility is untested.
- [x] Record the ecosystem-wide decision in `.github/docs/license-review.md`.

## 5. Related

- [`.github/docs/license-review.md`](https://github.com/JCHENG-Robotics/.github/blob/main/docs/license-review.md)
- [Acceptance report](ACCEPTANCE.md)
- [README](README.md)
