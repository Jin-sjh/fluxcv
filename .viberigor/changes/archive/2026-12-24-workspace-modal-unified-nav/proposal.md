# Proposal

## Why

工作区目前把「简历信息库」「AI 增强」「快照」「导出」四个功能塞进一个右侧贴边抽屉（`frontend/src/app/workspace/page.tsx:433-631`，最大宽 640px），并用两层并列导航组织：顶部两个一级按钮（`page.tsx:450-475`）与下方「保留入口」两个 tab（`page.tsx:558-627`）。实际使用中：

1. 640px 侧栏偏窄，信息库项目卡、AI 四分区与完整简历导入预览都要频繁换行和滚动；
2. 一级按钮与底部 tab 是两套不同的控件与选中态规则，切换「快照/导出」时顶部两按钮都不高亮，用户分不清自己在哪一层；
3. 抽屉是自研 `<aside role="dialog">`，没有 Esc 关闭与焦点管理，遮罩与面板的层级也未纳入项目既有的 Dialog 体系。

不做的话，四个入口的信息密度与层级歧义会随面板继续增多而恶化，每次改动都要在两个导航组件之间对齐状态。

## Classification

- **Type**: feature（工作区容器与导航的信息层级重构）
- **Level**: L3（复杂度 C3：改动工作区主容器、四个面板的挂载与导航状态，牵动多份正式规格与文档；风险 R2：纯展示层与交互状态，不写后端、不改数据契约、`?tab=` 深链与面板中间状态须保持兼容；按 L3 走阶段 2 工程评审与阶段 4 分段检查点）

## What Changes

1. **全部面板改居中模态框**：工作区的「简历信息库」「AI 增强」「快照」「导出」统一放进一个居中模态框（`max-w-[960px] max-h-[90vh]`，小屏自适应全宽，内容区滚动），替换 `page.tsx:433-631` 的贴边抽屉；复用项目 `src/components/ui/dialog.tsx` 导出的 Radix `Dialog`/`DialogPortal`/`DialogTitle`，支持 Esc、点击遮罩、关闭按钮关闭（保持常驻挂载，采用 `modal={false}` + 自绘遮罩，见 `design.md` 决定 1）。
2. **单层四入口导航**：把顶部两按钮与底部两 tab 合并为一组统一的一级 `Tabs`：「简历信息库」「AI 增强」「快照」「导出」（AI 不可用时隐藏「AI 增强」），同一时间只显示一个面板，默认「简历信息库」。AI 面板内部四个子分区、信息库折叠区段与锚点滚动保持原样，不再额外增加导航层级。
3. **状态与深链保留策略**：首次打开后模态框内容常驻挂载、关闭仅隐藏；关闭再打开回到上次所在一级入口，面板中间状态（展开的项目卡、录入/就地编辑未提交内容、档案表单、勾选、AI 匹配结果、快照详情、导入原文与进度）不丢。Esc / 遮罩 / 关闭按钮 / URL `?tab=` 消失均关闭，打开时 URL `tab` 同步更新。
4. **文档措辞同步**：`README.md:47,93`、`项目说明文档.md:15,64,117` 中的「抽屉」「顶部两部分 / 抽屉下方入口」措辞与导航层级描述改为「模态框」「单层四个一级入口」，URL 参数与功能清单保持不变。

本变更不新增后端接口、不改数据结构、不改任何面板内部业务逻辑。

## Existing Behavior To Preserve

对照代码与正式规格核实，以下行为原样保留：

