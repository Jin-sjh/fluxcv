# 验证记录：核心工作区

任务起点提交：75f65c1

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | 回退模型与服务到 `75f65c1` 后运行 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_snapshot.py::test_model_create_accepts_missing_jd tests/test_resume_snapshot.py::test_create_without_jd_returns_201_with_empty_jd_fields tests/test_resume_snapshot.py::test_create_without_jd_or_title_uses_default_title`；恢复后同命令及 `tests/test_resume_snapshot.py` | 回退时 3 失败（缺 `jd` 的 ValidationError / 请求 422）；恢复后 3 通过，快照测试文件 100 通过 | 原提交的测试缺 `scenario` 导致 400，已在本任务内修正；新增测试覆盖“不带 JD 保存”与“不带 JD 且没给标题”两个场景。带 `jd` 的原有 422 等测试未改动（diff 只新增） |
| 1.2 | 仅把 `backend/app/modules/resume_snapshot/service.py` 回退到 `75f65c1`（保留模型改动），运行 `tests/test_resume_snapshot.py::test_model_create_accepts_missing_jd tests/test_resume_snapshot.py::test_create_without_jd_returns_201_with_empty_jd_fields` | 模型测试通过；接口测试失败：`AttributeError: 'NoneType' object has no attribute 'company'` | 证明类型放宽后测试走到服务层 |
| 1.3 | 恢复 `HEAD` 后运行上述 3 条测试及 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_snapshot.py` | 3 通过；快照测试文件 100 通过 | 带 `jd` 的创建、投递、同步、复制、删除等既有测试全部通过 |
| 1.4 | `grep -n "jd" backend/API.md`；`git diff -- backend/API.md` | 快照章节第 420 行说明 `text` 在提供 `jd` 时必填，第 425 行写明 `jd` 可省略且省略时三个字段为空字符串 | No test needed：只更新接口文档 |
| 1.5 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 828 通过、0 失败 | 改动前快照测试文件 97 + 新加 3 条；全量实际 828 通过。CP1 通过 |
| 2.1 | `cd frontend && npx tsc --noEmit`；`npm run lint` | tsc 退出码 0、0 个错误；lint 0 个错误，2 个既有警告（`chat/page.tsx`、`onboarding/page.tsx`），新增的 `types/index.ts` 无消息 | 按 `backend/app/models/point.py`、`resume_snapshot.py`、`resume_export.py` 手工对照新增类型；`ResumeCreateRequest.jd` 为可选 |
| 2.2 | `cd frontend && npx tsc --noEmit`；`npm run lint`；`grep -n "@router..." backend/app/routes/{point_library,resume_snapshot,resume_export}.py` 与 `grep -n "/api/points\|/api/resumes" frontend/src/lib/api-client.ts` | tsc 退出码 0、0 个错误；lint 0 个错误、2 个既有警告；URL 与路由逐一一致（点库前缀 `/api/points`，快照/导出前缀 `/api`） | 新增 10 个方法（项目/点/迁移、快照增删查列、导出），已有方法签名未改；`exportResumeSnapshot` 返回响应 `content` |
| 3.1 | `cd frontend && npx tsc --noEmit`；`npm run lint`；`cd frontend && npm run build`（之后还原并清理 `frontend/dist`） | tsc 退出码 0、0 个错误；lint 0 个错误、2 个既有警告，新文件 `workspace/page.tsx` 无消息；build 退出码 0，静态导出含 `/workspace` 路由 | 新页面 `frontend/src/app/workspace/page.tsx`，四个标签入口（`?tab=entry/select/snapshot/export`），各入口为空状态、无 AI 入口；未做真实浏览器访问，由静态构建产物确认路由生成 |
| 3.2 | `cd frontend && npx tsc --noEmit`；`npm run lint`；核对 `point-entry.tsx` 的请求体（`createProject` 全部字段、`createPoint` 的 `project_id`/`line`/`tags`/`metric`/`status: "confirmed"`）与 `backend/app/models/point.py` | tsc 退出码 0、0 个错误；lint 0 个错误、2 个既有警告，改动文件无消息 | 录入入口先建/选项目再提交点；失败保留输入并显示 `APIError.message`（含项目 404）；不写旧档案。实际写入点库的验证留到 4.1 演示数据副本上执行 |
| 3.3 | `cd frontend && npx tsc --noEmit`；`npm run lint`；`grep -n "migratePoints\|useEffect\|handleMigrate" workspace/{point-entry.tsx,page.tsx}` | tsc 退出码 0、0 个错误；lint 0 个错误、2 个既有警告；`migratePoints` 只在 `handleMigrate` 内，`point-entry.tsx` 无 `useEffect` | 按钮文案“迁移旧档案”，成功后显示 `projects_created`/`points_created`/`skipped_experiences` 并刷新点库；挂载时只有项目/点列表 GET，无迁移请求。真实网络记录留到 4.1 |
| 3.4 | `cd frontend && npx tsc --noEmit`；`npm run lint`；核对 `point-selector.tsx` 的可选状态集合与 `page.tsx` 的 `validSelectedIds` | tsc 退出码 0、0 个错误；lint 0 个错误、2 个既有警告 | 按项目分组展示点；`isSelectablePoint` 只允许 `confirmed`/`locked`，其他状态复选框 `disabled`；选择结果只保存点 id（不含 JD），由 `page.tsx` 传入快照入口。不填 JD 提交选择的实际验证在 3.5/4.1 |
| 3.5 | `cd frontend && npx tsc --noEmit`；`npm run lint`；核对 `snapshot-panel.tsx` 请求体（`title`/`scenario`/`selection`，无 `jd`）与 `backend/app/models/resume_snapshot.py`；核对默认标题生成（本地日期 + 当天快照数 + 1） | tsc 退出码 0、0 个错误；lint 0 个错误、2 个既有警告 | 新增 `workspace/snapshot-panel.tsx` 与 `page.tsx` 快照列表加载；创建请求不带 `jd`、带选定 `scenario`；标题留空用 `YYYY-MM-DD #N`，可修改；支持列表、查看详情（`getResumeSnapshot`）、确认后删除并刷新。真实 201 响应与标题结果在 4.1 副本上验证 |
| 3.6 | `cd frontend && npx tsc --noEmit`；`npm run lint`；核对 `export-panel.tsx` 的格式映射与 `api-client.exportResumeSnapshot` 返回值 | tsc 退出码 0、0 个错误；lint 0 个错误、2 个既有警告 | 新增 `workspace/export-panel.tsx` 并接入导出入口；`markup`→`.md`、`text`→`.txt`，Blob 内容直接使用接口返回的 `content`；只提供这两种格式，无 PDF/Word 入口。实际下载文件与响应逐字对比在 4.1 副本上验证 |
| 3.7 | `cd frontend && npx tsc --noEmit`；`npm run lint`；`cd frontend && npm run build`（之后还原并清理 `frontend/dist`）；`grep -rni "AI\|LLM\|JD 匹配\|智能" frontend/src/app/workspace` | tsc 退出码 0、0 个错误；lint 退出码 0、0 个错误、2 个既有警告（`chat/page.tsx`、`onboarding/page.tsx`），改动文件无消息；build 退出码 0，生成 `/workspace` 静态路由；grep 仅命中 `detail`/`main`/`wait` 等无关子串，无 AI 入口 | CP2 通过。已还原并清理 `frontend/dist`；`sh tools/check-commit-msg.sh --range 75f65c1..HEAD` 无错误输出 |
| 4.1 | 副本 `backend/.cache/core-workspace-e2e-data`（`DATA_DIR` 指向副本、未设 `FLUXCV_API_KEY`）启动后端 8010；`NEXT_PUBLIC_API_URL=http://localhost:8010 npx next dev -p 3100` 启动前端；无头 Chrome（CDP）完成：四个入口直接打开 → 录入 → 手动选点 → 创建快照（无 JD）→ 导出 Markdown 与纯文本 | 全部通过；每一步的界面文案、请求体、状态码、快照/导出内容与文件扩展名见下方“QA” | 副本位于 git 忽略的 `.cache`；`next dev` 因 `distDir: dist` 写入的 `frontend/dist` 已在停服后还原并清理，见 4.2 |
| 4.2 | `git status --short -- backend/data frontend/dist`；`git diff --stat -- backend/data frontend/dist`；对比试跑前后副本与真实 `backend/data` 演示 JSON 的 sha256 | 两条 git 命令均无输出；副本顶层 6 个演示 JSON 试跑前后哈希一致；真实 `backend/data` 未被用作 `DATA_DIR`，仅原有 6 个 JSON、无 `point_library/` 或 `resumes/` 新增 | `next dev` 写入的 `frontend/dist` 已用 `git restore --source=HEAD --staged --worktree -- frontend/dist && git clean -fd -- frontend/dist` 还原清理；本次没有提交 `backend/data` 或 `frontend/dist` 改动 |
| 4.3 | 逐条对照 `proposal.md` 验收条件 1–10，引用上述 1.x–4.x 任务验证、`QA` 试跑记录与下方“验收条件”表 | 10 条均有对应证据，见“验收条件”表 | 未改动代码；CP3 通过 |

