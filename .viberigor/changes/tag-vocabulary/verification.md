# Verification

## 任务验证

| 任务 | 命令 | 结果 |
|---|---|---|
| 1.1 词表数据与启动校验 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_tag_vocabulary.py` | 10 passed（先写测试，导入失败→占位→断言失败→实现） |
| 1.1 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 730 passed（基线 720 + 新增 10） |
| 1.2 标签归一函数 | `pytest -q tests/test_tag_normalize.py` | 先写测试（导入失败）→ 实现 → 10 passed。一处期望修正：“内部  工具”与“内部工具”不同（归一只折叠空白为单个空格，不删除），测试按设计改为折叠后的比较 |
| 1.3 能力域查询 | `pytest -q tests/test_tag_vocabulary.py -k domain` | 先 3 failed（函数不存在）→ 实现 → 通过 |
| 1–1.3 全量 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 743 passed |
| 2.1 兼容读取 | `pytest -q tests/test_tag_library_writes.py -k "legacy or saving"` | 先失败（键不存在）→ 实现 `ensure_tag_state` → 通过 |
| 2.2 写入归一 | `pytest -q tests/test_tag_library_writes.py` | 先 11 failed → 接入 `_add_point`、`update_point`、`add_suggested_points`（经 `_add_point`）、`rollback`、`delete_point`、归档 → 通过 |
| 2.3 过滤与迁移 | 同上（含迁移端到端测试） | 过滤归一与迁移归一通过 |
| 2.x 全量 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 首次运行 5 个既有测试失败，原因是测试数据使用了词表外的标签（增长、数据、新、t1、新标签），属于本变更预期的行为变化，见下 |

### 既有测试数据的改动（检查点 1）

只改输入标签，断言的含义不变，没有放宽断言：

| 文件 | 原标签 → 新标签 | 原因 |
|---|---|---|
| `tests/test_gap_fill.py`（约 575、583 行，接口测试） | 增长 → 用户运营 | “增长”不在词表 |
| `tests/test_gap_fill_store.py`（27、54、59 行） | 数据 → 数据分析 | “数据”不在词表 |
| `tests/test_point_library.py`（246–247、404–408 行） | 新 → Python；t1 → Python | 非词表标签 |
| `tests/test_resume_snapshot.py`（754、759 行） | 新标签 → Python | 非词表标签 |

`tests/test_gap_fill.py` 中其余的“增长”“数据”只出现在纯校验函数的测试里（不经过点库），保持不变。

## 任务 3（接口）

| 任务 | 命令 | 结果 |
|---|---|---|
| 3.1 查询接口 | `pytest -q tests/test_tag_routes.py -k "vocabulary or state"` | 先失败（路由不存在）→ 实现 `routes/tags.py` 并挂载 → 通过 |
| 3.2 自定义标签 | `pytest -q tests/test_tag_routes.py -k custom` | 通过。实现选择：同名同能力域重复提交返回 200 幂等；同名不同能力域返回 409 `TAG_CONFLICT`（规格未写，设计按冲突处理） |
| 3.3 待归位处理 | `pytest -q tests/test_tag_routes.py -k resolve` | 通过。归档时清单已移除该点，因此“跳过归档点”分支通过人为留下一条指向归档点的记录来覆盖（防御分支） |
| 3 全量 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 773 passed |

## 任务 4（迁移）

| 任务 | 命令 | 结果 |
|---|---|---|
| 4.1 计划与指纹 | `pytest -q tests/test_tag_migration.py -k "plan or fingerprint"` | 先失败（模块不存在）→ 实现纯函数 → 通过 |
| 4.2 预览与备份 | `pytest -q tests/test_tag_migration.py -k preview` | 通过；预览前后点库文件逐字节相同 |
| 4.3 确认迁移 | `pytest -q tests/test_tag_migration.py` | 14 passed。覆盖：指纹不一致 409 STALE_PLAN 且不写入；备份失败 500 BACKUP_FAILED 且不写入；无变化不写备份；归档点不迁移；迁移后历史保留旧标签 |
| 4 全量 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 787 passed |

实现选择（规格未明确，记录在此）：
- 归档点不参与迁移（归档点不能修改，与点库规则一致）。
- 含未知标签的点，未知标签从点上移走，因此它同时出现在 `mapped`（from/to）和 `pending` 中。
- 备份失败返回 500 `BACKUP_FAILED`，原因只给异常类型名，不给路径。

### 检查点 3（演示数据副本）

在 `scratchpad/tag-cp/data` 上执行（复制自 `backend/data/user_demo_001.json`，`DATA_DIR` 指向副本，未改动 `backend/data`）：
1. 先迁移到点库（10 个点，9 个不变）；人为给第一个点加入别名“数据驱动”和未知标签“区块链”（模拟归一规则上线前的数据）。
2. 预览：1 个点映射（`数据驱动、区块链` → `数据分析`），待归位 1 条（区块链，1 个点），不变 9 个；预览前后文件未变。
3. 确认：200，迁移 1 个点，待归位 1 条，备份 `user_demo_001-20261215T024459701964Z.json`。
4. 重复确认同一指纹：409 STALE_PLAN。
5. 迁移后该点标签为 `数据分析`，版本 2，历史动作为 `migrate`、`tag_migration`；清单显示区块链 1 个点。

## 任务 5（文档与回归）

| 任务 | 命令或检查 | 结果 |
|---|---|---|
| 5.1 API 文档 | 新增 `backend/API.md` 第 14 节（6 个接口、错误码、两处有意的行为变化） | `/api/tags` 出现 7 次 |
| 5.1 前端 | `git diff 954e33e..HEAD -- frontend` | 无改动。本变更没有前端接入，`frontend/src/types/` 与 api-client 不需要同步 |
| 5.2 全量测试 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 787 passed（基线 720，新增 67） |
| 5.2 编译 | `python -m compileall -q app tests` | 通过 |
| 5.2 数据目录 | `git status --short backend/data` | 无输出，`backend/data` 未改动 |
| 5.2 LLM 客户端 | 在 `tag_vocabulary/`、`routes/tags.py`、`point_library/` 中搜索 `OpenAI(`、`AsyncOpenAI(`、`chat.completions` | 0 处 |

## 阶段 5：验证与审查

### 规格一致性（独立只读审查）

由一个独立 agent 按规格逐条核对（增量规格 21+21 个场景、提案验收 1–9、设计决策 1–10、API.md 第 14 节）。结论与处理：

| 发现 | 处理 |
|---|---|
| 启动时不拒绝错误的词表（词表只在首次使用时加载） | 已修：`main.py` 启动时调用 `validate_vocabulary_at_startup()`；测试 `test_startup_check_refuses_a_malformed_builtin_vocabulary` |
| 同名的两条标准标签（如两个 “Python”）加载时不报错 | 已修：按条目序号判断重复，同名也拒绝；测试 `test_exact_duplicate_standard_name_is_rejected` |
| 预览按点汇总，缺少 AC5 要求的“每个标签”的三类结果 | 已修：计划新增 `tags` 字段（standard / mapped / pending，含点数）；测试 `test_plan_reports_result_per_raw_tag`；API.md 第 14.5 节已更新 |
| 待归位含 “/” 的标签无法调用处理接口（路由不匹配） | 已修：路由改为 `{raw:path}`，调用时斜杠编码为 `%2F`；测试 `test_resolve_accepts_raw_containing_slash`；API.md 第 14.4 节已说明 |
| 处理待归位时，已删除的关联点分支没有测试 | 已补：测试 `test_resolve_skips_deleted_point` |
| 指纹的算法与设计文字略有不同（设计写“点库文件内容去掉时间戳”，实现只哈希点的标签、状态、版本等子集，不含 source、projects 和历史） | 不改。子集满足“内容变化则指纹变化、时间戳不影响”的要求；设计文字在阶段 6 同步时说明 |
| 能力域查询没有独立路由 | 不改。设计决策 8 规定通过 `GET /vocabulary` 和 `GET /{user_id}` 返回能力域信息；词表每个标签带 `domain`，自定义标签带 `domain`。`resolve_domain()` 作为服务内函数已测试 |
| 添加自定义标签时，不会清理同名的待归位记录（待归位仍显示该标签，需手动处理） | 记为已知缺口，未修。规格只要求新写入的标签按自定义标签处理。留待用户决定是否在阶段 6 前补 |
| 写入之间没有锁（读-改-写，文件整体覆盖） | 既有限制，与设计“沿用点库现有的整文件读写”一致，不在本变更中修 |

**需要用户决定（未改代码）**：词表的别名方向。规格的两个场景（别名归一、按标签过滤）以“数据驱动”为标准标签、“数据分析”为别名，而定稿词表是“数据分析”为标准标签、“数据驱动”为别名（草稿中的“差异 1”）。用户确认“按新分类定稿”时没有明确回答这一点。两种选择：保留定稿词表并修改规格场景；或改回 PRD 写法。

### 六类验证

| 类别 | 命令或方法 | 结果 |
|---|---|---|
| 静态检查 | `ruff check --select F,B,SIM,E9,BLE,PLW` 于本变更新增与修改的文件 | All checks passed。其余 ruff 告警（typing 风格、`database.py` 既有代码）属于既有代码，不在本变更范围 |
| 单元 | `pytest -q tests/test_tag_*.py tests/test_tag_library_writes.py` | 全部通过 |
| 集成 | 经 `app.main` 的 TestClient 调用全部 `/api/tags` 接口 | 通过（`test_tag_routes.py`、`test_tag_migration.py`） |
| 兼容性回归 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 793 passed（基线 720）。含 characterization 测试 |
| 端到端 | 检查点 3 的演示：在演示数据副本上预览、确认、重复确认被拒、历史保留旧标签 | 通过。本变更无前端改动，未做浏览器端到端 |
| 性能与安全 | 见下 | 见下 |

性能与安全：
- 预览和确认都读取整个点库文件，与点库现有实现相同；指纹计算与计划都是线性的。
- 按标签过滤现在多读一次文件（`list_points` 与归一各读一次），规模小，记为可接受；后续若点库变大再合并读取。
- 所有路由经 `validate_user_id` 进入文件路径；备份文件名使用已校验的 user id；待归位的原始标签只作为字典键，不进入文件路径（已读代码确认）。
- 没有任何 LLM 调用（`OpenAI(`、`AsyncOpenAI(`、`chat.completions` 在本变更文件中为 0 处）。

### 数据与提交

- `git status --short backend/data`：无输出。
- 本阶段的修复提交在 `feat/tag-vocabulary`，未推送。

### 别名方向的决定（用户确认）

用户确认：词表按定稿，“数据分析”为标准标签，“数据驱动”为别名。据此修改：
- 增量规格：`tag-vocabulary` 的别名归一场景，`experience-point-library` 的新建归一场景与标签过滤场景，方向改为“数据驱动 → 数据分析”。
- `tasks.md` 任务 2.2 与 2.3 的描述；`proposal.md` 的别名表说明。
- 代码与测试本来就按定稿词表实现，无需改动。全量测试仍为 793 passed。

## 交付

### 规格同步

- 新建主规格 `.viberigor/specs/tag-vocabulary/spec.md`：7 个需求、21 个场景。`## Purpose` 暂为 TBD（增量规格没有提供 Purpose，按 vr-spec-sync 的规定留占位），需在交付前或之后补写。
- 合并增量到 `.viberigor/specs/experience-point-library/spec.md`：替换 5 个 MODIFIED 需求（新建、查询、人工优先的内容修改、回滚、从旧经历迁移），需求数仍为 11，场景数 37。
- 自检：两份主规格都没有增量标题（ADDED/MODIFIED/REMOVED/RENAMED），需求名不重复，每个需求都有 SHALL/MUST 和至少一个场景。

### 变更说明（写给使用者）

- **新增标签词表**：11 个能力域（参考企业招聘的职能大类），技能与工具共 58 个标签，部分带别名（如“数据驱动”是“数据分析”的别名）。
- **点库标签归一**：新建、修改、AI 建议、回滚、旧经历迁移写入标签时，别名和大小写、空白变体归为标准标签；词表外的标签不再保存在点上，记入“待归位”清单。
- **待归位与自定义标签**：可以在 `/api/tags` 查看清单，把待归位标签归入标准标签、别名或自定义标签；自定义标签必须指定能力域。
- **标签迁移**：现有点的标签需要先预览，确认后才写入；写入前自动备份点库文件到 `DATA_DIR/point_library/backups/`。

**对使用的影响**：
- 旧数据文件在用户确认迁移之前不会改动。
- 点库的写入接口请求和响应结构不变，但写入后 `tags` 里可能少了词表外的标签（它们进入待归位）。
- 按标签过滤时，别名也能命中标准标签。

**升级注意**：
- 升级后，老点库文件无需操作即可读取。
- 如需整理历史标签，先调用 `POST /api/tags/{user_id}/migration/preview`，确认后调用 `confirm`。
- 回滚迁移：用 `backups/` 下的备份文件覆盖 `DATA_DIR/point_library/{user_id}.json`。

### 与设计的差异（阶段 6 记录）

- 指纹：设计写“点库文件内容去掉时间戳”，实现哈希点的标签、状态、版本等子集，并纳入自定义标签与待归位。满足“内容变化则指纹变化、时间戳不影响”，设计文字在此说明。
- 能力域查询：设计决策 8 规定通过词表和用户清单接口返回，未增设独立查询路由。
- 词表别名方向：按用户确认，“数据分析”为标准标签、“数据驱动”为别名（与 PRD 示例相反）。

### 范围外问题（待用户逐条决定）

| 编号 | 内容 | 建议 |
|---|---|---|
| 待编号 | 点库所有写入路径都是“读取 → 修改 → 整文件写入”，没有锁；并发写入时后写者覆盖先写者（既有限制，本变更沿用） | 暂缓，另立任务 |
| 待编号 | `backend/app/database.py` 中 `supabase.Client` 导入未使用（既有代码） | 暂缓，顺手清理时再处理 |
| 关联 I-002 | 语义匹配路径的 prompt f-string 缺陷，导致发请求前就抛错，本变更无法对该路径做端到端验证 | 维持暂缓；修它时补这条路径的测试 |

**本变更自己的已知缺口（不算范围外）**：添加自定义标签时，不会清理同名的待归位记录，需要用户手动处理。计划在阶段 6 之后单独任务补上，或由用户决定暂缓。

### 提交与推送

- 本地提交：`e51072a` 之后的全部提交（阶段 1–5 与审查修复），最新为阶段 6 的规格同步提交。
- 分支 `feat/tag-vocabulary`，尚未推送，尚未开 PR。推送与开 PR 需要你明确同意。
- 未做：推送、PR、CI、合并、发布（均需用户当次同意）。

### PR 描述（待你同意后使用）

```
## 1. 需求文档与关联任务

- 需求文档：`.viberigor/changes/archive/...`（tag-vocabulary 的 proposal.md，合并后归档）
- 关联 Issue：无

## 2. 功能描述

建立标签受控词表（11 个能力域，按企业招聘职能大类），点库写入时把标签归一为标准标签；词表外的标签进入待归位清单；支持自定义标签和待归位处理；现有点的标签通过“预览 → 确认”迁移，确认前自动备份。

## 3. 修改范围

- `backend/app/modules/tag_vocabulary/`（新增）：词表数据与校验、归一、待归位与自定义标签的状态操作、迁移计划与指纹。
- `backend/app/modules/point_library/service.py`：写入路径接入归一与待归位同步；标签过滤归一；待归位处理、自定义标签、迁移预览与确认。
- `backend/app/routes/tags.py`（新增）、`backend/app/models/tag_vocabulary.py`（新增）、`backend/app/routes/__init__.py`。
- `backend/app/database.py`：新增 `backup_point_library`。
- `backend/app/main.py`：启动时校验词表。
- `backend/tests/`：新增 tag 相关测试；4 个既有测试的输入标签改为词表标签（断言未放宽）。
- `backend/API.md`：第 14 节。
- `.viberigor/specs/`：新增 tag-vocabulary 主规格，合并 experience-point-library 的 5 个需求。

有意未改动的部分：
- 前端：本变更无前端接入。
- 点库的整文件写入锁（既有限制）。
- 语义匹配路径的 prompt 缺陷（I-002，既有问题）。

## 4. 实现方案

见 `.viberigor/changes/archive/.../design.md`。要点：词表是版本化代码数据并启动校验；归一与待归位是纯函数，写入路径统一调用；迁移先计划后确认，指纹校验，备份失败则不写入。考虑过但未采用：数据库表存词表（项目以 JSON 文件存数据，词表不需要新存储）；会话式追问（不在本变更范围）。

## 5. 测试与验证

- 测试方式：`cd backend && ./venv/Scripts/python -m pytest -q tests`
- 测试结果：793 passed（基线 720，新增 73）
- 回归验证结果：无新增失败；characterization 测试全部通过。
- 静态检查：`ruff check --select F,B,SIM,E9,BLE,PLW` 于本变更文件通过。
- CI 报告：无（项目没有 CI 配置）

## 6. 影响与风险

- 兼容性：点库接口请求和响应结构不变；写入后标签内容可能减少（词表外标签进入待归位），这是有意的行为变化。
- 数据：旧数据在确认迁移前不改动；迁移前自动备份。
- 回退：回退提交即可恢复代码；数据回退用 `backups/` 备份文件覆盖。

## 7. 效果展示

无（接口变更，无界面）。

## 8. 其他说明

- 已知缺口：添加自定义标签时不清理同名待归位记录。
- 主规格 tag-vocabulary 的 Purpose 为 TBD，需补写。
- 请 Reviewer 重点看：归一与待归位的写入路径（`service.py`）、迁移的指纹与备份顺序（`confirm_tag_migration`）。

## 9. 提交前自检

- [x] PR 只包含本任务的改动，无关的修改已拆出或撤回（待推送前再核对）
- [x] 项目的测试命令已在最终提交上运行，结果写在第 5 节
- [x] 验收条件逐条有证据（见 verification.md 的规格一致性与验收记录）
- [x] 需要更新的文档已随本 PR 更新（API.md、主规格）
- [x] 第 6 节已写明影响范围和回退方法
- [x] diff 里没有密钥、凭证、令牌、个人数据或本机路径
```
