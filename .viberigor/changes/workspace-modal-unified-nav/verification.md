# 验证记录：workspace-modal-unified-nav

任务起点提交：587ae58

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `npx tsc --noEmit` → 0 错误；`npm run lint` → No ESLint warnings or errors；`npm run build` → 9/9 静态页成功；Playwright（msedge headless，3000 生产构建）`test_task_1_1.py` | 通过 | 实现前断言「宽 960 居中/高 ≤90vh/Esc 关闭」失败（旧实现 box `{x:640,y:0,width:640,height:900}`，Esc 不关闭）；实现后 12/12 通过：box `{x:160,y:45,width:960,height:810}`、遮罩可见、功能按钮/Esc/遮罩/关闭 X 四类关闭均删 `tab=`、关闭态 `aria-hidden` 0 且 `body.overflow=''`、无页面异常。`page.tsx` 用 Radix `Dialog modal={false}` + `DialogPortal forceMount` + `DialogPrimitive.Content forceMount`（`aria-describedby={undefined}`）+ 自绘遮罩（仅 ≤5px 左键点击 `onClick` 关闭，`onPointerDown` 阻止冒泡）常驻挂载，功能按钮 ref 豁免外部点击，Esc 由 `DismissableLayer` 层栈最上层消费（内嵌弹窗打开时自动优先）；审查修复后按 R1–R5 复验通过 |
| 1.2 | `npx tsc --noEmit` → 0 错误；`npm run lint` → No ESLint warnings or errors；`npm run build` → 9/9 静态页成功；Playwright `test_task_1_2.py` | 通过 | 实现前断言 9/18 失败（旧实现只有底部「快照/导出」两个 tab、无信息库 tabpanel）；实现后 18/18 通过：1280/768/375 三档均单层四入口「简历信息库/AI 增强/快照/导出」、默认选中信息库、逐入口仅一个 tabpanel 可见、切快照/导出同步 `tab=`、无页面异常。`page.tsx` 删除顶部两按钮与底部两层 Tabs，改为受控 `<Tabs value={navTab} activationMode="manual">` + 四个 `TabsContent forceMount hidden={navTab !== value}`，`navTab` 由 `effectiveTab` 派生（AI 不可用降级为 `overview`） |
| 1.3 | `npx tsc --noEmit` → 0 错误；`npm run lint` → No ESLint warnings or errors；Playwright `test_task_1_3.py` | 通过 | 10/10 通过：功能按钮 `aria-expanded` 随开关切换、打开写 `tab=overview`、再点关闭无「关了又开」、等待后保持关闭、Esc/关闭 X 均关闭且无页面异常。功能按钮 ref 豁免与 `closeModal` 统一关路径已在任务 1.1 落地，本任务为补记现有行为的独立断言测试，在现有代码上直接通过 |
| 2.1 | `npx tsc --noEmit` → 0 错误；`npm run lint` → No ESLint warnings or errors；`npm run build` → 9/9 静态页成功；Playwright `test_task_2_1.py` | 通过 | 实现前 22 条断言 21/22（路径 C 隐藏期间 URL 变化后重开失败：`tab` 参数被 `resume_id` 解析的 `replaceState` 冲掉，未展开档案区）；实现后 22/22 通过：七值逐一直达且选中正确入口/仅一面板可见、无/未知 `tab` 收起、真实 `resume_id` 与 `tab=profile` 并存、锚点三类路径（首次深链/从 snapshot 切回/隐藏期间 URL 变化）均展开档案区。`page.tsx` 改动：「功能」按钮打开时优先 `selectTab(tabParam)`（合法时），否则 `selectTab(activeTab)`；`tabParam` effect 在信息库锚点值下递增 `anchorNonce` |
| 2.2 | `npx tsc --noEmit` → 0 错误；`npm run lint` → No ESLint warnings or errors；Playwright `test_task_2_2.py` | 通过 | 14/14 通过：AI 不可用时仅三入口、`?tab=ai` 降级为信息库且地址栏保持 `tab=ai`、AI 探测 false→true 后恢复四入口；切 tab 与关闭重开后导入原文、项目卡展开态、上次一级入口均保留，无页面异常。本任务为走查取证，无代码改动（项目无前端测试设施，沿用浏览器走查口径） |
| 3.1 | `grep` 核对两份文档「抽屉」0 命中；`npm run lint` → No ESLint warnings or errors | 通过 | 仅措辞同步：`README.md:47,93` 与 `项目说明文档.md:15,64,117` 改「抽屉/侧边抽屉/顶部两部分/保留在抽屉下方」为「模态框/居中模态框单层四个一级入口/各自独立入口」，URL 七值与功能清单逐项未改；两份文档「模态框」分别 3/4 处 |
| 4.1 | `npx tsc --noEmit` → 0 错误；`npm run lint` → No ESLint warnings or errors；Playwright（msedge headless，3000 生产构建）`test_task_4_1_import.py`、`test_task_4_1_integration.py`、`test_task_4_1_jumps.py` | 通过 | 48/48 通过：①S47 导入三行为 16/16（阶段提示+已耗时、成功重置原文与标题、整体失败「重试保存」重发相同 commit、抽取失败重抽、两入口共享 `importState`、编辑器跳转）；②内嵌弹窗与三档宽度 27/27（点版本历史 Dialog 内嵌打开且 Esc 只关内层、主区公司 logo 选择 Dialog 开关、375/768/1280 模态框不溢出且关闭 X 可用、切快照/导出同步 `tab`、关闭态主区可交互且 `body.overflow=''`、编辑器「导出 .md」下载正常）；③面板跳转 5/5（`onGoSnapshot`/`onGoSelect`/`onGoDraftReview`/「前往简历管理」）；全部断言无页面异常（项目无前端测试设施，沿用浏览器走查取证口径） |
| 4.2 | `npx tsc --noEmit` → 0 错误；`npm run lint` → No ESLint warnings or errors；`npm run build` → 9/9 静态页成功 | 通过 | 三条命令串行执行均 0 错误；按前端目录规则 `git restore --source=HEAD --staged --worktree -- frontend/dist` 与 `git clean -fd -- frontend/dist` 还原，`git status --short -- frontend/dist` 0 行，无运行产物混入本次变更 |