## 规格一致性

检查时间：2026-12-16　轮次：第 1 轮
改动范围：75f65c1..5fde267，共 19 个文件
检查方式：按规格一致性检查逐条对照（只读阅读与搜索，未运行测试）

### 对照汇总

| 承诺来源 | 行数 | 符合 | 有问题 | 不适用 | 未核实 |
|---|---|---|---|---|---|
| 任务 | 17 | 17 | 0 | 0 | 0 |
| 需求（新增、修改） | 8 | 8 | 0 | 0 | 0 |
| 需求（删除） | 0 | 0 | 0 | 不适用：本变更无删除类需求 | 0 |
| 需求（改名） | 0 | 0 | 0 | 不适用：本变更无改名类需求 | 0 |
| 场景 | 16 | 13 | 3 | 0 | 0 |
| 设计决定 | 10 | 9 | 1 | 0 | 0 |
| 规格外行为 | — | — | 1 | — | — |

### CRITICAL

无

### WARNING

- **W1** 前端场景缺仓库内自动化断言：场景“项目不存在”“无 JD 创建快照（当天已有 2 份 → #3）”“删除快照”没有测试脚本或已有测试按场景条件和结果断言
  - 位置：`frontend/src/app/workspace/point-entry.tsx:128-143`、`frontend/src/app/workspace/snapshot-panel.tsx:52-58`、`frontend/src/app/workspace/snapshot-panel.tsx:151-168`；`frontend/src` 下无测试文件、`frontend/package.json` 无测试脚本；后端只有点创建 404（`backend/tests/test_point_api.py:85`）和快照删除接口测试，前端界面分支未被自动化测试覆盖（4.1 的副本 E2E 为手工脚本，仅覆盖创建 #1、未覆盖删除与项目 404 提示）
  - 归因：设计 → 阶段 2（项目基线无前端测试框架，design 检查点只安排类型检查、lint 与副本 E2E）
  - 修法：在 `tasks.md` 末尾追加一个端到端补测任务，把上述 3 个场景的手工/自动化断言步骤与结果记入 `verification.md`；若要在仓库内长期自动化，需先引入前端测试设施（超出本变更范围，需用户决定）
  - 处理：留待用户确认
