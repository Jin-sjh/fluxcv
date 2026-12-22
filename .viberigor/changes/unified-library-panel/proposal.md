# Proposal

## Why

工作区抽屉里的「简历信息库」目前是 4 个互斥 tab（总览/档案/录入/手动选点）：改档案、录点、查看已有的点、勾选选点必须来回切 tab，切一次丢一次上下文；总览只能看统计，任何操作都要跳走。且录完的点在普通入口里没有任何修改途径（编辑/状态/归档/回滚只在 AI 草稿审阅里露出，项目建错名称整个 UI 都改不了），后端接口全部现成、前端没门。用户反馈"太割裂、不流畅"，希望用折叠展开在一个可滚动面板里完成"看档案→改档案→录点→修点→勾选→去快照"的整条链。

## Classification

- **Type**: feature
- **Level**: L2（C2：改动集中在前端 workspace 一个模块的界面结构与组件，全部复用现成后端接口，无接口/数据结构/鉴权变化；R2：纯前端交互重排，可整体回退。参照执行段 40 同类前端信息架构调整定 L2）

## What Changes

1. 抽屉内「总览」「档案」「录入」「手动选点」四个互斥 tab 合并为一个可滚动折叠面板：顶部摘要条 → 档案区（折叠=摘要，展开=现有档案表单）→ 项目点库区（一项目一卡）→ 底部"已选 N 个点 → 去创建快照"粘性操作条。「快照」「导出」「AI 增强」入口保持现状。
2. 项目卡展开后是该项目的点列表：每条点可直接勾选选用（仅 confirmed/locked 可勾）、就地编辑（描述/标签/量化，PATCH + `expected_version`）、加新点（默认 confirmed）、状态操作（确认、锁定/解锁、归档/恢复，按后端状态机可用项显示）；卡顶提供「+ 添加点」。面板顶部「+ 新建项目」保留。
3. 每条点提供版本历史查看与回滚（`GET .../history`、`POST .../rollback`，后端现成）。
4. 归档区：折叠子区显示已归档点，仅此处提供"彻底删除"（二次确认，连同历史删除）；未归档点不提供硬删。
5. 项目编辑（PATCH projects）；项目删除仅在项目已无点时可用，有点时置灰并提示先归档/删除全部点（后端非空 409）。
6. `?tab=overview|profile|entry|select` 四键保留，语义改为打开整合面板并展开对应区段（档案区/项目点库区）；`ai|snapshot|export` 不变；不带或未知键收起。地址栏同步行为不变。
7. 后端零改动；正式规格 `core-workspace`、`resume-library`、`workspace-ai` 随之修订（阶段 3 出 delta）。

## Existing Behavior To Preserve

- 仅 `confirmed`/`locked` 的点可勾选；点被归档/移走后自动掉出已选集合（`point-selector.tsx:9`、`page.tsx:327-331`）。
- 抽屉收起再展开时面板内容保留（录入未提交内容、档案表单已填内容、AI 结果、快照详情），切入口时未提交内容不保证保留（`core-workspace` spec:9、`resume-library` spec:28）。
- `?tab=` 七键集合、双向同步、收起删参（`resume-library` spec:28）。
- AI 不可用（`llm_available=false`）时不显示「AI 增强」与任何 AI 入口/报错；`?tab=ai` 落信息库且不改写地址栏（`core-workspace` spec:80、`resume-library` spec:42-44）。
- 摘要条保留"待确认数"，AI 可用时保留跳转「AI 增强 → AI 草稿审阅」入口，不可用时无 AI 入口（`resume-library` spec:65-71）。
- JD 匹配"带入"仍重新拉取点库、只合并仍为 confirmed/locked 的推荐点到已选集合、排除数提示（`workspace-ai` spec:82-94，仅落点从"切到手动选点 tab"改为"展开整合面板选点区"）。
- 手动新建点默认 `confirmed`、来源 `human`（`experience-point-library` spec）；AI 新建仍固定 `suggested`。
- 档案保存语义整体不变（`POST /api/profile`、只发编辑字段、成功后重读刷新，`resume-library` spec:78）。
- 快照、导出、编辑器主体、`/resumes` 管理页、管理令牌/会话门全部不动。

