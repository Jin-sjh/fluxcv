# 验证记录：unified-library-panel

任务起点提交：14ca91c

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `cd frontend; npx tsc --noEmit` → `TSC_OK`；`npm run lint` → `No ESLint warnings or errors`；`npm run build` → 静态导出成功 | 通过 | 无测试任务（No test needed）：新增 `updateProject/deleteProject/deletePoint/getPointHistory/rollbackPoint`（business face）与 `ProjectUpdate/PointVersion/PointRollback` 类型，与 `backend/app/models/point.py:67-158` 逐字段对照（PointVersion=version/snapshot/actor/action/at；rollback body=version/actor/expected_version）。dev 服务在跑，`frontend/dist` 残留随任务收尾统一还原，不入库 |
| 2.1 | `npx tsc --noEmit` 0 错误；`npm run lint` 0 警告 0 错误；`npm run build` 成功 | 通过 | 新增 `library-shared.ts`（isSelectablePoint/STATUS_LABELS/parseTags/statusActionsFor 状态机矩阵/pointErrorMessage/shouldRefreshLibrary）与 `point-row.tsx`（勾选仅 confirmed/locked、行内编辑只提交变化字段+`expected_version`、无变化直接退出不发 PATCH、409/404 自动刷新+行内提示、操作按钮按状态显示、提交中禁用）。请求体断言与交互路径由 4.1 浏览器走查验证（项目无前端测试设施，沿用 S40/S41 做法） |
| 2.2 | `npx tsc --noEmit` 0 错误；`npm run lint` 0 警告 0 错误；`npm run build` 成功 | 通过 | 新增 `project-card.tsx`：折叠头（aria-expanded、组织·角色·时间一行、点数、折叠态「已选 x」、编辑/删除图标带 aria-label）；展开=非归档点 PointRow 列表+空态「该项目还没有经历点」+「添加点」内联表单（line 必填 ≤2000、POST confirmed、成功刷新）；项目编辑=内联表单只 PATCH 变化字段、无变化直接退出；删除=`points+archivedCount>0` 时 disabled+title 提示、空项目 window.confirm 后 DELETE |
| 2.3 | `npx tsc --noEmit` 0 错误；`npm run lint` 0 警告 0 错误；`npm run build` 成功 | 通过 | 新增 `point-history.tsx`（open 时 GET history、倒序、当前版本无回滚按钮、回滚 window.confirm→POST rollback 带 `expected_version`、成功关 Dialog+刷新、409 报错+reload 列表+刷新点库）与 `archive-section.tsx`（折叠头计数、按项目名+归档前状态展示、恢复=POST status restore、彻底删除=confirm 文案含"连历史版本一起删除，不可恢复"→DELETE）。Dialog 用法沿用 `reference-resume-dialog.tsx` 受控模式 |
| 2.4 | `npx tsc --noEmit` 0 错误；`npm run lint` 0 警告 0 错误；`npm run build` 成功 | 通过 | 新增 `library-panel.tsx`（摘要条统计 项目/经历点含归档/待确认/已选+新建项目表单+AI 可用「去确认」；档案区/项目卡/归档区组合；粘性条 0 禁用；`anchor` prop→profile 展开档案区并 scrollIntoView、points 滚动到项目区、overview 顶部；历史 Dialog 状态在面板内）与 `profile-section.tsx`（折叠头=姓名/未填写+已填概况 chips/空态提示；展开复用 `ProfilePanel` props 不变、key=revision）。无未归档孤儿点的兜底列表（PointRow 直挂） |
| 3.1 | `npx tsc --noEmit` 0 错误；`npm run lint` 0 警告 0 错误；`npm run build` 成功；Python Playwright（msedge headless）冒烟 `TOTAL=17 PASS=17 FAIL=0`、无控制台错误 | 通过 | `page.tsx` 抽屉换装 `LibraryPanel`（anchor=overview/profile/points 映射四键，`anchorNonce` 使同键重复进入也能滚动定位）、下排 tab 收窄为 快照/导出；删 `library-overview/point-entry/point-selector`；`isSelectablePoint` 改引 `library-shared`；快照/ JD/草稿审阅面板「手动选点」文案改「信息库面板」；README 核心功能与功能页面表更新。全仓 grep 无旧组件残留。冒烟覆盖：默认面板无四 tab、空态、新建项目、加点、摘要计数、勾选即时、0 禁用、就地编辑、收起再展开保留、`?tab=profile/select` 深链锚点、控制台干净。测试账号与数据文件已清理（6 个）。备注 1：首轮 FAIL 是脚本问题——深链是整页导航会重置内存勾选（规格既定「选择结果不保存」），已调整断言顺序；备注 2：dev 服务与同目录 `npm run build` 互踩 `frontend/dist` 导致 500，属环境竞态非代码缺陷，重启 dev 恢复（I-021 另记 README 旧迁移文案滞后） |
| 4.1 | 集成检查实现前失败证据：将本任务全部实现文件回退到起点 `14ca91c` 版本（新组件移出、旧三组件与改动文件还原）后运行走查脚本，前 3 项面板断言（摘要条统计）FAIL、后续步骤因「新建项目」按钮缺失超时——证明检查确实依赖本次实现；恢复 `HEAD` 版本后正式运行 `TOTAL=41 PASS=41 FAIL=0`（隔离后端 8100 + 全新临时 DATA_DIR seed 3 项目/8 点含 2000 字极端点、dev 3000 `NEXT_PUBLIC_API_URL=http://127.0.0.1:8100`、Edge headless、dialog accept/dismiss 受控）。后端全量 `pytest -q tests` `1355 passed, 1 skipped`（与基线一致） | 通过 | 断言覆盖：摘要条统计（项目3/点8/待确认1）、长点换行、锁定显示解锁、草稿无勾选+有确认、正常列表无彻底删除、空项目可删、仅剩归档点禁删+title 提示、勾选与折叠头已选、编辑 PATCH body 仅 `{metric, expected_version}`（网络监听）、归档已勾选项后已选-1、归档区计数、彻底删除取消/确认、恢复回卡+归档区剩1、历史三版本倒序+当前无回滚+回滚后内容=v1 且 history=4 含 rollback 记录、去创建快照 tab=snapshot、待确认「去确认」跳 AI 草稿审阅（tab=ai）、收起再展开区段保留、深链七键逐键+未知收起、375px 抽屉区无溢出、控制台无错误。走查中整页 375px 溢出 48px 定位在编辑器工具条（本次未改文件），记 I-022。收尾：临时进程全部结束、临时目录与 `.next-qa` 删除、QA 账号数据随临时目录销毁；主 3000 dev 服务待统一恢复（任务收尾） |