- **W2** 设计决定 10 的“投递界面要让用户填写”没有对应实现，也不在提案、规格或任务范围内
  - 位置：`frontend/src/app/workspace/snapshot-panel.tsx:1-421` 无投递（submit）入口与调用；`proposal.md:30` 明确投递等规则不变，`tasks.md` 与 `specs/core-workspace/spec.md` 均无投递界面要求
  - 归因：设计 → 阶段 2（该句为边界说明，但写成“投递界面要让用户填写”容易被读作本变更的实现承诺）
  - 修法：把 `design.md` 决策 10 改为“投递不在本变更范围；后续若提供投递界面，需让用户补 `company`、`position`；现有投递与 PATCH 规则未改”，或由用户确认本变更需要追加投递界面任务
  - 处理：留待用户确认
- **W3** 工作区存在规格变更未记录的界面行为：快照“简历场景”下拉默认 `campus_recruit` 并随创建请求提交；录入表单额外收集标签、量化结果与项目类型/组织/角色/时间
  - 位置：`frontend/src/app/workspace/snapshot-panel.tsx:27-31,97,121-125,214-233`；`frontend/src/app/workspace/point-entry.tsx:34-41,54-60,128-134,409-433`；`specs/core-workspace/spec.md` 的“录入写入点库”与“快照创建与管理”只写了描述、标题与所选点，未写场景选择与这些可选字段
  - 归因：规格 → 阶段 3（实现使用了已有的可选字段与 `scenario` 请求字段，行为本身不违反需求）
  - 修法：在 `specs/core-workspace/spec.md` 的“录入写入点库”“快照创建与管理”中补充可选字段与默认场景 `campus_recruit`、场景可修改的说明；若不需要在规格中约定，由用户确认接受为界面细节
  - 处理：留待用户确认