## Acceptance Criteria

1. 打开抽屉「简历信息库」部分为单一可滚动面板，无四个子 tab 互斥切换；含摘要条、档案区、项目点库区、底部已选粘性条；快照/导出/AI 入口行为与改版前一致。
2. `/workspace?tab=profile`（或 entry、select、overview）打开抽屉并自动展开对应区段；`?tab=ai|snapshot|export`、不带参、未知参的行为与改版前逐键一致；切换/收起时地址栏 `tab` 同步。
3. 档案区折叠态显示姓名与填写概况摘要；展开即现有档案表单，保存、禁用、重读、快照含新档案等既有验收（`resume-library`「档案编辑与保存」）全部复验通过。
4. 展开任一项目卡能看到其全部点（含标签、量化、状态徽标）；多项目可同时展开；勾选状态实时计入底部"已选 N 个点"。
5. 点就地编辑（描述/标签/量化）保存后列表即时反映新内容并产生新版本；草稿/建议点可一键确认；confirmed 可锁定、locked 可解锁、未归档可归档、archived 可恢复；非法组合的按钮不出现（对照后端状态机）。
6. 点被归档后其勾选自动从已选集合移除；恢复后可再勾选；locked 点在 AI 侧仍受保护（后端 409 行为不变）。
7. 版本历史可查看每次修改的内容/修改者/时间；回滚后点内容为该版本且版本号 +1、历史新增一条回滚记录。
8. 归档区只列已归档点，提供"恢复"与"彻底删除"（二次确认，删除后点与历史消失）；未归档点的任何入口都不出现"彻底删除"。
9. 项目可编辑（名称/组织/角色/时间/类型）并即时反映到卡片；删除按钮仅空项目可用；非空置灰并提示；删除空项目成功。
10. AI 可用时，摘要条待确认数旁「去确认」进入 AI 草稿审阅；JD 匹配点「带入」后展开整合面板、推荐点已勾选、不可用点排除并提示数量。
11. 抽屉收起再展开：区段展开状态、点就地编辑未保存内容、新点表单、档案表单已填内容保留；AI 结果与快照入口行为不受本次改动影响。
12. 后端零改动：全量 pytest 结果与基线一致（1355 passed + 1 skipped）；前端 lint/tsc 0 错误、build 成功；Playwright 浏览器走查覆盖 AC2–AC11 主链路且无未捕获异常；`frontend/dist` 按规则还原不入库。

## Capabilities

### New Capabilities

（无——全部行为落在既有能力上）

### Modified Capabilities

- `core-workspace`: 「工作区入口相互独立」（入口结构：四 tab 合一、`?tab=` 键语义改区段锚点）、「手动选点不依赖 JD 与 AI」（选点嵌入项目卡）
- `resume-library`: 「功能区两部分切换」「简历信息库入口与地址栏定位」（子入口→区段）、「信息库总览」（→摘要条+分区）、「简历信息库录入入口」（并入项目卡）；新增"项目卡点管理""状态与版本操作""归档区""项目管理"相关需求
- `workspace-ai`: AI 入口显示范围、「JD 匹配选点结果」带入落点、草稿审阅确认后的落点表述（行为不变，落点名称随入口结构调整）

## Impact

- 前端：`frontend/src/app/workspace/page.tsx`（抽屉结构与 tab 语义重写）；新组件（整合面板、摘要条、项目卡、点行操作、版本抽屉、归档区）；`profile-panel.tsx` 复用为展开区；`point-entry.tsx`、`point-selector.tsx` 吸收进面板或删除；`jd-match-panel.tsx`/`ai-panel.tsx` 的 `onSelectTab("select")` 落点改面板展开。
- 关联规格同步：见 Capabilities；`README.md`「功能页面」表中工作区抽屉描述、`backend/API.md` 若有引用抽屉 tab 处需核对。
- 不动：后端全部、`/resumes`、`/login`、鉴权两层门、`frontend/src/lib`（api-client 已有全部所需方法）。
- 既有特征测试不受影响（后端）；前端无自动化测试设施，验收依赖 lint/tsc/build + Playwright 走查（与执行段 40/42 相同做法）。