## 规格一致性

检查时间：2026-12-24　轮次：第 1 轮
改动范围：587ae58..90d3a11，共 6 个文件（业务代码仅 `frontend/src/app/workspace/page.tsx`，其余为两份用户文档、执行记录与需求目录产物）
检查方式：按 `vr-spec-verify` 逐条对照 `tasks.md`、三份规格 delta、`design.md` 决定与 `page.tsx` 实现

### 对照汇总

| 承诺来源 | 行数 | 符合 | 有问题 | 不适用 | 未核实 |
|---|---|---|---|---|---|
| 任务 | 8 | 8 | 0 | 0 | 0 |
| 需求（新增、修改） | 5 | 5 | 0 | 0 | 0 |
| 需求（删除） | 0 | 0 | 0 | 全部不适用（无删除类规格变更） | 0 |
| 需求（改名） | 0 | 0 | 0 | 全部不适用（无改名类规格变更） | 0 |
| 场景 | 26 | 26 | 0 | 0 | 0 |
| 设计决定 | 6 | 6 | 0 | 0 | 0 |
| 规格外行为 | — | — | 0 | — | — |

### CRITICAL

无

### WARNING

无

### SUGGESTION

- **S1** `specs/resume-library/spec.md` delta 第 17、44 行沿用旧正式规格的 WHEN 措辞 `GET /api/config` 返回 `config.llm_available=false`，与实现依据 `GET /api/ai/status` 的 `llm_available`（`page.tsx:225`、`design.md` 决定 3、`workspace-ai/spec.md:6`）不一致
  - 位置：`.viberigor/changes/workspace-modal-unified-nav/specs/resume-library/spec.md:17,44`
  - 说明：本变更未改动 AI 探测接口，`workspace-ai` 规格与 `design.md` 均记录正确依据，THEN 行为在 2.2 已取证；属存量措辞，不在本变更内改写，留待后续改动 `resume-library` 正式规格时统一
