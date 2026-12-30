---
modules: [frontend/resumes, frontend/demo, frontend/workspace, frontend/lib, frontend/components, frontend/styles, workflow/spec-sync]
tags: [用户中心, 演示模式, /demo, 18 步引导, SessionGate, 零副作用, 唯一高亮, 导出菜单, PNG 长图, html-to-image, 打印另存, ?tab=export, ExportPanel, safeFilename, 默认落地 /resumes, 窄屏模态框, 文档流渲染, 静态路由, 正式规格同步]
problem_type: 其他
---

# 经验记录：user-center-demo

## 现象

- 登录/注册原先无 `?next=` 时默认落 `/workspace`，`/resumes` 只是「我的简历」列表页；需要原地升级为用户中心并作为默认落地页，同时新增独立演示页 `/demo`（18 步引导、纯前端预置数据、零业务 `/api`、零 AI/积分/账号数据写入）。
- 导出原先分散：编辑器顶部只有「导出 .md」，功能区「功能」弹窗内有导出页签 `ExportPanel`（md/txt/pdf 按快照导出）；需要把导出统一到编辑页顶部「导出」下拉菜单（Markdown `.md`、Markdown `.txt`、PDF 打印另存、PNG 单张完整长图，仅导出当前打开简历），并删除弹窗导出页签与 `ExportPanel`、`?tab=export` 按未知 tab 处理。
- 窄屏 375px 下演示模态框（原为 `fixed inset-0` 遮罩与居中覆盖层）顶部被高亮引导卡（`relative z-[70]`）遮挡，导致模态框内当前高亮目标点击不到，演示流程卡住。
- 未登录访问 `/resumes` 时，`CreditsBalance` 在 `SessionGate` 完成跳转前挂载并先发 `/api/credits/balance`，必然收到 401 并在控制台报错。
- 规格增量跨 8 个能力（新建 `demo-mode` + 修改 7 份），其中两处旧正式规格场景需要按新行为有意改写；`resume-editor` 正式规格还存在历史遗留的非规范需求块（无 SHALL/MUST 与 `#### Scenario:` 标题）。

## 根因

- 演示模式必须与真实业务完全隔离：状态只由 `stepIndex`（0..18）纯函数派生，预置数据模块不导入 `apiClient`/存储，演示内所有导出只展示预设提示；否则任何真实请求、下载、打印或存储写入都会破坏“零副作用”。
- 唯一高亮必须由 `DEMO_STEPS[stepIndex]?.targetId` 派生，渲染到单一控件上（`data-demo-target` + `data-demo-active="true"` + 品牌色描边/脉冲 + 「点这里」徽标），非高亮控件点击只设 hint 不推进；若靠每步手写多个高亮点或直接允许可点控件推进，容易破坏“每步唯一高亮、点对才推进”。
- 窄屏遮挡的直接原因是高亮引导卡与模态框同时以 `fixed` 参与层叠，且模态框 portal 在引导卡之后仍被更高的 `z-[70]` 盖住顶部区域；层叠问题不能靠继续加 z-index 解决（引导面板按设计必须始终可用、不被模态框遮挡）。
- `SessionGate` 在客户端 effect 中跳转，子组件挂载会先发请求；凡是用会话的共享组件都应先检查 `getSession()`，无会话时不发必然 401 的请求。
- 导出 PNG 需要在没有后端接口/枚举变更的前提下用纯前端离屏真实 `ResumePreview` 捕获：使用 `html-to-image`（动态加载）并处理字体/图片就绪、两帧等待、自适应像素比（长内容降 1x 防画布高度上限）与错误归一；打印根与截图根要按需挂载在编辑页内，不依赖弹窗生命周期。
- 规格同步必须整块替换修改需求、逐字节比对增量、验证未提及需求与顺序不变；有意改写的旧场景要在同步报告中明确标注，历史遗留非规范块不在本次范围内应保持原样并说明。

## 失败的尝试

