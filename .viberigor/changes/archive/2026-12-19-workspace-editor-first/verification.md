# 验证记录：workspace-editor-first

任务起点提交：`f6bfd3f`

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_snapshot.py` | 实现前 9 failed、99 passed（新用例按预期失败）；实现后 108 passed | `selection: []` 由 422 变为 201；缺 `selection` 与 `point_ids: []` 仍 422 |
| 1.2 | 同上；再跑 `cd backend && ./venv/Scripts/python -m pytest -q tests` | 快照文件 108 passed；全量 1275 passed、1 skipped | 空白草稿改场景 200；含经历模块的草稿 409 `SCENARIO_NOT_CHANGEABLE`；非草稿 409 `RESUME_STATUS_CONFLICT` |
| 2.1 | `cd frontend && npm run lint`、`cd frontend && npx tsc --noEmit` | lint 0 错误 0 警告；tsc 退出码 0 | 只加方法与类型 |
| 2.2 | `npm run lint`、`npx tsc --noEmit`、`npm run build` | lint 0 错误 0 警告；tsc 退出码 0；构建通过，静态路由只有 `/`、`/_not-found`、`/workspace` | `/workspace/resume` 不再生成；构建后按规则还原 `frontend/dist` |
| 2.3 | `npm run lint`、`npx tsc --noEmit`、`npm run build` | lint 0 错误 0 警告；tsc 退出码 0；构建通过 | 浏览器实测见任务 4.1 |
| 3.1 | Grep `README.md`、`项目说明文档.md`、`backend/API.md` 中的 `/workspace/resume` 与「独立编辑页」 | 三个文件已无残留指向 | 阶段 5 规格一致性检查发现 `项目说明文档.md:47` 与 `README.md:5、12` 仍写独立编辑页，已改；`API.md` 已写 `selection` 可为空、`PATCH` 的 `scenario` 规则与「改场景不重算 `modules`、下次同步前导出不变」 |
| 4.1 | 隔离数据副本（`backend/.cache/qa-20261219/data`）+ 8010 端口后端 + 指向它的 `next dev`；浏览器三段实测 | 通过 | 详见「QA」；结束后停止两个服务，`git status --short -- backend/data frontend/dist` 为空 |

## 规格一致性

由独立只读子 agent 对照规划产物与代码检查，结论与处理：

- 文档残留（CRITICAL）：`项目说明文档.md:47`、`README.md:5、12` 仍写独立编辑页 `/workspace/resume` → 已改为工作区简历编辑页（见任务 3.1 行）。
- 抽屉开合与 `tab`（WARNING）：点「预览/编辑」后地址栏不再有 `tab`，抽屉却仍盖在编辑页上 → 打开快照前收起抽屉，并在 `tab` 参数消失时收起。
- 同值 `scenario`（SUGGESTION）：规格未定义非空白草稿传相同 `scenario` 的行为 → 规格补写「同值不写文件，也不校验是否空白草稿」，并补测试。
- 缺测试（SUGGESTION）：「保存过源码的空白草稿改场景后 `markup` 不变」与「场景被拒时同次请求其他字段不写入」→ 两条测试已补，快照测试 109 passed。
- `resume_id` 空串（SUGGESTION）：按不带参数处理 → 规格补写。
- 正式规格未同步（SUGGESTION）：已在阶段 6 同步；同步前按审查修复补齐了规格变更里缺的四处行为（抽屉面板状态保留、删除当前简历前确认、改场景后刷新列表、场景选项取模板）。
- `router.replace` 与决定字面不符（SUGGESTION）：`design.md` 决定 9 已改为写明用 `router.replace`。
- 其余需求与场景、实现一致：后端 `selection` 必填且 0–50、`point_ids` ≥1、改场景只动 `scenario` 与 `updated_at`、409 的 `details`；前端旧路由已删、选择器只在空白草稿显示、快捷插入集合 10 项且顺序取模板、只读与导出未变、四个入口与 AI 门禁、`tab` 写入与删除、删除后重解析、未保存修改确认。

## 回归验证

失败项逐个对照测试基线，标明是新增还是历史遗留。

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | `cd frontend && npm run lint`、`npx tsc --noEmit` | lint 0 错误 0 警告；tsc 退出码 0 | 无 | 基线里的类型/Lint 历史失败不在本任务范围，本次改动文件无报错 |
| 单元 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_snapshot.py` | 108 passed | 无 | 无 |
| 集成 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 1275 passed、1 skipped | 无 | 基线记录的 1 skipped |
| 兼容性回归 | 浏览器打开 `/workspace/resume?resume_id=…`；后端既有创建/更新/状态机测试 | 旧路由 404；既有测试全部通过 | 无 | 无 |
| 端到端 | 隔离后端 + 前端，浏览器三段实测（见 QA） | 通过 | 无 | 无 |
| 性能与安全 | 未做性能测量；安全核对：无新增外部输入入口，`/api` 仍要求管理令牌（隔离后端日志里未带令牌的首批请求返回 401），预览仍用 React 文本节点 | 无新增风险 | 无 | 无 |
| 提交信息 | 两次提交均由本地 commit-msg hook（`core.hooksPath=tools/git-hooks`）放行，未用 `--no-verify`；本机没有可用的 `sh`，`tools/check-commit-msg.sh` 未能直接运行 | `feat(backend): …`、`feat(frontend): …` 符合项目格式 | 无 | 无 |