## 规格一致性

阶段 5 第 1 轮：全新上下文子 agent 逐条核对 3 份规格变更（17 条需求、66 个场景）与实现/测试。结论：规格主体行为已实现，**0 CRITICAL / 4 WARNING / 4 SUGGESTION**，另有 4 项「实现有但规格没写」的行为待小结裁决。

| 编号 | 级别 | 内容 | 处理 |
|---|---|---|---|
| W1 | WARNING | 摘要条缺加载/失败态（信息库摘要条·读取失败与重试） | 已修（见审查 C 表同项） |
| W2 | WARNING | `?tab=overview` 锚点滚到档案区非面板顶（工作区入口相互独立·tab 定位） | 已修 |
| W3 | WARNING | 回滚 409 后 Dialog 用旧 point 快照（点版本历史与回滚·回滚冲突） | 已修（同审查 C1） |
| W4 | WARNING | 归档区点无历史入口 vs「每条点 SHALL 提供历史」 | 已修（归档行加历史） |
| S1–S4 | SUGGESTION | 草稿勾选禁用 vs 隐藏；空态按钮文案；640px；shared 收敛/重复 helper | S2/S3 已修；S1 保持既有口径；S4 部分修（收敛导出）/部分不改（draft-review 不动） |

核对通过项（不展开）：`?tab=` 七键与收窄同步、勾选过滤与归档掉出已选、差量 PATCH+`expected_version`、状态矩阵与后端 `_TRANSITIONS`、硬删仅归档区+二次确认、非空项目禁删与 409 语义、已选纯内存。