- 给真实页面加 demo 开关复用真实组件：会导致真实请求与写入、难以禁用全部编辑路径；改为独立 `/demo` 页面 + 独立预置数据与只读舞台。
- 在演示舞台上让所有控件禁用（`disabled`）而非区分当前步：会让当前高亮控件也无法点击推进，或让非高亮控件表现与设计“非高亮可点但不推进、只提示”不一致，需按当前步骤标记可推进 vs 禁用/提示。
- 窄屏演示模态框继续采用 `fixed` 覆盖层并尝试调高 z-index：与“引导面板始终可用且不被模态框遮挡”冲突；最终改为 `< lg` 在舞台文档流内渲染（放在 `WorkspaceStage` 头部通知之后、网格之前），仅 `lg:` 保留 `fixed inset-0` 遮罩与 `lg:fixed` 居中覆盖。
- 在演示中调用真实导出下载/打印：会产生真实文件下载或打印对话框，违背零副作用与预设结果要求；改为只展示预设菜单与「已导出“…”（演示：不产生真实文件）」提示。
- 为 PNG 新增后端导出接口或枚举 `format=png`：提案明确不新增后端接口/枚举；改为纯前端 `html-to-image` 捕获离屏真实简历预览并下载 Blob。
- 直接把旧 `ExportPanel` 的导出逻辑复制到编辑页：会重复文件名净化/下载逻辑且保留旧弹窗导出路径；改为抽取 `lib/resume-export.ts` 共享工具（`safeFilename`、`exportFilename`、MIME、`computePixelRatio`、`normalizePngError`、`captureResumePng`）并删除 `ExportPanel` 与导出页签。
- 规格同步脚本只做文本替换不做保留检查：无法证明未提及需求逐字节未变；改为自检脚本逐块比对修改/新增块、未提及块与顺序，并白名单确认两处有意改写。

## 有效的方案

- **用户中心**：`/resumes` 路由不变、标题改为「用户中心」，保留全部简历列表管理功能（新建/重命名/标记投递淘汰/查看/复制/删除/加载失败重试/未保存确认），新增账号信息卡（用户名、`CreditsBalance`、`ChangePasswordButton`、`LogoutButton`）与演示使用卡（`<Link href="/demo">进入演示</Link>`），顶部原有登出移入账号卡。
- **默认落地与深链**：`login/page.tsx` 与 `register/page.tsx` 的 `safeNext`/`readNextParam`/初值默认改为 `/resumes`，互跳条件改为 `next === "/resumes"`；带 `?next=` 的深链（含 `/workspace?resume_id=...`、`/demo`）仍优先，非法 next 回退 `/resumes` 且互跳不保留 next。
- **导出菜单与 PNG**：编辑页顶部 `ExportMenu`（Radix Popover）固定四项 `Markdown (.md)`（`format=markup`）、`纯文本 (.txt)`（`format=text`）、`PDF（打印另存）`、`PNG 长图 (.png)`；仅导出当前打开简历；导出期间条件挂载离屏 `.fluxcv-print-root`/`.fluxcv-png-root`（真实 `ResumePreview`，白底去阴影、固定定位；打印根 portal 到 `body` 顶层，`@media print` 用 `display:none` 隐藏其余 body 子节点避免空白页）；`lib/resume-export.ts` 提供文件名净化（`\ / : * ? " < > |` → `_` 并 trim）、下载与 `captureResumePng`（动态 import `html-to-image@2.3.86`、等字体/图片/两帧、自适应像素比、`toBlob`、错误归一）；删除 `export-panel.tsx`、`TabKey`/`TAB_KEYS`/`LEGACY_TABS` 的 `export`、导出页签与模态框打印根，`?tab=export` 按未知 tab 不展开模态框。
- **演示页 `/demo`**：`page.tsx` 仅持有 `stepIndex`/`hint`，`SessionGate` 保护；`demo-data.ts` 纯预置数据（档案、6 项目/18 经历点、3 份简历、JD/追问/导入预览/草稿审阅，固定 id/时间戳）；`demo-steps.ts` 18 步定义、`deriveDemoView` 0..18、`prevStepIndex`/`nextStepIndex`；`demo-guide.tsx` 显示「演示模式」「第 x / 18 步」（完成态「演示完成，共 18 步」）、说明、错误提示「请点击高亮的「…」继续」、上一步（第 1 步禁用）、重新开始、退出固定 `/resumes`；`demo-stage.tsx` 每步唯一高亮 + 「点这里」、禁用自由修改；`globals.css` 增加 `.demo-highlight`（品牌色 outline + 脉冲，`prefers-reduced-motion` 下 `animationName: none`）与 `.demo-hotspot-badge`；步数变化用 `scrollIntoView({ block: "nearest", inline: "nearest", behavior: "auto" })` 滚入视区不抢焦点；完成态展示采纳文案、流程摘要与「未调用真实 AI、未扣积分、未写入真实账号数据」。
- **窄屏修复**：`WorkspaceModal` 在 `< lg` 渲染在舞台文档流内、`lg:` 才 `fixed inset-0` 覆盖；**401 修复**：`credits-balance.tsx` 的 `load` 开头 `if (getSession() === null) { setLoading(false); return; }`。
- **测试与验证**：`demo-data.ts`/`demo-steps.ts` 只用相对导入 `./demo-data.ts`/`./demo-steps.ts` 与 `import type`，用 `node --experimental-strip-types` 运行 `demo-steps.test.ts`（17 项）；`resume-export.test.ts`（10 项）；前端 lint/tsc/build 通过（8 条静态路由含 `/demo`）；真实 Edge（Playwright）QA 381/381（含 1440×900 与 375×812 走完 18 步、离线走通、业务 `/api` 0、下载 0、打印 0、存储无业务写入）；独立只读代码审查与规格一致性检查；`npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org` 0 漏洞。
- **规格同步**：脚本新建 `.viberigor/specs/demo-mode/spec.md`（8 需求/27 场景），合并 `resume-management`（7/29）、`user-auth`（10/45）、`resume-export`（9/35）、`core-workspace`（6/21）、`resume-library`（14/55）、`resume-editor`（16/68）、`workspace-ai`（13/69）；自检 `SPEC_SELF_CHECK_OK`；两处有意改写（`user-auth` 注册成功进用户中心、`resume-library` 切换快照入口）在报告标注；同步 `README.md`、`项目说明文档.md`、`architecture.md`；`backend/API.md` 未改（后端接口与 `format` 枚举无变化）。