## 审查

独立只读子 agent 审查 `git diff f6bfd3f..HEAD`（当时为 `8e5ce6c` + `52da992`），未发现 CRITICAL；下列意见逐条对照代码核实后处理：

| 意见 | 来源 | 处理 |
|---|---|---|
| 切简历后抽屉不收起，地址栏与 state 不一致 | 代码审查 WARNING | 已改：打开快照前收起抽屉，`tab` 参数消失时也收起 |
| in-flight 只包住创建请求，两次解析交错会建出第二份空白草稿 | 代码审查 WARNING | 已改：in-flight 覆盖「读列表 → 取草稿或创建」整段解析；两个标签页各自首次进入仍可能各建一份，接受（多余的草稿可在抽屉里删） |
| 新建草稿可能不出现在抽屉列表（并发刷新覆盖） | 代码审查 WARNING | 已改：快照刷新加请求序号、只应用最新响应；解析后的刷新移到 `active` 判断之后 |
| 换简历时选点状态残留 | 代码审查 WARNING | 不改：选点是抽屉里创建快照的工作状态，不属于某份简历；清空会丢用户已勾选的点 |
| 抽屉一关面板状态全丢 | 代码审查 WARNING | 已改：首次打开后保持挂载，收起用 `hidden` 隐藏 |
| 删除当前简历会静默丢未保存修改 | 代码审查 WARNING | 已改：删除前对有未保存修改的当前简历再确认一次；「删完最后一份回到空白草稿」是验收条件写明的行为 |
| 改场景后 `modules` 与新模板不一致 | 代码审查 SUGGESTION | 不改实现（保存即冻结），`API.md` 已写明下次同步前 `modules` 与导出不变 |
| 前端重复维护后端场景常量 | 代码审查 SUGGESTION | 已改：场景下拉取 `GET /api/scenarios` 的模板，取不到时退回内置三项 |
| 改场景后父级列表不刷新 | 代码审查 SUGGESTION | 已改：编辑器回调 `onSnapshotChanged`，页面刷新快照列表 |
| 409 的 `details.action` 取值不统一（`update` / `scenario`） | 代码审查 SUGGESTION | 不改：`action` 表示被拒绝的操作，规格与 `API.md` 已写明 |
| 空白草稿没有把选点写进当前简历的路径 | 代码审查 SUGGESTION | 属 Non-Goals，仍走抽屉里新建快照 |
| 前端 `UserProfile` 与后端同名但只声明子集 | 代码审查 SUGGESTION | 已改名 `UserProfileScenario` 并注明只声明用到的字段 |

修复后重跑：`npm run lint` 0 错误 0 警告、`npx tsc --noEmit` 退出码 0、`npm run build` 通过（静态路由 `/`、`/_not-found`、`/workspace`）；`pytest -q tests/test_resume_snapshot.py` 109 passed。

## QA

