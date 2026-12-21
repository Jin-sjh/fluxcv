# Proposal

## Why

工作区抽屉目前把「AI 增强」卡片和「录入 / 手动选点 / 快照 / 导出」四个标签平铺在一起，用户看不到自己的简历信息库现在有什么、缺什么、哪些内容待处理；同时档案（基本信息、教育、技能、荣誉、证书、求职意向、自我评价）在后端已有读写接口，前端却只在创建快照时读取默认场景，没有任何维护入口。整套功能的共同目标其实是积累并加工一份个人简历信息库（档案 + 点库），再用它产出简历快照。

功能区顶层设计为「AI 增强」和「简历信息库」两个部分。本次先构建「简历信息库」部分：让用户看到信息库（档案 + 点库）的现状、维护档案并把经历录入点库；「AI 增强」保留现有四个子功能；手动选点、快照、导出后续再迁入简历信息库。

## Classification

- **Type**: feature
- **Level**: L2（C2 前端 workspace 单一模块内的信息架构调整与新增档案编辑表单，不改后端；R2 不改接口契约与数据结构，复用既有已测试接口，可回滚）

## What Changes

- 工作区抽屉顶部改为两个一级标签：**「AI 增强」** 与 **「简历信息库」**，同一时间只显示一个，默认选中「简历信息库」；点击编辑页顶部「功能」按钮打开抽屉时显示简历信息库。抽屉标题保持「工作区功能」。
- 构建「简历信息库」部分，本次包含三个子入口：
  - **总览**（默认）：展示档案摘要（姓名/基本信息、教育、技能、荣誉、证书、求职意向、自我评价的已填情况）与点库摘要（项目数、经历点数、待确认 `draft`/`suggested`、可选用 `confirmed`/`locked`、已归档 `archived` 的数量，以及按项目列出的经历点数量）；有待确认点时提示数量，AI 可用时提供前往「AI 增强 → AI 草稿审阅」的入口，AI 不可用时不显示指向 AI 的入口；提供编辑档案、去录入的快捷入口；无档案或无点时显示对应空状态提示。
  - **档案**：新增档案编辑表单，可编辑基本信息（姓名、电话、邮箱）、教育经历（可增删多条：学校、专业、学位、时间、GPA、排名、主修课程）、技能、荣誉、证书与语言（可增删多条：名称、成绩/等级）、求职意向（意向岗位、意向城市）、自我评价、默认场景（不指定 / 校招 / 实习 / 社招）。保存调用既有 `POST /api/profile/{user_id}`，只提交档案可编辑的顶层字段（不发送 `experiences`），成功后提示并刷新总览；失败显示可读错误并保留已填内容。旧经历 `experiences` 不在表单中编辑，仅在总览显示数量并保留「录入」里的迁移入口。
  - **录入**：把现有录入面板（选择/新建项目、录入经历点写入点库、旧档案迁移）移入简历信息库，行为不变；操作成功后刷新点库，总览的项目数、点数与状态统计随之更新。
- 「AI 增强」部分保留现有四个子功能（JD 匹配选点、缺口追问补点、导入抽取、AI 草稿审阅）及其内部交互；仍以 `GET /api/config` 的 `llm_available` 为显示依据，无 Key 时不显示「AI 增强」标签或任何 AI 报错，「简历信息库」完整可用。JD 匹配带入推荐点仍切换到手动选点，未覆盖要求仍预填缺口追问。
- 手动选点、快照、导出本次不迁入简历信息库，仍以现有入口提供并保持原有行为，后续任务再迁入。
- `?tab=` 参数新增 `overview`、`profile`、`ai`；`entry` 打开简历信息库的录入；原有 `select`、`snapshot`、`export` 仍可直接打开对应面板。不带 `tab` 时抽屉保持收起；切换一级标签/子入口与收起抽屉时同步更新 `tab` 参数。
- 同步 `README.md`、`项目说明文档.md` 中关于工作区抽屉入口与 `?tab=` 的说明，并同步更新正式规格。

## Existing Behavior To Preserve

