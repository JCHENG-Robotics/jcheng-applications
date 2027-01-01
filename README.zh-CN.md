# jcheng-applications

**简体中文** | [English](README.md)

> 状态：**实验性**，2026-12-17。版本 0.2.0 release candidate，固定
> `jcheng-interfaces` v0.9.0（2026-12-07）。
> 准入骨架加任务编排核心：配方校验、确定性规划、面向抽象网关端口的失败关闭
> 运行器、M2 只读传输，以及 M3 面向 mock 网关的受监督 `run`。共享执行核心
> 已抽取；M1.5 py_trees 引擎与独立 Run Supervisor 作为可选 `--engine tree`
> 提供。S3 v0 的声明分支与三值选择器在两个引擎上都使用位置索引 arm 事实。
> 原契约基线 `jcheng-interfaces` v0.8.0 经 v0.5.0 → v0.6.0 → v0.7.0 → v0.8.0
> 四步于 2026-12-02 完成，并于 2026-12-07 迁移到 v0.9.0；v0.8.0 增加租约/安全代次与停止类型字段，本客户端只
> 原样传输、尚未据此拦截；v0.9.0 是隔离技能消费的数据契约。离线 ArmPi Ultra × ore_sorting
> 参考集成，以及带验收门禁的八用例 mock 选矿任务，全部在回环 mock 网关上运行。
> 默认仍是 linear。不使用硬件，也不在机器人上运行。
> 本文为英文主文档的中文对照；如有歧义，以英文版为准。

