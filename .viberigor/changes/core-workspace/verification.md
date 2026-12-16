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

<`vr-spec-verify` 的汇总表、问题清单和结论。CRITICAL 写明如何修复；WARNING 写明已修复或留待用户确认的理由。检查不可用而改为手工检查时在这里注明。>

## 回归验证

失败项逐个对照测试基线，标明是新增还是历史遗留。

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | | | | |
| 单元 | | | | |
| 集成 | | | | |
| 兼容性回归 | | | | |
| 端到端 | | | | |
| 性能与安全 | | | | |
| 提交信息 | | | | |

没有运行的类别写明原因。

## 审查

| 意见 | 来源 | 处理 |
|---|---|---|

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

<没有验证到的行为、环境或数据，以及原因。>

## 交付

变更说明：<项目没有 CHANGELOG 时写在这里；有的话写“见 CHANGELOG”。>

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | | |
| PR | | |
| 合并 | | |
| 发布 | | |
| 发布后验证 | | |

本任务记下的范围外问题：<问题清单里的编号和当前状态；没有时写“无”。>