- 编辑页 `/workspace` 与 `?resume_id=<id>` 的打开规则、空白草稿自动创建、只读状态、源码与表单编辑、实时预览、保存与导出（依据：`.viberigor/specs/resume-editor/spec.md`、`frontend/src/app/workspace/resume-editor.tsx`）。
- 抽屉入口相互独立、`?tab=` 展开定位与同步、收起再展开保留面板状态、无 Key 时核心流程可用（依据：`.viberigor/specs/core-workspace/spec.md`、`frontend/src/app/workspace/page.tsx`）。
- 录入写入点库与旧档案迁移、手动选点只允许已确认/已锁定、用选点创建快照（默认标题、场景、校验与成功提示）、Markdown 与纯文本导出（依据：`.viberigor/specs/core-workspace/spec.md`、`resume-export/spec.md`、对应面板组件）。
- AI 增强各子功能的请求校验、结果展示、带入选点、缺口预填、预览保存、草稿编辑与确认及错误提示（依据：`.viberigor/specs/workspace-ai/spec.md`、`jd-match-panel.tsx`、`gap-fill-panel.tsx`、`import-panel.tsx`、`draft-review-panel.tsx`）。
- 简历管理页 `/resumes` 的列表与操作、编辑页「我的简历」入口及未保存确认（依据：`.viberigor/specs/resume-management/spec.md`、`frontend/src/app/resumes/page.tsx`）。
- 档案接口契约与容错：`GET /api/profile/{user_id}` 不存在时返回空档案；`POST` 只更新请求中出现的顶层字段、教育条目缺 `courses`/`ranking` 时按规则保留、`default_scenario` 非法值返回 422（依据：`.viberigor/specs/user-profile/spec.md`、`backend/app/modules/data_entry/profile_service.py`）。
- 简历快照冻结规则：新建快照使用当时的档案与点库内容；已有快照不因后续编辑档案或点库而自动改变（依据：`.viberigor/specs/resume-snapshot/spec.md`、`backend/app/modules/resume_snapshot/freeze.py`）。

## Acceptance Criteria

1. 抽屉顶部显示「AI 增强」与「简历信息库」两个一级标签，默认选中「简历信息库」；点击编辑页「功能」按钮打开抽屉时显示简历信息库的总览；直接打开 `/workspace?tab=overview|profile|entry|ai|select|snapshot|export` 能展开并定位到对应内容，原有 `entry|select|snapshot|export` 保持兼容；切换与收起抽屉时地址栏 `tab` 参数同步更新，不带 `tab` 时抽屉收起。
2. 简历信息库提供总览、档案、录入三个子入口；总览显示档案摘要（姓名或「未填写」，以及基本信息、教育、技能、荣誉、证书、求职意向、自我评价的已填情况）和点库摘要（项目数、经历点总数，待确认、可选用、已归档数量，以及每个项目的经历点数量）；无档案或无点时显示对应空状态提示。
3. 从档案入口或总览「编辑档案」打开档案编辑表单，可编辑基本信息、教育经历（可增删多条，含学校、专业、学位、时间、GPA、排名、主修课程）、技能、荣誉、证书与语言（可增删多条，含名称、成绩/等级）、求职意向（岗位、城市）、自我评价、默认场景。
4. 保存档案调用 `POST /api/profile/{user_id}`（请求体含 `user_id` 与可编辑顶层字段，不发送 `experiences`）：成功后显示提示并刷新总览摘要，重新读取档案与提交内容一致，`experiences` 保持不变；保存失败显示可读错误并保留已填内容。
5. 编辑档案保存后，新建的快照包含更新后的档案内容（如基本信息、教育、技能）；编辑前已存在的快照内容保持不变。
6. 录入入口展示现有录入面板：新建/选择项目、录入经历点写入点库（`confirmed`）、旧档案迁移；操作成功后刷新点库，总览的项目数、点数与状态统计随之更新。
7. AI 可用（`llm_available=true`）时，「AI 增强」标签显示且包含 JD 匹配选点、缺口追问补点、导入抽取、AI 草稿审阅四个子功能，行为与现状一致（含 JD 推荐点带入手动选点、未覆盖要求预填缺口追问、导入预览保存、草稿编辑确认）；总览的待确认提醒可跳转到「AI 增强 → AI 草稿审阅」。AI 不可用时，不显示「AI 增强」标签或任何 AI 报错，「简历信息库」完整可用，总览不显示指向 AI 的入口。
8. 手动选点、创建快照、导出仍可用且行为不变（手动选点只允许已确认/已锁定、快照默认标题/场景/校验、Markdown 与纯文本导出）；编辑页主区与「我的简历」入口行为不变。
9. 抽屉收起后再展开，当前一级标签、子入口、表单已填内容与 AI 结果仍保留。
10. 文档 `README.md`、`项目说明文档.md` 中关于工作区抽屉入口与 `?tab=` 的说明与新结构一致。
11. 前端 `cd frontend && npm run lint` 0 错误 0 警告、`cd frontend && npx tsc --noEmit` 0 错误、`cd frontend && npm run build` 通过（运行后按前端目录规则还原 `frontend/dist`）；后端 `cd backend && ./venv/Scripts/python -m pytest -q tests` 全部通过。
12. 在隔离数据副本上用浏览器实测验收条件 1–9。