`jcheng-applications` 是 JCHENG 生态的 L4 任务编排应用。它把操作员编写的配方
（recipe）转换为确定性的意图请求序列，并交给 `jcheng-system` 网关评估。它不是
操作台——操作台是 [`jcheng-studio`](https://github.com/JCHENG-Robotics/jcheng-studio)——
也不是运动权威。控制租约、deadman、限幅、停止锁存与唯一运动入口都属于系统层；
应用只逐步提出请求，并原样报告网关的回答。

## 主线进展（2026-12-17）

主线新增 E07 草稿配方 PiPER 固定单元搬运（[#40](https://github.com/JCHENG-Robotics/jcheng-applications/pull/40)，2026-12-17）：`recipes/piper-fixed-cell-transfer.yaml` 是五步占位 `JOINT_STEP`/`GRIPPER` 配方（`approach-pick`、`grasp`、`seat-fixture`、`release`、`retreat`），绑定 `jcheng-interfaces` v0.9.0 契约与 SCEN-01 `fixed_cell_transfer` 0.1.0 声明。目标位置仅为占位：未标定、未获站点授权，也不是硬件程序。离线测试覆盖配方加载、确定性规划，以及在 mock 网关上运行的受监督测试（绑定试验 `run_id`、会话与每步 intent id）。2026-12-17 本地门禁：仓库门禁通过；**258 通过，6 跳过**；不使用硬件。

## 主线进展（2026-12-10）

2026-12-07 同步之后编排代码未变。主线继续固定 `jcheng-interfaces` v0.9.0（`sha256:e2688e93…`），仓库门禁与 256 通过/6 跳过的测试套件在 2026-12-10 的 `origin/main` 树上本地通过。隔离技能消费者仍为离线件，未被 CLI、`run_supervised` 或任一引擎导入；生产集成与已部署网关仍未完成。

## 主线进展（2026-12-07）

主线已在 [capability.yaml](capability.yaml) 中固定 `jcheng-interfaces` v0.9.0（`sha256:e2688e93…`，2026-12-07，[#37](https://github.com/JCHENG-Robotics/jcheng-applications/pull/37)）。 [隔离的技能消费适配器](docs/SKILL_CONSUMER_ADAPTER.md)解析精确版本并映射回放结果，默认执行引擎未改动。

## 范围与边界

| 项 | 本仓库 |
|---|---|
| 层 | L4 任务编排（见[仓库分类](https://github.com/JCHENG-Robotics/.github/blob/main/docs/repo-taxonomy.md)） |
| 运行位置 | 操作员笔记本或工作站；绝不在机器人上运行 |
| 输入 | 配方 YAML、显式的每会话 `Authorization` 记录，以及网关的 `ContractInfo` / `SafetySnapshot` / `MotionResult`（M2/M3） |
| 输出 | 带稳定幂等键的确定性 `Plan`；`RunReport`；网关意图请求；仓库外的哈希链运行记录（M3） |
| 运动授权 | 无。控制租约、deadman、限幅、停止锁存与运动执行都属于系统层 |
| 硬件访问 | `none` |
| 拥有的设备 | 无 |
| 禁止 | 加入 DDS 域 0/41/42、`rclpy` 或 `ros2` CLI、设备访问、厂商话题、直接执行运动、`/cmd_vel`、SSH 登录机器人、把令牌放进 git、伪造或插值状态、对结果未知的运动自动重试、无人值守的硬件运行 |

权威划分是结构性的，不是编码约定：

- M3 在首次提交前通过网关获取**客户端租约引用**，并在所有终态路径释放。系统层
  拥有租约、可随时撤销，并且仍是运动的唯一来源。
- 配方是对意图序列的请求，不是可直接访问设备的程序。
- 运行器每步最多提交一个意图，绝不重试。超时、结果未知，或完成但缺少总线实测，
  都会停止本次运行。
- 运行需要该会话显式批准、且覆盖所需作用域的授权记录。上一个会话的授权不会延续。
- 系统层可以在任意时刻拒绝、中止、抢占或停止。应用原样报告该结果。
- 应用不是急停。平台没有急停、制动、编码器或自碰撞模型；系统层的停止锁存是
  软件停止。

## 目录

```text
jcheng-applications/
├── capability.yaml                 # 准入清单（motion_source，hardware_access: none）
├── docs/
│   ├── ARCHITECTURE.md             # 平面、组件与运行状态机
│   ├── INTEGRATION.md              # 网关契约、准入与失败语义
│   ├── RECIPES.md                  # 配方格式、步骤、幂等与授权
│   ├── REFERENCE_INTEGRATION.md    # 固定产物参考集成与单元匹配
│   ├── ORE_SORTING_MOCK_TASK.md    # mock 网关上的八用例合成任务
│   ├── TASK_ENGINE.md              # 设计：树执行器、监督器与策略选择
│   ├── M1_5_VALIDATION.md          # py_trees 隔离技术验证报告
│   └── SKILL_CONSUMER_ADAPTER.md   # 隔离的候选消费者适配器（契约未接受）
├── recipes/
│   ├── example-supervised-transfer.yaml  # v0.1 离线示例；不是硬件程序
│   └── example-declared-branch.yaml      # v0.2 facts/分支示例；mock 尺寸值
├── src/jcheng_applications/
│   ├── model.py                    # 配方模型、契约常量与规划器
│   ├── gateway.py                  # GatewayPort 协议与契约解析
│   ├── transport.py                # M2 只读 GET 传输（不提交意图）
│   ├── write_transport.py          # M3 lease/execute/stop 传输（仅 mock）
│   ├── lease.py                    # 租约获取、续约与释放
│   ├── runstore.py                 # 仓库外的哈希链运行记录
│   ├── supervised.py               # 租约 + 引擎 + 持久化报告
│   ├── core/                       # 共享预检、命令、分类、提交与 stop-once
│   ├── tree/                       # 可选 py_trees 引擎 + 独立 Run Supervisor
│   ├── runner.py                   # 基于共享核心的失败关闭线性运行器
│   ├── skill_consumer.py           # 隔离的候选消费者适配器（未接入）
│   └── cli.py                      # validate/plan/check/run 命令行
├── tests/                          # 契约、配方、传输、租约、树、受监督运行与离线集成测试
├── scripts/check_repo_gate.sh      # 仓库门禁（本地与 CI）
├── scripts/m1_5_pytrees_probe.py   # 候选运行时隔离探针（不是运行时依赖）
├── evidence/20261126_scaffold/     # M0/M1 证据记录
├── evidence/20261126_m1_5_pytrees/ # M1.5 隔离探针证据
├── evidence/20261126_m3_supervised/# M3 L3 受监督运行证据
├── evidence/20261126_m1_5_tree/    # M1.5 树引擎 L3 证据
├── evidence/20261126_t_c06/        # T-C06 完整 RunReport 对齐证据
├── evidence/20261126_s3_branches/  # S3 声明分支线性 L3 证据
├── evidence/20261126_s3_tree/      # S3 树分支 L3 与对齐证据
├── evidence/20261126_waiting/      # WAITING_FOR_OPERATOR 证据
├── evidence/20261126_derived_plan/ # Derived Plan 身份校验证据
├── VERSION
├── README.md / README.zh-CN.md
├── ROADMAP.md / CHANGELOG.md / ACCEPTANCE.md
└── LICENSE-REVIEW.md
```

## 依赖

- Python 3.10 或更新版本（CI 使用 3.12）、`PyYAML` 6.x、`pytest` 7.4+。
- `py_trees` 2.6（BSD-3）是 M1.5 引擎的**可选** `tree` extra：
  `pip install -e '.[tree]'`。默认 linear 引擎与仓库门禁不导入它；许可证
  审查仍未关闭。extra 固定 `py_trees==2.6.0`、`pydot==4.0.1`、
  `pyparsing==3.3.3`。
- 不需要 ROS，任何阶段都不需要：本仓库不加入 DDS 图，也不使用 RMW。网关是
  HTTP/WS 边界。
- 两个传输都使用标准库 `http.client`，不引入第三方 HTTP 依赖。M2 仅 GET；
  M3 只向声明 `mock` 能力的网关提交。
- 门禁不发起网络请求。传输测试绑定临时回环端口，不需要机器人、网关或网络监听。
- `run` 需要 `jcheng-system` 网关、操作员提供的 `Authorization` JSON 和环境变量
  中的网关令牌。它拒绝非 mock 网关，并把记录写在仓库外。

## 快速开始

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -e '.[test]'

# 校验随仓库提供的离线示例。
jcheng-applications validate recipes/example-supervised-transfer.yaml

# 打印确定性计划。不会联系网关。
jcheng-applications plan recipes/example-supervised-transfer.yaml \
  --run-id demo-001 --json

# M2 只读准入：仅 GET，不产生运动。令牌只从环境变量读取，不放在命令行。
export JCHENG_GATEWAY_URL=http://127.0.0.1:8766
export JCHENG_GATEWAY_TOKEN=...   # 由操作员设置；不得提交
jcheng-applications check --url "$JCHENG_GATEWAY_URL"

# M3 受监督运行：仅 mock 网关。配方必须使用单关节 JOINT_STEP；
# 系统 profile 每步只接受一个关节。
jcheng-applications run path/to/m3-recipe.yaml \
  --authorization /path/to/authorization.json \
  --run-id demo-002 \
  --url http://127.0.0.1:18766 \
  --store-dir ~/.local/state/jcheng-applications/runs \
  --evidence-class L3

# M4 硬件目标：此示例不构成任何授权。操作员必须提供单独的逐会话记录，
# 且网关必须声明 hardware 能力。
jcheng-applications run path/to/m4-recipe.yaml \
  --authorization /path/to/authorization.json \
  --run-id demo-004 \
  --target hardware \
  --evidence-class L5 \
  --url http://<gateway-host>:8766 \
  --store-dir ~/.local/state/jcheng-applications/runs

# 审计单条运行记录：只读、不联网。退出码 0 表示哈希链有效且存在终态记录，
# 不表示该次运行成功。
jcheng-applications verify demo-002 \
  --store-dir ~/.local/state/jcheng-applications/runs

# 与 CI 等价。
python3 -m pytest -q
bash scripts/check_repo_gate.sh
```

`run` 是唯一会提交运动的命令，且仅限 mock：健康接口未声明 `mock` 的网关一律
拒绝；它要求显式 `Authorization` 记录，获取并释放客户端租约，并把哈希链记录写
在仓库外。`check` 只读健康、契约、状态与安全。任何命令都不打开设备、不加入
DDS，也不自行执行运动。退出码：0 `SUCCEEDED`，1 `FAILED`/`ABORTED`，2 用法或
记录写入失败，**3 `WAITING_FOR_OPERATOR`**（无运动权限，需检查并重新授权）。
`run --derived-from <run-id>` 要求前序记录可验证，并且 recipe 版本、run id 与
授权会话全部更新；不满足时在任何网关调用前拒绝。

## 验证状态

| 声明 | 状态 | 证据 |
|---|---|---|
| 仓库门禁、文档集、单元与集成测试通过 | 已验证（L0/L1，2026-12-17） | `scripts/check_repo_gate.sh`；`python3 -m pytest -q`（258 通过，6 跳过）；`python3 -m pytest tests/integration -q`（32 通过） |
| PiPER 固定单元搬运草稿配方 | 草稿，仅离线/mock（2026-12-17）：关节目标为占位；可确定性加载与规划；mock 受监督运行绑定试验 `run_id`、会话与每步 intent id；未标定、未获站点授权 | `recipes/piper-fixed-cell-transfer.yaml`；`tests/test_piper_fixed_cell_recipe.py` |
| 准入清单、配方与测试固定 `jcheng-interfaces` v0.9.0（`>=0.9,<0.10`）及其契约哈希 | 已验证（L0/L1，2026-12-07） | `capability.yaml`；`tests/test_contract.py`；`docs/INTEGRATION.md` |
| 离线 ArmPi Ultra × ore_sorting 参考：固定设备快照与场景需求、能力匹配、确定性计划、mock 租约/停止、合成样本 | 已验证（L2，2026-11-28） | `tests/integration/test_armpi_ore_sorting_reference.py`；`docs/REFERENCE_INTEGRATION.md` |
| 八用例 mock 选矿任务：normal、no-target、unreachable、grasp-failure、timeout、authorization-failure、stop-request 与 capability-unmet 分类，失败时一次停止，PASS/FAIL/INCONCLUSIVE 基准区分 | 已验证（L2，2026-11-28） | `tests/integration/test_ore_sorting_mock_task.py`；`docs/ORE_SORTING_MOCK_TASK.md` |
| 配方按固定契约、作用域与各 kind 载荷规则校验 | 已验证（L1，2026-11-26） | `tests/test_recipe.py` |
| 计划确定，幂等键与运行绑定 | 已验证（L1，2026-11-26） | `tests/test_recipe.py`；`src/jcheng_applications/model.py` |
| 运行器在提交任何内容前拒绝缺失授权、作用域不足、契约不匹配、非 `ARMED_IDLE` 安全状态与缺失租约 | 已验证（L2，2026-11-26） | `tests/test_runner.py` |
| 被拒绝、中止、超时或未实测的步骤会停止运行，且绝不重试 | 已验证（L2，2026-11-26） | `tests/test_runner.py` |
| 仓库中不存在硬件、DDS 或运动执行路径；网络访问只允许 `transport.py` 与 `write_transport.py`，且写路径拒绝非 mock 网关 | 已验证（L0，2026-11-26） | `tests/test_no_hardware.py`；`tests/test_supervised.py` |
| 只读网关准入：四项 GET、有界超时、不重试、拒绝契约/鉴权/格式错误 | 已验证（L2，2026-11-26） | `tests/test_transport.py`；`evidence/20261126_m2_transport/`；[CI run 45748905495](https://github.com/JCHENG-Robotics/jcheng-applications/actions/runs/45748905495) |
| Shared Execution Core；线性与树引擎 | 已验证（L2，2026-11-26） | `tests/test_core.py`；T-C06 12 例完整 `RunReport` 对齐；`evidence/20261126_shared_core/`、`evidence/20261126_t_c06/` |
| 可选 py_trees 引擎 + 独立 deadline/cancel/stop 监督器 | 已验证（L2/L3，2026-11-26） | `tests/test_tree_runtime.py`；`evidence/20261126_m1_5_tree/`；py_trees 非默认；许可证审查未关闭 |
| 声明分支 + 位置索引 arm 事实 + 三值选择器（两个引擎） | 已验证（L1–L3，2026-11-26） | `tests/test_branches.py`；`tests/test_tree_branches.py`；`evidence/20261126_s3_branches/`、`evidence/20261126_s3_tree/`；命名/gripper 事实待补 |
| 终态 `WAITING_FOR_OPERATOR`：`operator_required` + CLI 退出码 3，无运动权限 | 已验证（L2，2026-11-26） | `tests/test_waiting.py`；`evidence/20261126_waiting/`；实时接管通道未实现 |
| Derived Plan 身份：前序记录校验、新 recipe 版本、新 run id、新授权会话，且在任何网关调用前拒绝 | 已验证（L1/L2，2026-11-26） | `tests/test_derived.py`；`evidence/20261126_derived_plan/` |
| 面向 mock 网关的受监督执行：租约获取/释放、3 步配方、拒绝即停、记录 | 已验证（L3，2026-11-26） | `evidence/20261126_m3_supervised/`；真实 `jcheng-system` 网关进程 + `MockStack`；无机器人 |
| 停止确认等级：旧响应仅为 S1；S2 必须由 `backend_confirmed` 明确确认；物理停止恒为 `unverified` | 已验证（L1–L3，2026-11-26） | `tests/test_stop_confirmation.py`；`evidence/20261126_stop_confirmation/`（真实系统 mock 网关，旧响应 S1）；R5 schema 评审待完成 |
| M4 目标门禁：hardware 必须同时有 L5 和声明 `hardware` 的网关；mock/L5 不匹配在租约前拒绝 | 已验证（L1，2026-11-27） | `tests/test_m4_target.py`；`evidence/20261127_m4_target/`；未实机 |
| 仓库外持久化、哈希链运行记录 | 已验证（L2/L3，2026-11-26） | `tests/test_supervised.py`；`evidence/20261126_m3_supervised/verify.txt` |
| 只读记录审计：哈希链、终态记录、停止等级；缺失/篡改/未完成均非零退出 | 已验证（L0/L1，2026-11-26） | `tests/test_audit.py`；`evidence/20261126_record_audit/` |
| 向真实机器人网关提交意图 | 未验证 | M4 需要单独授权会话与部署网关上的 C1–C5 |
| 任何硬件行为 | 未验证 | 无 L5 会话；无运行时 |

完整报告：[ACCEPTANCE.md](ACCEPTANCE.md)。

## 相关仓库

- [`jcheng-interfaces`](https://github.com/JCHENG-Robotics/jcheng-interfaces) — 网关 OpenAPI、WS 信封、消息 Schema 与契约哈希。
- [`jcheng-system`](https://github.com/JCHENG-Robotics/jcheng-system) — 特权运行时；网关所有者、租约持有者，也是运动的唯一来源。
- [`jcheng-studio`](https://github.com/JCHENG-Robotics/jcheng-studio) — L4 操作台；授权与观察会话的人机界面。
- [`jcheng-perception`](https://github.com/JCHENG-Robotics/jcheng-perception) — 建议感知目标，经网关呈现。
- [`jcheng-ops`](https://github.com/JCHENG-Robotics/jcheng-ops) — 无人值守健康与看门狗策略，由该仓库拥有。
- [`.github`](https://github.com/JCHENG-Robotics/.github) — 生态路线图、变更日志、验收与仓库分类。

## 许可证

MIT，见 [LICENSE](LICENSE)。第三方依赖保留各自的许可证，清单见
[LICENSE-REVIEW.md](LICENSE-REVIEW.md)。
