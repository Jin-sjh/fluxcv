# Verification

任务起点提交：`6a9cef0`

## 任务验证

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 新增匹配规则与排序测试 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_import_matching.py` | 先失败后通过 | 新增 5 个用例：截图案例 `name_prefix`+`same_org_time`、名称包含、空时间不命中、2 字短名称不命中、加权分排序 |
| 1.2 实现匹配原因与排序 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_import_matching.py tests/test_resume_import_extract.py tests/test_resume_import_flow.py` | `48 passed` | 匹配仍为纯函数，`existing` 判定、点匹配、最多 3 个候选不变 |
| 1.3 后端全量回归 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | `1518 passed, 1 skipped in 359.75s` | 基线为 `1513 passed, 1 skipped`，新增 5 个测试全部通过，无新增失败 |
| 2.1 新增搜索分组选择器组件 | `cd frontend && npx tsc --noEmit`、`npm run lint` | `tsc` 退出码 0；`No ESLint warnings or errors` | 曾发现 React `KeyboardEvent` 类型与 DOM 全局同名导致 tsc 报错，改用 `KeyboardEvent as ReactKeyboardEvent` 后通过 |
| 2.2 面板替换与 props 传递 | `cd frontend && npx tsc --noEmit`、`npm run lint` | 0 错误 0 警告 | `ai-panel.tsx` 与 `library-panel.tsx` 传入已有 `projects`/`points`；旧 `Select` 与本地 `REASON_LABELS` 已移除 |
| 2.3 前端静态检查与构建 | `cd frontend && npm run lint`、`npx tsc --noEmit`、`npm run build` | 全部通过；build 静态页 `9/9` | 构建前停止本地 dev server；构建后 `git restore --source=HEAD --staged --worktree -- frontend/dist` 与 `git clean -fd -- frontend/dist` 还原 `frontend/dist` |
| 3.1 真浏览器 QA | `backend\venv\Scripts\python -X utf8 %TEMP%\opencode\s64-qa\qa.py` | `30 checks passed, 0 failed` | 脚本与截图存 `%TEMP%\opencode\s64-qa\`（`qa.py`、`picker-open.png`、`picker-selected.png`），不入库 |
| 3.2 规格、API 文档与变更归档 | 见「规格一致性」与「交付」 | 已完成 | 正式规格已同步；`backend/API.md` 10.3 已更新；归档 `.viberigor/changes/archive/2026-12-28-refine-import-project-merge/`；本地提交并检查提交信息 |

## 规格一致性

检查时间：2026-12-28　轮次：第 1 轮　改动范围：`6a9cef0..HEAD`（匹配规则、前端选择器、测试、规格与 API 文档）　检查方式：主执行者对照 `proposal.md`、`design.md`、规格 delta 与全部改动文件逐条核对，并运行后端全量测试、前端 lint/tsc/build 与真浏览器 QA。

### 对照汇总

| 承诺来源 | 行数 | 符合 | 有问题 | 不适用 | 未核对 |
|---|---|---|---|---|---|
| 任务 | 8 | 8 | 0 | 0 | 0 |
| 需求（修改） | 1 | 1 | 0 | 无新增/删除/改名 | 0 |
| 场景 | 9 | 9 | 0 | 0 | 0 |
| 设计决定 | 6（D1–D6） | 6 | 0 | 0 | 0 |
| 验收条件 | 6 | 6 | 0 | 0 | 0 |
| 规格外行为 | 无 | 无 | 0 | 无 | 无 |

核对要点：
- 后端（D1/D2）：`matching.py` 新增 `PROJECT_NAME_KEY_MIN_CHARS = 4`、`_name_reasons`（`same_name`/`similar_name`/`name_contains`/`name_prefix`）、`_project_reasons`（`same_org_role_time`/`same_org_time`）、`_match_score` 与 `(priority, score)` 排序；`_candidate_entry` 直接接收 `kind`，返回前移除内部 `_score`；`match_point` 与 `eligible_suggested_update` 未改。
- 前端（D3/D4/D5）：`project-target-picker.tsx` 导出 `REASON_LABELS` 与 `ProjectTargetPicker`；推荐区按 `candidates` 显示原因中文、全部项目区始终列出其余点库项目并去重；搜索覆盖名称/类型/组织/角色/时间/点描述；选项与触发按钮显示类型、组织、角色、时间、点数；无推荐提示、空库提示、无结果提示齐全；`MergeTargetSummary` 显示目标项目、已有经历点数量与抽取项目元信息；Esc 用 `window` 捕获阶段监听，只关下拉并阻断 Radix Dialog 关闭；键盘上下键循环聚焦选项、点击外部关闭、选择后回焦。
- 边界（D6）：未改 `ImportProjectDecision`、commit 路由与服务写入逻辑；`ResumeImportPanel` 仅新增 `projects`/`points` 必传 props，由 `ai-panel.tsx`/`library-panel.tsx` 传入；未新增依赖与持久化数据。
- 规格外说明：`README.md`/`项目说明文档.md` 未提及匹配原因细节，无需同步；`frontend/dist` 未提交。

### CRITICAL

无。

### WARNING

无。

### SUGGESTION

无。

### 结论

0 CRITICAL、0 WARNING、0 SUGGESTION；8 任务 / 1 修改需求 / 9 场景 / 6 设计决定 / 6 验收条件全部符合，无规格外行为。

## 回归验证

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | `cd frontend && npm run lint`、`npx tsc --noEmit`、`npm run build` | lint 0 错误 0 警告；tsc 退出码 0；build 成功（9/9 静态页）；`frontend/dist` 已还原 | 0 | 0 |
| 单元 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_import_matching.py`（最终源码复跑） | `24 passed in 0.18s` | 0 | 0 |
| 集成 | `tests/test_resume_import_extract.py`、`tests/test_resume_import_flow.py`（同相关组运行） | 相关组 `48 passed` | 0 | 0 |
| 兼容性回归 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | `1518 passed, 1 skipped in 359.75s` | 0 | 0（与基线 1 skipped 一致） |
| 端到端 | 真浏览器 QA `backend\venv\Scripts\python -X utf8 %TEMP%\opencode\s64-qa\qa.py` | `30 checks passed, 0 failed`；0 console/pageerror | 0 | 0 |
| 性能与安全 | 匹配为纯函数无 I/O；选择器只读 `projects`/`points`，提交仍走既有登录与点库校验 | 通过 | 0 | 0 |
| 提交信息 | `sh tools/check-commit-msg.sh --range 6a9cef0..HEAD` | 阶段 7 提交后运行并通过（见「交付」） | 0 | 0 |