- **编辑器主区与顶栏入口**：编辑器顶部「功能」按钮开/关模态框，主区 `ResumeEditor` 与顶栏「导出 .md」按钮不动（`page.tsx:406-430`；`resume-editor.tsx:438-447`）。
- **URL 深链与并存参数**：`?tab=` 七值 `overview/profile/entry/ai/select/snapshot/export` 与 `?resume_id=` 并存生效；合法 `tab` 自动展开并定位，无 `tab` 时收起，切换/收起同步改写 `tab` 参数（`page.tsx:47-70, 266-298`；`architecture.md:84`）。
- **信息库锚点滚动**：`?tab=profile/entry/select` 对应档案区/录入入口/项目点库区滚动定位（`library-panel.tsx:112-121`）。
- **AI 入口显隐**：按 `aiAvailable`（`GET /api/ai/status` 的 `llm_available`）显示/隐藏「AI 增强」，不可用时 `?tab=ai` 降级为信息库面板（`page.tsx:382, 451`；`workspace-ai/spec.md:8`）。
- **导入共享状态与 S47 行为**：信息库摘要条「导入简历」与 AI 增强「完整简历导入」共享 `importState`，阶段提示+已耗时、成功后清空原文与标题、整体失败「重试保存」不回归（`page.tsx:348-356`；`resume-import/spec.md`）。
- **内嵌弹窗与面板跳转**：点版本历史（`point-history.tsx`）、公司 logo 选择（`company-logo-picker.tsx`）等嵌在模态框内的 dialog 可正常打开与操作；`onGoSnapshot`/`onGoSelect`/`onGoDraftReview` 与快照/导出既有流程不回归。
- **面板内部行为**：信息库折叠区段、点就地编辑/状态操作/归档、AI 四子分区、快照创建与「前往简历管理」、导出 Markdown/纯文本均保持既有行为。

## Acceptance Criteria

1. 点击编辑器顶栏「功能」打开居中模态框，可见单层 4 个一级入口「简历信息库」「AI 增强」（仅 AI 可用时）、「快照」「导出」；顶部不再有第二层入口按钮，底部不再有独立 `Tabs` 列表；默认选中「简历信息库」。
2. 点击任一入口只显示对应面板，地址栏 `tab` 同步为 `overview`（信息库默认）/ `ai` / `snapshot` / `export`；`aiAvailable=false` 时不渲染「AI 增强」入口，直接打开 `?tab=ai` 显示信息库面板。
3. 模态框最大宽 960px、居中显示、最大高度 90vh 且内容区可滚动；Esc、点击遮罩、关闭按钮均可关闭，关闭后地址栏无 `tab` 参数；关闭再打开回到上次一级入口，面板中间状态（例如导入原文、勾选、展开项目卡）保留。
4. 直接打开 `/workspace?tab=profile|entry|select|ai|snapshot|export` 时模态框自动展开并定位到对应入口/锚点；`?resume_id=` 与 `?tab=` 并存有效；不带 `tab` 时模态框收起，主区仍是简历编辑器。
5. 模态框内嵌弹窗（点版本历史、公司 logo 选择）可正常打开与关闭，不被模态框遮挡或焦点卡死；关闭模态框后编辑器主区可交互、可滚动、可被读屏访问；「功能」按钮可正常开/关模态框，「导出 .md」、既有面板跳转、S47 导入三行为均不回归。打开态焦点陷阱非本变更验收项（见 `design.md` 已知限制）。
6. `npx tsc --noEmit`、`npm run lint`、`npm run build` 均通过；浏览器走查覆盖以上场景且无页面异常；`README.md:47,93`、`项目说明文档.md:15,64,117` 措辞已更新。

## Capabilities

### New Capabilities

None（工作区功能已由现有能力覆盖，本次是容器与导航层级变更）。

### Modified Capabilities

- `resume-library`: 修改「功能区两部分切换」为单层四入口模态框导航（整体替换需求块并保留/改写其全部场景）。
- `core-workspace`: 修改「工作区入口相互独立」中抽屉与两层导航的描述为居中模态框与单层四入口，保留其余行为与场景。
- `workspace-ai`: 修改「AI 增强入口按 Key 显示」中「抽屉顶部一级标签」的措辞为「模态框一级入口」，保留其余行为与场景。

## Impact

- **直接修改**：`frontend/src/app/workspace/page.tsx`（容器、导航、状态与 URL 联动）、`README.md`、`项目说明文档.md`；`.viberigor/specs/` 下上述三份正式规格在阶段 6 同步。
- **间接影响**：`LibraryPanel`、`AiPanel`、`SnapshotPanel`、`ExportPanel` 的挂载容器从抽屉变为模态框（组件本身不改，除非 QA 发现容器相关缺陷）；`resume-import/spec.md` 等的深链行为通过 `page.tsx` 间接保持。
- **无后端、无数据、无对外接口变化**；无需迁移存量数据，回退方式为还原本次前端改动。