- **S2** `page.tsx:42-47` 仍保留 `LegacyTabKey` 与 `LEGACY_TABS` 命名，现用于统一 `TabsList` 中「快照」「导出」两个入口的渲染，实际已不是「保留入口」
  - 位置：`frontend/src/app/workspace/page.tsx:42-47,534-542`
  - 说明：纯命名残留，不影响任何对外行为与验收，不处理

### 未核实

无（阶段 5 已补 3 条场景取证，见「回归验证」与「QA」）。

### 结论

无 CRITICAL、无 WARNING；8 个任务、5 条修改需求、6 条设计决定全部对上，26 个场景全部有实现与取证对应。可进入阶段 5 后续六类验证、代码审查与 QA。

## 回归验证

失败项逐个对照测试基线，标明是新增还是历史遗留。项目无前端自动化测试设施，按历次执行段口径以静态检查 + Playwright 浏览器走查取证；后端未改，不重跑后端 pytest。

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | `cd frontend && npx tsc --noEmit`、`npm run lint`、`npm run build` | 均 0 错误 0 警告；审查修复后复跑 9/9 静态页成功 | 无 | 无 |
| 单元 | 未运行（项目无前端单元测试设施） | 不适用 | 无 | 无 |
| 集成 | Playwright `test_task_4_1_import.py` 16/16、`test_task_4_1_integration.py` 27/27、`test_task_4_1_jumps.py` 5/5 | 48/48 通过；审查修复后全量复跑 48/48 | 无 | 无 |
| 兼容性回归 | Playwright `test_task_1_1.py` 12/12、`test_task_1_2.py` 18/18、`test_task_1_3.py` 10/10、`test_task_2_1.py` 22/22、`test_task_2_2.py` 14/14、`test_stage5_uncertain.py` 11/11 | 87/87 通过；审查修复后全量复跑 87/87 | 无 | 无 |
| 端到端 | `cd frontend && npm run build` → 9/9 静态页成功；3000 静态服务 + 8000 后端，msedge headless 真实路径走查；审查修复回归 `test_review_fixes.py` 34/34 | 通过 | 无 | 无 |
| 性能与安全 | 无后端、接口、密钥或数据契约改动；仅核对关闭态无 `aria-hidden` 残留与 `body.overflow=''` | 通过（无新增风险面） | 无 | 无（已知缺陷 `I-022` 375px 主区溢出不在本范围） |
| 提交信息 | `& "D:\Git\bin\sh.exe" tools/check-commit-msg.sh --range 587ae58..HEAD` | 退出码 0，10 条提交全部符合格式 | 无 | 无 |

## 审查