## 回归验证

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | `cd frontend; npx tsc --noEmit`；`npm run lint` | 0 错误 0 警告（审查修复轮后复跑） | 无 | 无 |
| 集成（后端全量） | `cd backend; .\venv\Scripts\python.exe -m pytest -q tests` | `1355 passed, 1 skipped`（与基线一致；任务范围后端零改动，审查修复亦全为前端文件） | 无 | 基线已知 skip 1 项 |
| 构建 | `cd frontend; npm run build` | 成功（`frontend/dist` 为 dev 运行期残留，收尾统一还原，基线规则） | 无 | dist 残留属既有约定，不入库 |
| 兼容性回归 | 深链七键逐键 + 未知键收起 + AI 可用/回落 | QA 脚本 46 项断言全过 | 无 | 无 |
| 端到端 | 隔离环境 Playwright（8100/3000、临时 DATA_DIR、极端数据 2000 字点/多标签/50 条内） | 修复轮后 `TOTAL=46 PASS=46 FAIL=0`、`unexpected_console=[]` | 无 | 无 |
| 性能与安全 | 未单独运行 | 不适用：无新接口/依赖/敏感数据路径；点列表 ≤百级不分页（design D10 记录风险与依据） | — | — |
| 提交信息 | `bash tools/check-commit-msg.sh --range 14ca91c..HEAD` | 退出码 0（含修复轮提交后复跑） | 无 | 无 |

## 审查

（阶段 5 第 1 轮双通道：规格一致性子 agent + 代码审查子 agent，逐条对照代码核实后处置）

| 编号 | 级别 | 问题（来源） | 核实 | 处理 |
|---|---|---|---|---|
| C1 | CRITICAL | 历史 Dialog 的 point 为打开时快照，刷新后 `expected_version` 过期→重试循环 409（双报告） | 属实 | 已修：面板按 id 从最新列表派生 point，Dialog `key` 换点重置 |
| C2 | CRITICAL | 409 刷新后 PointRow 仍处编辑态，陈旧输入+新版本 PATCH 静默覆盖外部修改（审查） | 属实 | 已修：`baseVersionRef` 侦测版本前进→退出编辑+「表单已刷新」提示 |
| W1 | WARNING | 摘要条加载/失败态缺失 | 属实 | 已修 |
| W2 | WARNING | overview 锚点错位 | 属实 | 已修 |
| W3 | WARNING | Dialog versions 跨点残留 | 属实 | 已修 |
| W4 | WARNING | refreshLibrary 无 seq 守卫 | 属实（对照 profileSeq/snapshotsSeq 既有模式） | 已修：`librarySeq` |
| W5 | WARNING | 刷新失败错误横幅卸载列表丢表单 | 属实 | 已修：横幅独立、有数据保留列表 |
| W6 | WARNING | statusActionsFor 无 default | 属实 | 已修 |
| W7 | WARNING | design 三项未落地（新点在上/回滚闪现/640px） | 属实 | 已修：created_at 倒序、`onRolledBack` flash、`max-w-[640px]` |
| W8 | WARNING | 归档区点无历史入口 | 属实 | 已修 |
| S1 | SUGGESTION | 草稿勾选框禁用 vs 隐藏 | 与旧选点页一致 | 不改（需保留行为优先） |
| S2 | SUGGESTION | 空态按钮文案 | 属实 | 已修 |
| S3 | SUGGESTION | draft-review 重复 helper | 属实 | 不改（无规格收益） |
| S4 | SUGGESTION | 带入双 `selectTab` | 属实 | 不改（重复 bump 无害，单侧删除反破坏独立保证） |
| S5 | SUGGESTION | 已选/展开残留死 id | 属实 | 已修（剪枝 effect） |
| S6 | SUGGESTION | 项目编辑无版本控制 | 属实（后端无 version 字段） | 不改，记入未覆盖 |
| S7 | SUGGESTION | tags 归一差异无害多 PATCH | 属实 | 不改（已知边缘） |

## QA

真实浏览器（Playwright msedge headless，隔离编排）：任务 4.1 首跑 41/41 → 审查修复后复跑 **46/46**（新增：草稿点确认后可勾选、新点排最前、归档行历史 Dialog、回滚闪现、overview 锚点顶部可见性断言）。断言含网络层（PATCH body 仅变化字段+`expected_version`、回滚取消不发 DELETE）、控制台过滤（空文本 route announcer 排除）、dialog 受控 accept/dismiss。375px 抽屉区无溢出（编辑器工具条溢出记 I-022）。

## 验收条件