### SUGGESTION

- **S1** 规格写“序号为该用户当天已创建快照数加一”，实现按当前快照列表里当天 `created_at` 的条数计算（`frontend/src/app/workspace/snapshot-panel.tsx:52-58`），当天删除快照后序号可能回退重复；任务 3.5 写的是“当天已有快照数加一”，与实现一致。可将规格措辞改为“当天现有快照数加一”，避免删除后行为的歧义。

### 未核实

无

### 结论

没有 CRITICAL，3 个 WARNING，1 个 SUGGESTION。本检查未运行测试，验收证据见本文件后续各节。

## 回归验证

失败项逐个对照测试基线，标明是新增还是历史遗留。

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint` | tsc 退出码 0、0 个错误；lint 退出码 0、0 个错误、2 个警告（`chat/page.tsx:100`、`onboarding/page.tsx:229`），改动文件无消息 | 无 | 2 个既有 lint 警告（基线已列前端 lint 为已知失败类别，所在文件不在本次改动范围） |
| 单元 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 828 passed（41.98s） | 无 | 无 |
| 集成 | 同上级 `pytest`（含 `test_resume_snapshot.py`、`test_resume_export.py`、`test_point_api.py`、`test_point_migration.py` 等接口测试） | 828 passed | 无 | 无 |
| 兼容性回归 | `pytest` 中快照投递、复制、同步、删除、导出与点库测试；`cd frontend && npm run build`（之后还原并清理 `frontend/dist`） | 全部通过；build 退出码 0，生成 10 个静态页含 `/workspace`；`git status --short -- backend/data frontend/dist` 清理后无输出 | 无 | 无 |
| 端到端 | 任务 4.1 演示数据副本无头 Chrome（CDP）端到端试跑 | 通过，见下方“QA” | 无 | 无 |
| 性能与安全 | 核对 `git diff --name-only 75f65c1..HEAD`、依赖与配置：未新增依赖、未改鉴权与 `PUBLIC_REQUESTS`，无 `.env`/密钥进入 diff；无新增性能目标 | 无新增依赖或密钥；点库/快照/导出接口沿用 `AdminTokenGate`；无性能回归证据 | 无 | 基线记录的 5 个前端依赖漏洞（本次未改依赖，仍是历史遗留） |
| 提交信息 | `sh tools/check-commit-msg.sh --range 75f65c1..HEAD` | 退出码 0，无错误输出 | 无 | 无 |

没有运行的类别写明原因。

- CI：项目没有配置 CI，不适用。
- Git hook：本克隆未配置 `core.hooksPath`（未修改 git 配置），已运行等效的提交信息检查命令并记录在上表。

## 审查

审查范围 `75f65c1..5fde267`，审查者为全新上下文的子 agent（只读，未建 worktree）。

| 意见 | 来源 | 处理 |
|---|---|---|
| WARNING [存量] `frontend/src/lib/api-client.ts:59`、`frontend/src/app/workspace/errors.ts:4`：FastAPI 422 的 `detail` 数组传给 `new APIError` 后可能显示异常或导致渲染异常，建议复核错误处理 | 子 agent 第 1 轮 #1 | 部分成立，按范围外记 `I-016`：Node 实测 `new Error([{msg:"bad"}]).message` 为字符串 `[object Object]`，不会触发 React 渲染异常；但 422 校验提示显示成 `[object Object]` 属实，根因在未改动的既有 `toAPIError`，不影响本任务验收，本任务不修 |
| SUGGESTION [引入] `backend/app/models/resume_snapshot.py:86`：显式传入 `"jd": null` 也会返回 201，规格只写了省略 `jd` | 子 agent 第 1 轮 #2 | 不处理：`Optional` 字段接受 `null` 等效于省略，不影响验收和现有调用；如需收紧另立任务 |
| SUGGESTION [引入] `backend/tests/test_resume_snapshot.py:1016-1046`：验收 8 要求新增无 JD 与带 JD 规则不变测试，实际只加 3 条无 JD，带 JD 沿用既有测试 | 子 agent 第 1 轮 #3 | 不处理：任务 1.1 明确要求带 `jd` 的既有 422 测试保持不变，`test_model_create_rejects_invalid` 等已覆盖（验收表第 6、8 条） |
| SUGGESTION [引入] `frontend/src/app/workspace/page.tsx:43-49`：自动生成的 `user_id` 未写入旧 `USERS_KEY`，旧用户列表看不到 | 子 agent 第 1 轮 #4 | 不处理：工作区不读写旧用户列表，当前用户存 `fluxcv_current_user` 即可；共享旧用户列表不在本变更范围 |
| SUGGESTION [引入] `frontend/src/app/workspace/point-selector.tsx:96-98,159-161`：缺少匹配项目的孤立点被跳过，仅全部孤立时显示提示 | 子 agent 第 1 轮 #5 | 不处理：正常点库的点都关联项目，孤立数据不是本变更产生的场景 |
| SUGGESTION [引入] `frontend/src/app/workspace/snapshot-panel.tsx:136-149`：快照详情请求无竞态取消，快速点击时旧响应可能覆盖新详情 | 子 agent 第 1 轮 #6 | 不处理：轻微交互时序问题，不影响验收；后续可加请求序号或取消 |
| SUGGESTION [引入] `frontend/src/app/workspace/export-panel.tsx:26-29`：下载文件名清理未处理控制字符与 Windows 保留名 | 子 agent 第 1 轮 #7 | 不处理：验收只要求 `.md`/`.txt` 扩展名与内容一致；如需加固另立任务 |
| SUGGESTION [引入] `frontend/src/app/workspace/page.tsx`、`frontend/src/app/page.tsx:120-456`：首页/导航没有到 `/workspace` 的链接；提案与设计未规定入口位置 | 子 agent 第 1 轮 #8 | 不处理：验收只要求四个入口可直接打开，未要求首页导航；可后续补充 |
| SUGGESTION [引入] `tasks.md:52-60`、`frontend/src/app/workspace/errors.ts:1-8`：任务 3.2 的 Files 只写录入组件，实际新增共享 `errors.ts`；任务 3.3 的 Files 描述不够具体 | 子 agent 第 1 轮 #9 | 不处理：仅任务文档措辞，实现与验证记录一致，留本表备查 |
| SUGGESTION [引入] `verification.md:154-170`：“未覆盖的范围”和“交付”仍是模板占位 | 子 agent 第 1 轮 #10 | 已处理：阶段 5 收尾已补全“未覆盖的范围”“交付”与范围外问题记录 |

子 agent 第 1 轮门禁提示：CRITICAL 0、WARNING 1、SUGGESTION 9。所有意见已对照代码核实，本轮没有代码修复。

## QA

### 任务 4.1 演示数据副本端到端试跑（2026-12-16）

环境与副本：

- 副本：`backend/.cache/core-workspace-e2e-data`（由 `backend/data` 复制，git 忽略；真实 `backend/data` 未被用作 `DATA_DIR`）。
- 后端：`DATA_DIR` 指向副本，`FLUXCV_ADMIN_TOKEN` 为本地测试值，未设置 `FLUXCV_API_KEY`；`GET /api/config` 返回 `has_api_key: false`。
- 前端：`NEXT_PUBLIC_API_URL=http://localhost:8010 npx next dev -p 3100`，浏览器为无头 Chrome（CDP 真实鼠标事件操作界面），当前用户为 `user_demo_001`。
- 结果文件与脚本仅保存在 git 忽略的 `backend/.cache/` 下。