| 意见 | 来源 | 处理 |
|---|---|---|
| **W1** 关闭态主区可交互/可滚动/可读屏访问与「无 `aria-hidden` 残留」缺断言测试 | 阶段 5 代码审查（子 agent） | 已修：`test_review_fixes.py` R2 5/5 实测 `aria-hidden` 0、`body.overflow=''`、主区滚轮滚动、按钮可见且无 `aria-hidden` 祖先、无页面异常 |
| **W2** 锚点滚动时序三类路径只证明档案区展开，未证明滚动到位；`anchorNonce` 重复递增 | 阶段 5 代码审查（子 agent） | 已补取证：`test_review_fixes.py` R3 4/4 读取锚点元素视口位置与滚动容器 `scrollTop`（演示数据下内容未溢出模态框，锚点保持在模态框视口内）；`anchorNonce` 同一事件双递增为视觉幂等，不改实现 |
| **W3** 缺 `DialogDescription`/`aria-describedby={undefined}`，Radix 1.1.15 生产构建输出 `console.warn`，QA 只监听 `pageerror` | 阶段 5 代码审查（子 agent） | 已修：`page.tsx` `DialogPrimitive.Content` 加 `aria-describedby={undefined}`，`test_review_fixes.py` R1 监听 `console` warning/error，打开/关闭态均 0 |
| **W4** 遮罩 `onPointerDown` 与 `onPointerDownOutside` 双重触发，右键/拖动起手也关闭 | 阶段 5 代码审查（子 agent） | 已修：遮罩改 `onClick` 且仅按下/抬起位移 ≤5px 才 `closeModal`，`onPointerDown` 阻止冒泡防双重触发；R4 4/4 实测右键/拖动起手不关、左键点击关闭并删 `tab`；`design.md` 决定 1 同步措辞 |
| **W5** `pageHasNestedDialog()` 全局 `[role="dialog"]` 计数启发式与 Radix 层栈重复且有误判风险 | 阶段 5 代码审查（子 agent） | 已修：删除 `pageHasNestedDialog` 与 `onEscapeKeyDown` 覆盖，由 `DismissableLayer` 的 `context.layers` 最上层判定；R5 4/4 实测内嵌版本历史打开、Esc 只关内层、再 Esc 关外层并删 `tab` |
| **S1** 常驻 `DismissableLayer` 在关闭态仍触发 `closeModal` 重复 `replaceState` | 阶段 5 代码审查（子 agent） | 顺手修：`closeModal` 加 `setModalOpen(open => { if (open) writeUrl(...); return false; })` 守卫 |
| **S2** `useFocusGuards` 关闭态常驻两个焦点守卫 | 阶段 5 代码审查（子 agent） | 不处理：Radix `forceMount` 固有行为，已记入 `design.md` 决定 1 焦点已知限制，不阻塞交互或读屏 |
| **S3** `<Tabs>`/`<TabsList>` 缩进与三入口末格留空 | 阶段 5 代码审查（子 agent） | 不处理：纯阅读小瑕疵；三入口末格留空已由 `design.md` 决定 5 接受 |

## QA

- 真实浏览器路径（msedge headless，3000 生产静态服务 + 8000 后端）：累计 169 条断言全部通过（任务验证 124 条 + 阶段 5 补记 11 条 + 审查修复回归 34 条），全部脚本运行期间 `pageerror` 与 `console` warning/error 均为 0。
- 导航与容器：居中 `max-w-[960px] max-h-[90vh]`（1280 视口实测 `{x:160,y:45,width:960,height:810}`）、遮罩可见、单层四入口、375/768/1280 三档无溢出、关闭 X 与 Esc/遮罩/「功能」按钮/URL `tab` 消失四类关闭路径均删除 `tab=`、关闭态主区可交互/可滚动/无 `aria-hidden` 残留/`body.overflow=''`。
- 深链与状态：七值 `?tab=` 逐一直达、`?resume_id=` 并存、锚点三类路径、`aiAvailable` 显隐与 `?tab=ai` 降级且地址栏保持 `tab=ai`、切 tab 与关闭重开后导入原文/项目卡展开态/上次一级入口保留。
- 内嵌弹窗与既有流程：点版本历史 Dialog 内嵌打开且 Esc 只关内层、主区公司 logo 选择 Dialog 开关、`onGoSnapshot`/`onGoSelect`/`onGoDraftReview`/「前往简历管理」、编辑器「导出 .md」下载、S47 导入三行为与两入口共享 `importState`。
- 补记的 3 条场景：`test_stage5_uncertain.py` 11/11——未登录打开 `/workspace` 不发起 `GET /api/ai/status`、探测 503 静默降级且核心入口可用、零已选禁用「去创建快照」且勾选/取消勾选即时切换。
- 已知限制（用户裁决 A）：打开态无 Radix 焦点陷阱、无自动聚焦与关闭回焦，不属本变更验收项；如需打开态焦点陷阱另交无障碍专项。

## 验收条件