## Capabilities

### New Capabilities

- `resume-library`: 工作区抽屉的「简历信息库」部分：档案 + 点库的信息库总览、档案编辑表单与录入入口，以及顶部「AI 增强 / 简历信息库」两部分切换下的 `?tab=` 键与无 Key 适配。

### Modified Capabilities

- `core-workspace`: 「工作区入口相互独立」「无 Key 时工作区可用」——抽屉顶部改为「AI 增强 / 简历信息库」两部分切换，录入归入简历信息库，`?tab=` 键扩展并兼容原有键；手动选点、快照创建与导出行为保持不变。
- `workspace-ai`: 「AI 增强入口按 Key 显示」——AI 增强由独立折叠卡片改为抽屉的「AI 增强」一级标签，保留四个子功能与显示规则，各子功能交互保持不变。

## Impact

- 前端：修改 `frontend/src/app/workspace/page.tsx`（抽屉顶部两部分切换、简历信息库子入口、`?tab=` 处理、总览数据加载）、`frontend/src/app/workspace/ai-panel.tsx`（适配为「AI 增强」标签内容）、`frontend/src/lib/api-client.ts`（补 `updateProfile`，`getProfile` 返回完整档案类型）、`frontend/src/types/index.ts`（补档案相关类型）；新增信息库总览与档案编辑组件；`point-entry.tsx` 挂载位置移入简历信息库，内部行为不变；手动选点、快照、导出与 AI 四个面板内部行为不变。
- 后端：无改动；复用既有 `GET/POST /api/profile/{user_id}`、点库列表与快照列表接口。
- 文档：`README.md`、`项目说明文档.md`；规格同步更新 `.viberigor/specs/`。
- 存量数据：无迁移；档案保存写入既有用户档案文件，已有简历快照保持冻结不变。

## 假设

- 抽屉标题保持「工作区功能」不变。
- `?tab=` 键为 `overview`、`profile`、`entry`、`ai`、`select`、`snapshot`、`export`；`entry`/`select`/`snapshot`/`export` 保持兼容；不带 `tab` 时抽屉收起。
- 档案表单不编辑旧经历 `experiences`；总览只显示其数量并保留录入里的迁移入口。
- 技能、荣誉、意向岗位、意向城市、主修课程以中英文逗号分隔输入并去空白去重；证书名称为空的行保存时忽略；GPA 留空按 `null` 保存；默认场景选「不指定」按 `null` 保存。
- 选中「AI 增强」一级标签后直接显示四个子功能按钮与当前子功能内容（不再保留独立折叠卡片外壳），子功能内部交互不变。
- 切换一级标签或子入口时未提交内容不保证保留（与现有标签切换一致）；收起抽屉再展开时保留当前状态（沿用现有规格）。
- 手动选点、快照、导出本次不迁入简历信息库，仍以现有入口与行为提供；后续任务再迁入。
- 不接入标签待归位、归档点恢复、点历史回滚；点确认仍通过 AI 草稿审阅完成。