实测路径与结果：

1. **入口直接打开（无数据时）**：直接访问 `?tab=export`、`?tab=select`、`?tab=snapshot`，URL 未被重定向，激活标签分别为“导出”“手动选点”“快照”，空状态分别为“还没有可导出的快照。”“点库里还没有可选择的点。”“当前还没有选择任何点。”；“录入”入口直接显示项目与经历点表单。四个入口均不要求先完成其他步骤。
2. **挂载不自动迁移**：打开工作区产生的 `/api/` 请求只有 `projects`、`points`、`resumes` 的 GET（及 CORS 预检 OPTIONS），没有 `/migrate`，状态均 200。
3. **录入写点库**：在“录入”表单创建项目“核心工作区试跑项目”（类型 `project`，组织“演示数据副本”，角色“前端开发”，时间“2026.10-2026.12”），再通过表单提交两条经历点：
   - “主导核心工作区录入流程，把经历写入点库”，指标“表单提交成功率 100%”，`status: confirmed`、`source: human`；
   - “编写核心工作区手动选点与快照导出流程”，标签 `TypeScript`，指标“覆盖 4 个入口”，`status: confirmed`、`source: human`。
   界面分别提示“已创建项目“核心工作区试跑项目””与“已保存到点库：…”，点库计数更新为 2。真实点库文件只在副本下新增 `point_library/user_demo_001.json`。