隔离环境：`DATA_DIR` 指向 `backend/.cache/qa-20261219/data`（演示数据副本），env 文件只含临时管理令牌、`DATA_DIR` 与 `CORS_ORIGINS`，不加载 `backend/.env` 的 LLM Key（后端日志：`LLM provider: openai, requires API key: True, available: False`）；后端跑在 8010 端口，前端 `next dev` 用 `NEXT_PUBLIC_API_URL=http://127.0.0.1:8010`。浏览器由 `browser_use` 子 agent 操作，三段均 PASS：

1. 打开 `/workspace`：输入管理令牌后页面是简历编辑页（标题「2026-12-19 #1」、状态「草稿」、「编辑模式 / 源码模式」、10 个快捷插入按钮、A4 预览空状态），URL 变为 `/workspace?resume_id=79b878d2-…`，没有「工作区功能」面板，没有错误提示。后端日志：`GET /api/profile/{uid}` 200 → `POST /api/resumes/{uid}` 201（空白草稿）。
2. 打开 `/workspace?tab=snapshot`：抽屉「工作区功能」展开并停在「快照」；在「录入」建项目「测试项目」并写入一个点（提示「已保存到点库」），在「手动选点」勾选（显示「已选 1 个点」），在「快照」创建出「2026-12-19 #2」；点它的「预览/编辑」后 URL 变为 `/workspace?resume_id=bab67ece-…`，编辑器标题变成「2026-12-19 #2」并显示项目经历内容。
3. 打开空白草稿 `?resume_id=79b878d2-…`：「简历场景」初始「校招」，按钮顺序为 教育经历→实习经历→项目经历→其他经历→荣誉奖项→专业技能→证书与语言→自我评价→工作经历→自定义模块；切到「社招」后变为 自我评价→工作经历→项目经历→教育经历→专业技能→证书与语言→荣誉奖项→其他经历→实习经历→自定义模块，集合仍 10 个；后端日志 `PATCH /api/resumes/{uid}/79b878d2-…` 200。打开 `/workspace/resume?resume_id=…` 返回 404 页面。

隔离后端日志还记录了首批未带令牌的请求返回 401（令牌门禁弹窗生效），以及 `GET /api/scenarios` 200（免令牌）。

阶段 5 审查修复（打开快照时收起抽屉、抽屉保持挂载、删除当前简历再确认、场景下拉取模板、改场景后刷新列表）是在这三段 QA 之后改的，只重跑了 lint、`tsc`、构建与后端测试，没有再跑浏览器。

### 无障碍

未做专项检查。抽屉用 `role="dialog"` + `aria-label`，开关按钮带 `aria-expanded`，遮罩点击可关闭；键盘焦点顺序未专项验证。

## 验收条件

| 验收条件 | 证据（测试名、命令输出或可观察结果） | 结论 |
|---|---|---|
| 1 有草稿打开最近一份、抽屉收起 | 代码：`page.tsx` 取列表里第一个 `status === "draft"`；后端 `test_list_is_newest_first_filters_by_status_and_has_summaries` 保证最新在前；QA 1 观察到抽屉收起 | 通过（“最近一份”由代码与后端测试保证，未单独截图） |
| 2 无草稿自动创建空白草稿、刷新不重复 | QA 1 + 后端日志 `POST /api/resumes` 201、URL 带 `resume_id`；防重复靠按用户 id 的 in-flight promise 与写回 `resume_id` | 通过 |
| 3 `selection: []` 201、缺字段 422、`point_ids` 空 422 | `test_create_blank_draft_keeps_only_profile_modules`、`test_model_create_accepts_empty_selection_but_still_requires_the_field` | 通过 |
| 4 `?tab=` 展开抽屉、切换与收起同步地址栏 | QA 2（`?tab=snapshot` 自动展开并停在快照）；切换写 `tab`、收起删 `tab` 由 `selectTab`/`closeDrawer` 实现 | 通过（地址栏同步为代码走查，未单独截图） |
| 5 列表入口改 `/workspace?resume_id=`、旧链接 404 | QA 2、QA 3；`npm run build` 的静态路由里没有 `/workspace/resume` | 通过 |
| 6 空白草稿改场景、按钮顺序变化、集合不变 | QA 3 + 后端日志 PATCH 200；`test_update_scenario_on_a_blank_draft_changes_only_the_scenario` | 通过 |
| 7 非空白草稿 / 非草稿改场景 409、界面不显示选择器 | `test_update_scenario_on_a_draft_with_points_is_409_and_writes_nothing`、`test_update_scenario_on_a_non_draft_is_a_status_conflict`；选择器由 `isBlankDraft` 控制 | 通过（409 有测试；选择器不显示为代码走查，QA 3 中含点的草稿未单独截图） |
| 8 `resume_id` 无效沿用错误提示与重试 | `resume-editor.tsx` 的错误分支与「重试」「我的简历」未改动 | 未浏览器实测（沿用既有分支） |
| 9 抽屉四个功能可用、AI 仅在可用时出现 | QA 2（录入、选点、快照实测；导出 tab 可见未点击）；隔离后端 `llm_available=false`，抽屉里没有 AI 面板 | 通过（导出按钮点击、AI 可用时的面板未实测） |
| 10 `submitted`/`archived` 只读 | 编辑器只读分支未改动；后端 `PUT /source`、`PATCH` 的 409 既有测试通过 | 未浏览器实测（隔离数据里没有已投递快照） |
| 11 后端 pytest、前端 lint/tsc/build | 见「回归验证」 | 通过 |
| 12 浏览器实测验收 1、2、4、5、6、9、10 | QA 1–3 覆盖 1、2、4、5、6、9；10 未实测 | 部分覆盖 |