| 验收条件 | 证据（测试名、命令输出或可观察结果） | 结论 |
|---|---|---|
| AC1 单层四入口、默认信息库、无第二层导航 | `test_task_1_2.py` 18/18（1280/768/375 三档单层四入口、默认选中信息库、逐入口仅一个 tabpanel 可见）；`test_task_1_3.py` 10/10 | 通过 |
| AC2 切换同步 `tab`、`aiAvailable` 显隐与 `?tab=ai` 降级 | `test_task_1_2.py` 切快照/导出同步 `tab`；`test_task_2_2.py` 14/14（AI 不可用仅三入口、`?tab=ai` 降级并保持地址栏、false→true 恢复四入口）；`test_stage5_uncertain.py` U1/U2 11/11 | 通过 |
| AC3 960px/90vh、四类关闭、状态保留、关闭态主区可用 | `test_task_1_1.py` 12/12（实现前 3/6 → 实现后 12/12，box `{x:160,y:45,width:960,height:810}`、四类关闭删 `tab=`、关闭态 `aria-hidden` 0 且 `body.overflow=''`）；`test_task_1_3.py` 10/10；`test_task_2_2.py` 14/14；`test_task_4_1_integration.py` 27/27；审查修复回归 `test_review_fixes.py` R1（控制台 0 warning/error）、R2（关闭态主区可交互/可滚动/读屏可见 5/5）、R4（遮罩右键与拖动起手不关、左键点击关闭 4/4） | 通过 |
| AC4 七值深链与 `?resume_id=` 并存、锚点滚动 | `test_task_2_1.py` 22/22（实现前 21/22 → 22/22，七值逐一直达、`?resume_id=` 并存、锚点三类路径） | 通过 |
| AC5 内嵌弹窗、功能按钮开关、导出 .md、面板跳转、S47 导入不回归 | `test_task_4_1_import.py` 16/16、`test_task_4_1_integration.py` 27/27、`test_task_4_1_jumps.py` 5/5；审查修复回归 `test_review_fixes.py` R5（内嵌版本历史 Esc 只关内层、再 Esc 关外层 4/4） | 通过 |
| AC6 构建检查与五处文档措辞 | `npx tsc --noEmit` / `npm run lint` / `npm run build` 均 0 错误；`grep` 两份文档「抽屉」0 命中；`test_task_4_2` 构建收尾与 `frontend/dist` 还原；审查修复后复跑 `tsc`/`lint`/`build` 均 0 错误 | 通过 |

## 未覆盖的范围

- 打开态焦点陷阱与自动聚焦/关闭回焦：按用户裁决 A 列为已知限制（见 `design.md` 决定 1），不属验收条件。
- 范围外缺陷 `I-022`（375px 窄屏编辑器主区溢出）：沿用既有记录，不在本变更范围。
- 后端 pytest 与真实 LLM 调用：本变更不触及后端与 AI 业务接口；S47 导入回归用 Playwright route stub 模拟抽取/提交响应，与 S47 既有 QA 口径一致。

## 交付

变更说明：工作区「简历信息库 / AI 增强 / 快照 / 导出」四个面板由右侧贴边抽屉改为居中模态框（最大宽 960px、最大高 90vh、内容区滚动），顶部两层导航合并为单层四个一级入口；首次打开后常驻挂载、关闭仅隐藏，Esc / 点击遮罩 / 关闭按钮 / URL `?tab=` 消失均可关闭，重开回到上次一级入口且不丢面板中间状态；`?tab=` 七值与 `?resume_id=` 并存、信息库锚点滚动、AI 显隐、导入共享状态与内嵌弹窗均保持原行为；`README.md` 与 `项目说明文档.md` 措辞同步。打开态无焦点陷阱为已知限制。

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | 已做 | 提交 `871a48e`：`resume-library`、`core-workspace`、`workspace-ai` 三份合并，`resume-editor` 同步两处「抽屉」措辞；全库 `.viberigor/specs/`「抽屉」0 命中 |
| PR | 未做 | 用户未要求推送或开 PR |
| 合并 | 未做 | 用户未要求 |
| 发布 | 未做 | 用户未要求 |
| 发布后验证 | 未做 | 用户未要求 |

本任务记下的范围外问题：无（沿用既有 `I-022`，未新增）。