4. **草稿不可选 + 手动选点**：为验证规格里的不可选状态，额外用副本后端接口新增一条 `status: draft` 的点“测试用草稿点（不应被选中）”（界面外测试夹具）。重新打开“手动选点”后，两条 `confirmed` 点复选框可用，草稿点复选框 `disabled` 且标注“仅已确认或已锁定的点可选”；只勾选第一条后显示“已选 1 个点”。
5. **无 JD 创建快照**：进入“快照”入口，界面显示“当前选择：1 个点（1 个项目）”，只列出已勾选的那条点，没有 JD 输入框；标题留空，占位为 `2026-12-16 #1`，场景默认“校招”。点击“创建快照”后，浏览器实际发出的请求体为：
   ```json
   {"title":"2026-12-16 #1","scenario":"campus_recruit","selection":[{"project_id":"212aed79-5cb1-40dc-b814-af66406e9fb1","point_ids":["e93e2b87-b5ad-47bf-aafc-de5ccfbee803"]}]}
   ```
   无 `jd` 字段，响应 201；界面提示“已创建快照“2026-12-16 #1”（草稿）”，列表显示“无 JD / 岗位”。读取 `GET /api/resumes/user_demo_001/{id}`：`status: draft`，`jd.company`/`jd.position`/`jd.text` 均为空串；“查看”详情中仅出现已选点，未选点与草稿点均未出现，岗位显示“未填写”。
6. **导出 Markdown 与纯文本**：导出入口只提供“导出 Markdown (.md)”与“导出 纯文本 (.txt)”，无 PDF/Word 入口。依次点击后浏览器发出 `GET .../export?format=markup` 与 `GET .../export?format=text`（均 200）；在浏览器内拦截 `URL.createObjectURL`/锚点点击记录到实际传给下载的 Blob：
   - 文件名 `2026-12-16 #1.md`，MIME `text/markdown;charset=utf-8`，内容与 `format=markup` 接口响应的 `content` 逐字相等（392 字符 / 670 字节）；
   - 文件名 `2026-12-16 #1.txt`，MIME `text/plain;charset=utf-8`，内容与 `format=text` 接口响应的 `content` 逐字相等（323 字符 / 613 字节）。
   两份导出均只含已选点，不含未选点与草稿点；Markdown 无 `target:` 行、纯文本无“目标岗位：”行。
7. **无 Key / 无 AI 入口 / 无报错**：整个流程中主区域文字与按钮无 `AI`/`LLM`/“智能”，未调用任何 LLM 相关接口，所有 API 请求状态为 2xx，浏览器控制台与页面异常均为 0。
8. **旧档案不被修改**：副本顶层 6 个演示 JSON 在试跑前后 sha256 完全一致（`diff` 为空）；真实 `backend/data/` 未新增文件。