## 验证证据

- 前端静态检查：`npm run lint` 0 错误 0 警告、`npx tsc --noEmit` 0 错误、`npm run build` 通过并输出 8 条静态路由（`/`、`/_not-found`、`/admin/accounts`、`/demo`、`/login`、`/register`、`/resumes`、`/workspace`）。
- 纯函数测试：`demo-steps.test.ts` 17 passed；`resume-export.test.ts` 10 passed；其余 8 个前端测试文件通过；`plain-text-to-source.test.ts` 为历史失败（缺 fixture `backend/data/resumes/user_1798036151206_c5n1pm.json`）。
- 真实浏览器 QA（临时 PG 18.6 + 后端 uvicorn 8000 + `frontend/dist` 静态服务 3000，Edge 1440×900 / 375×812）：381/381 通过，0 失败；演示全程业务 `/api` 0、下载 0、`window.print` 0、存储无业务写入；拦截后端请求后 18 步仍走通；375px 各步与完成态无页面级横向溢出。
- 依赖审计：`npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org` → `found 0 vulnerabilities`；后端 diff 为空。
- 规格同步自检：8 份正式规格 `SPEC_SELF_CHECK_OK`（无 delta 标题、唯一 `## Requirements`、修改/新增块与增量逐字节一致、未提及块逐字节不变且顺序不变、无 `\ufffd`）；`resume-editor` 遗留块仅记录不阻断。
- 提交信息检查：`tools/check-commit-msg.sh --range 2ba6ec2..HEAD` 退出 0。

## 预防

- 演示/演示类只读模式一律独立页面 + 纯函数派生步骤与视图，预置数据模块禁止导入 `apiClient`/存储，验收必须断言“业务 `/api` 0、下载 0、打印 0、存储无业务写入”。
- 模态框与始终可用的引导栏/浮层共存时，窄屏优先文档流渲染而不是叠加 `fixed` 层；高亮引导不得遮挡当前步骤目标（375px 必须实测点击目标）。
- 客户端会话门内的共享组件（余额等）发请求前先检查会话，避免未登录页面产生必然 401 噪声。
- PNG/打印等导出能力以离屏真实预览 + 共享纯函数工具实现，不新增后端接口/枚举；长图导出保留像素比降级与错误归一，并验证高度覆盖完整内容。
- 前端纯函数测试继续用 `node --experimental-strip-types` + 相对 `.ts` 导入与 `import type`，保持无 DOM/无存储依赖可独立运行。
- 规格同步后运行自检脚本核对结构与保留，有意改写的旧场景写入同步报告白名单；历史遗留非规范需求块不在范围内保持原样并说明。