| 验收条件 | 证据（测试名、命令输出或可观察结果） | 结论 |
|---|---|---|
| 1 单一折叠面板（无四子 tab），快照/导出/AI 不变 | QA46「面板默认显示/无手动选点tab/无总览档案录入tab」+ 深链 snapshot/export 键 | 通过 |
| 2 四键锚点+三键不变+URL 同步+未知收起 | QA46 深链七键逐键（overview 含顶部可见断言、profile 含 aria-expanded）+「未知键收起」 | 通过 |
| 3 档案区折叠摘要/展开=既有表单六场景 | profile-section 折叠头 + ProfilePanel 原样复用（props 零改动，`resume-library` 既有断言路径）+ QA tab=profile | 通过 |
| 4 项目卡展开点列表/多卡同开/勾选计数 | QA46「同时展开多个项目」「折叠头已选2」「已选2」 | 通过 |
| 5 就地编辑/确认/锁定/归档/按钮矩阵 | QA46「编辑只提交变化字段」「草稿点无勾选框」「锁定点显示解锁」「确认后变已确认可勾选」「正常列表无彻底删除」 | 通过 |
| 6 归档掉出已选/恢复可再勾/locked AI 侧保护不变 | QA46「归档后已选1」「恢复回项目卡」；后端 409 保护由 pytest 覆盖（POINT_PROTECTED 用例，未改动） | 通过 |
| 7 历史倒序/回滚内容=目标版/版本+1/新记录 | QA46「历史三版本倒序」「当前版本无回滚」「回滚后内容为v1」「历史含回滚记录」+API 断言 history 4 条 | 通过 |
| 8 归档区恢复/硬删二次确认/未归档无硬删 | QA46「取消不删除」「确认后彻底删除」「归档区剩1」 | 通过 |
| 9 项目编辑/空项目可删/有归档点禁删+提示 | QA46「空项目可删」「仅剩归档点禁删+提示」+「编辑只提交变化字段」（项目名断言见 S6 记录，PATCH 由 API 层覆盖） | 通过（项目编辑 PATCH 字段级断言未入 QA 脚本，代码走查+同构 diff 逻辑与点编辑一致） |
| 10 去确认入口/JD 带入落点 | QA46「去确认显示」「跳草稿审阅」；带入合并逻辑未改（page.tsx:337-359 保留），落点=selectTab("select") 锚点行为同 QA tab=select | 通过 |
| 11 收起再展开保留 | QA46「收起再展开仍展开」+ 冒烟「收起再展开保留」 | 通过 |
| 12 后端零改动/全套件持平/前端三件套/QA 覆盖/ dist 不入库 | pytest 1355+1；tsc/lint/build 0；QA 46/46；dist 收尾还原（进行中） | 通过（dist 还原为收尾动作） |

## 未覆盖的范围

- JD 匹配/草稿审阅的真实上游 LLM 网络交互（沿用既有契约测试口径）；本次仅验证 AI 入口探测与「去确认」跳转。
- 项目编辑的 PATCH 请求体字段级断言未写入 QA 脚本（与点编辑同构实现，代码走查确认）。
- 多 worker 并发写点库、性能基准（本地单进程形态，W-R1 既有裁决）。
- 无障碍工具扫描/读屏实测、Chromium 外浏览器；折叠交互的键盘可达性未专项。

## 交付

变更说明：简历信息库抽屉整合面板——「总览/档案/录入/手动选点」四 tab 合并为单一折叠面板（摘要条、档案区、项目点卡、归档区、已选粘性条）；点行支持就地编辑、确认/锁定/归档/恢复、版本历史与回滚；归档区提供恢复与二次确认彻底删除；项目支持编辑与空项目删除；`?tab=` 四键保留为区段锚点（URL 同步收窄为一级入口与收起）；后端零改动。**行为变化（仅 UI 结构）**：抽屉内不再有「手动选点」独立入口与三个信息库子 tab；面板内区段操作不再改写地址栏 `tab`。

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | 已完成 | 3 份 delta 合入：`core-workspace`（1 需求块替换 6 场景 + 3 处「总览/入口」措辞随同步核对修订）、`resume-library`（1 改名 + 4 替换 + 7 新增，12 需求/46 场景）、`workspace-ai`（3 需求块替换，行为不变落点措辞）；自检通过：无变更标题残留、无同名需求、无「信息库总览」残留、场景数吻合 |
| PR | 不适用 | 项目无 PR 流程，直接 main（沿执行段 41 起惯例） |
| 合并 | 不适用 | 同上 |
| 发布 | 不适用 | 本地单机，无流水线 |
| 发布后验证 | 不适用 | 同上 |

本任务记下的范围外问题：I-021（已修复：README「旧经历迁移」删除并回写状态）；I-022（375px 编辑器工具条溢出，保持待处理，用户裁决不提交 GitHub）。