## 验收条件

对应 `proposal.md` 的验收条件，逐条给出证据。

| 验收条件 | 证据（测试名、命令输出或可观察结果） | 结论 |
|---|---|---|
| 1. 未配置任何 Key、未填写任何 JD 时，录入 → 手动选点 → 创建快照 → 导出 Markdown 与纯文本可以完整走通（在演示数据副本上验证） | 任务 4.1 `QA`：副本后端 `GET /api/config` 返回 `has_api_key: false`，全程未设置 `FLUXCV_API_KEY`；无头 Chrome 走通录入 2 个点 → 手动选点 1 个点 → 无 JD 创建快照 `2026-12-16 #1` → 导出 Markdown 与纯文本，所有 API 请求 2xx、控制台异常 0 | 通过 |
| 2. 工作区的每个功能都能直接进入，不要求先完成其他步骤 | 任务 4.1 `QA` 第 1 条：直接访问 `?tab=export`、`?tab=select`、`?tab=snapshot`，URL 未重定向，标签与空状态正确；`?tab=entry` 直接显示表单。任务 3.1 构建生成 `/workspace` 静态路由 | 通过 |
| 3. 录入的经历写入点库，点的状态与点库规格一致；旧档案结构不被修改 | 任务 4.1 `QA` 第 3、8 条：UI 提交的 2 个点均为 `status: confirmed`、`source: human`，写入副本 `point_library/user_demo_001.json`；副本顶层 6 个演示 JSON 试跑前后 sha256 一致；任务 4.2 `git status`/`git diff` 对 `backend/data` 无输出 | 通过 |
| 4. 手动选点的结果原样冻结进快照；未勾选的点不出现在导出结果中 | 任务 4.1 `QA` 第 4–6 条：仅勾选 1 个 `confirmed` 点，草稿点复选框 `disabled`；创建请求的 `selection` 只含该点；快照详情 `frozenPointIds` 仅该点 id，未选 confirmed 点与 draft 点均未出现在详情和两份导出中；导出仅含选中点内容 | 通过 |
| 5. Markdown 与纯文本分别调用对应的 `format`，下载文件的扩展名分别为 `.md` 和 `.txt`，内容与接口返回一致 | 任务 4.1 `QA` 第 6 条：网络记录为 `?format=markup` 与 `?format=text`（均 200）；拦截下载得到 `2026-12-16 #1.md`（670 字节）与 `2026-12-16 #1.txt`（613 字节）；两份 Blob 内容分别与接口响应的 `content` 逐字相等 | 通过 |
| 6. 快照请求不带 `jd` 时返回 201，`jd.company`、`jd.position`、`jd.text` 为空；带 `jd` 时，原有的 422 规则不变 | 测试 `test_model_create_accepts_missing_jd`、`test_create_without_jd_returns_201_with_empty_jd_fields`、`test_create_without_jd_or_title_uses_default_title` 通过（任务 1.1、1.3、1.5，全量 828 通过）；带 `jd` 的原有校验测试 `test_model_create_rejects_invalid`、`test_model_create_limits_are_inclusive` 等未改动且通过；任务 4.1 `QA` 第 5 条实测无 `jd` 请求 201、读取快照三个 `jd` 字段均为空串 | 通过 |
| 7. 工作区在没有 Key 时正常工作，不显示 AI 入口，也不报错 | 任务 4.1 `QA` 第 7 条：`/api/config` `has_api_key: false` 下全流程成功；主区域文字与按钮无 `AI`/`LLM`/“智能”，未调用 LLM 相关接口，所有 API 请求 2xx，控制台与页面异常 0；任务 3.7 对 `frontend/src/app/workspace` 的 grep 无 AI 入口 | 通过 |
| 8. 后端测试全部通过，并新增“无 JD 创建快照”和“带 JD 规则不变”的测试；执行时以实际基线为准 | 任务 1.1 新增 3 条无 JD 测试并在旧实现上失败、新实现通过，同时确认带 `jd` 的原有 422 等测试未改动；任务 1.3、1.5 `cd backend && ./venv/Scripts/python -m pytest -q tests`：828 通过、0 失败（快照测试文件 100 通过，原 97 + 新增 3） | 通过 |
| 9. 前端 `tsc --noEmit` 为 0 个错误；`npm run lint` 对改动文件无新消息 | 任务 3.7：`cd frontend && npx tsc --noEmit` 退出码 0、0 错误；`npm run lint` 退出码 0、0 错误，仅 2 个既有警告（`chat/page.tsx`、`onboarding/page.tsx`），改动文件无消息 | 通过 |
| 10. 在演示数据副本上完成一次端到端试跑，并在 `verification.md` 中记录 | 任务 4.1 的 `QA` 记录（副本 `backend/.cache/core-workspace-e2e-data`、无 Key 环境、无头 Chrome/CDP 路径、入口/录入/选点/快照/导出实测结果）及任务 4.1 验证行 | 通过 |