## 未覆盖的范围

- 验收 8（`resume_id` 无效）与验收 10（只读快照）没有浏览器实测：前者沿用未改动的错误分支，后者需要一份已投递快照，隔离数据里没有。
- 抽屉里的导出按钮点击、`llm_available=true` 时的 AI 面板没有实测。
- 抽屉切换入口与收起时地址栏 `tab` 的同步没有单独截图，只做了代码走查。
- 没有做性能测量，也没有做无障碍专项。
- 仓库里已提交的 `frontend/dist` 仍是旧构建产物（按前端目录规则不提交构建产物），`/workspace/resume` 的移除只在临时构建与开发服务器上验证。
- 阶段 5 的审查修复没有再跑浏览器实测。
- 浏览器实测依赖工作区里 `backend/app/database.py` 的未提交改动（把 `_load_all_data()` 移到 `_legacy_user_path` 定义之后）。该文件不在本任务范围内、没有提交；提交状态下的 `database.py` 若确实会在启动时因 `NameError` 吞掉档案加载，空白草稿会拿不到档案模块并退回「校招」场景，需要由该改动的作者确认后单独提交。

## 交付

变更说明：`/workspace` 主体改为简历编辑页，录入、手动选点、快照、导出与 AI 增强收进侧边抽屉；没有草稿时自动创建空白草稿；后端允许 `selection: []` 创建空白草稿，`PATCH` 新增 `scenario`（只有空白草稿可改）；删除独立编辑页 `/workspace/resume`，快照列表入口改指 `/workspace?resume_id=<id>`。

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | 已完成 | `.viberigor/specs/core-workspace/spec.md`、`resume-editor/spec.md`、`resume-snapshot/spec.md`；同步前按审查修复补齐了规格变更里缺的四处行为（抽屉面板状态保留、删除当前简历前确认、改场景后刷新列表、场景选项取模板），同步自检通过 |
| PR | 已创建 | [PR #29](https://github.com/SinanHammer/fluxcv/pull/29)（base `main`，head `feat/workspace-editor-first`）；描述按项目注册的通用 PR 模板填写 |
| 合并 | 已完成 | 用户明确同意后执行 `gh pr merge 29 --merge`：PR 状态 `MERGED`（2026-12-19T16:14:43Z），merge commit `d281db5`，`29eed8c` 已进入 `origin/main`（`git merge-base --is-ancestor 29eed8c origin/main` 输出 `merged`） |
| 发布 | 未做 | 本地开发环境，没有发布 |
| 发布后验证 | 未做 | |

本任务记下的范围外问题：`backend/app/database.py` 的未提交改动（见「未覆盖的范围」最后一条）。用户确认后已纳入本 PR（提交 `ba637f0`）并补回归测试 `backend/tests/test_database_startup.py`（旧代码 1 failed、修复后 1 passed）。