## QA

QA 环境：本地 dev server `http://localhost:3000`（登录 demo 账号）；脚本 `%TEMP%\opencode\s64-qa\qa.py` 通过 Playwright Chromium 拦截 `/api/ai/status`（`llm_available=true`）、保存原文、抽取经历、建议任务与提交接口，走完整「工作区功能 → 导入简历 → 粘贴原文 → 保存原文并抽取经历」流程，抽取响应含无候选项目（"抖音电商推荐算法（校招版）"，`match.kind=new`）与有推荐候选项目（"到店商家智能客服（二期）"，`possible_duplicate`/`name_contains`）。

断言覆盖（30 项全部通过）：
- 两行项目渲染；无候选项目切「并入已有项目」后显示选择器；展开显示 listbox 与提示「未自动匹配到已有项目，已列出点库全部项目，可手动选择」。
- 列出点库全部 6 个项目；选项含组织/时间/「条经历点」元信息；按组织搜索（字节跳动）剩 1 项；按经历点描述搜索（推荐系统）命中「推荐系统召回优化」；无结果提示「没有匹配的项目」。
- 按名称搜索并选中后下拉关闭、触发按钮显示已选项目、对照摘要显示「将并入：…已有…」「抽取项目：…」及源元信息。
- 重新展开后选中项 `aria-selected=true`；按 `ArrowDown` 焦点进入 `role=option`；按 Esc 只关下拉且外层导入弹窗仍打开。
- 有推荐候选项目的选择器显示「推荐匹配」「推荐原因：名称包含」与「全部项目」分组，推荐项目不在全部区重复（总选项仍为 6）。
- 点击「确认保存」拦截到 commit 请求，项目含 `action="merge"`、`existing_project_id` 非空且带所选点；全程无 console/pageerror。

## 交付

- 本地提交：本次改动（匹配规则与测试、选择器与面板、规格与 API 文档、归档目录、执行记录与测试基线），不推送、不开 PR、不合并、不发布（需用户当次明确同意）。
- 提交信息检查：`sh tools/check-commit-msg.sh --range 6a9cef0..HEAD` 通过。
- 工作区：除既有运行时产物/日志外无未提交改动。
- 范围外问题：无。