## 未覆盖的范围

- 未做专门的读屏/键盘无障碍审查；浏览器试跑为无头 Chrome（CDP）按界面操作，未做跨浏览器与真实设备/视觉像素对比。
- 前端没有自动化测试框架（`package.json` 无 test 脚本），前端场景靠规格一致性检查与 4.1 端到端记录覆盖；`规格一致性` W1 列出的三个前端场景（项目不存在、当天第 3 份快照序号、删除快照）没有仓库内自动化断言。
- 端到端只在 `backend/data` 的副本上、本地 `next dev` 环境验证，未验证生产静态托管与真实部署。
- 真实 `backend/data` 的旧档案/点库未做写入测试（按要求只读验证副本），仅以副本 sha256 与 `git status` 证明未修改。
- `规格一致性` W2（投递界面）与 W3（场景选择默认值、录入附加字段）是否补规格/设计待用户确认，相关行为未纳入自动化验证。
- 本地未启用 git hooksPath，且项目无 CI 流水线；提交信息用等效脚本检查。
- 性能没有新增目标，未做基准测试；安全仅做 diff 与配置核对，未做渗透或依赖扫描（既有 5 个前端依赖漏洞为基线遗留）。

## 交付

变更说明（项目没有 CHANGELOG，写在这里）：

- 后端：`POST /api/resumes/{user_id}` 允许省略 `jd`；省略时快照的 `jd.company`、`jd.position`、`jd.text` 均为空字符串，未给标题时仍为“未命名简历”。提供 `jd` 时原有校验与行为不变。
- 前端：新增 `/workspace` 核心工作区，提供四个互不依赖的入口：录入（写入点库，可手动触发旧档案迁移）、手动选点（仅 `confirmed`/`locked` 可选，不要求 JD）、快照（无 JD 创建、列表、查看、删除；未填标题生成 `YYYY-MM-DD #N`）、导出（Markdown `.md` 与纯文本 `.txt`，内容与接口 `content` 一致）。无需配置 AI Key，不显示 AI 入口。
- 升级注意：旧 `/onboarding`、`/resume`、`/chat` 页面与旧档案格式不变；点库与导出接口不变；无需数据迁移；调用快照创建接口的旧客户端继续携带 `jd` 不受影响。

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | 已完成 | `.viberigor/specs/core-workspace/spec.md` 新建（Purpose 已按用户确认补齐）；`.viberigor/specs/resume-snapshot/spec.md` 合并“保存简历” |
| PR | 已合并 | https://github.com/SinanHammer/fluxcv/pull/18（作者 Jin-sjh，Merge commit，分支 `feat/core-workspace` 保留） |
| 合并 | 已合并 | `33656ec`；`git merge-base --is-ancestor 65eb1b3 origin/main` 输出 `merged`；本地 `main` 已快进到 `33656ec` |
| 发布 | 未发布 | 本变更未要求发布 |
| 发布后验证 | 未执行 | 未发布 |

本任务记下的范围外问题：`I-016`（前端 422 校验错误显示 `[object Object]`，状态：已提交 #19，https://github.com/SinanHammer/fluxcv/issues/19）。
