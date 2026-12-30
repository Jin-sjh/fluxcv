# Tasks

## 1. 导出共享工具与 PNG 基础设施

- [x] 1.1 抽出共享导出纯函数与下载辅助并补单测
  - Files: `frontend/src/lib/resume-export.ts`（新建）、`frontend/src/lib/resume-export.test.ts`（新建）
  - Steps: 先写 `node:assert/strict` 风格测试覆盖：`safeFilename(title, resumeId)` 去掉 `\ / : * ? " < > |`、去首尾空白、保留中文标题、净化后为空回退 `resume-<resumeId>`；`.md`/`.txt`/`.png` 文件名与 MIME（`text/markdown;charset=utf-8`、`text/plain;charset=utf-8`、`image/png`）；`computePixelRatio(height, maxCanvasHeight)` 默认返回 2、`height * 2` 超过阈值时返回 1、短内容保持 2。再实现 `frontend/src/lib/resume-export.ts` 的纯函数与浏览器下载辅助 `downloadText`/`downloadBlob`（仅在调用时访问 DOM，供编辑页与后续导出复用），删除编辑页内联重复实现留到 3.2。运行测试与静态检查。
  - Verify: `cd frontend && node --experimental-strip-types src/lib/resume-export.test.ts` 全部 PASS；`npx tsc --noEmit`、`npm run lint` 通过
- [x] 1.2 引入 `html-to-image` 并实现 PNG 长图捕获封装
  - Files: `frontend/package.json`、`frontend/package-lock.json`、`frontend/src/lib/resume-export.ts`、`frontend/src/lib/resume-export.test.ts`
  - Steps: 在 `frontend` 安装固定版本的 `html-to-image`（MIT）并更新锁文件；在 `resume-export.ts` 增加 `captureResumePng(node, options)`：仅在被调用时动态 `import("html-to-image")`，等待 `document.fonts?.ready` 与节点内图片 `decode()`/`complete`（带超时兜底），再等两帧布局稳定；读取节点宽度与 `scrollHeight`，用 `computePixelRatio` 决定像素比，调用 `toBlob(node, { pixelRatio, backgroundColor: "#ffffff", width, height })`，返回空或抛错统一转为可读错误（如「PNG 导出失败，请稍后重试」），成功返回 Blob 供调用方下载并回收 URL。测试补充错误归一与像素比/文件名用例，不测真实浏览器绘制。
  - Verify: `cd frontend && npm ls html-to-image` 已安装；`npm audit --omit=dev --audit-level=high` 无新增高危；`node --experimental-strip-types src/lib/resume-export.test.ts` PASS；`npx tsc --noEmit`、`npm run lint`、`npm run build` 通过
  - Depends on: 1.1

## 2. 用户中心与登录注册默认落地

- [x] 2.1 原地把 `/resumes` 升级为「用户中心」
  - Files: `frontend/src/app/resumes/page.tsx`
  - Steps: 保留全部既有简历列表逻辑与场景（加载、空态、失败重试、刷新、新建、重命名、标记已投递、标记已淘汰、复制、删除确认、操作中禁用、错误提示、`SessionGate`）；页面标题改为「用户中心」，header 保留「返回编辑」、标题、简历数量与「新建简历」，移除 header 的 `LogoutButton`；按 D1 新增两栏卡片：账号信息卡（`getUser()?.username`、复用 `<CreditsBalance />`、`<ChangePasswordButton />`、`<LogoutButton />`）与「演示使用」卡（`<Link href="/demo">进入演示</Link>`）；「全部简历」卡片及其操作原样保留在其下方，窄屏纵向堆叠。
  - Verify: `cd frontend && npm run lint`、`npx tsc --noEmit`、`npm run build` 通过；临时 `next dev` 检查 `/resumes` 显示「用户中心」、用户名、积分余额（普通账号余额/演示账号免扣/失败重试）、修改密码弹窗与改密后回登录页、登出回登录页、「进入演示」跳 `/demo`、原列表全部操作保持，375px 无页面级横向溢出
- [x] 2.2 登录与注册无 `next` 时默认回到 `/resumes`
  - Files: `frontend/src/app/login/page.tsx`、`frontend/src/app/register/page.tsx`
  - Steps: 将两页的 `safeNext` 默认返回值、`readNextParam` 的无 `window` 回退值与 `next` 初始 state 从 `/workspace` 改为 `/resumes`；保留非法 `//evil` 与 `https://...` 回退 `/resumes`；把登录↔注册互跳条件从 `next === "/workspace"` 改为 `next === "/resumes"`，其它 `next` 原样编码携带；保留登录/注册成功保存会话、清除 `fluxcv_current_user`、错误内联与 429 保留输入逻辑。
  - Verify: `cd frontend && npm run lint`、`npx tsc --noEmit`、`npm run build` 通过；浏览器检查无 `next` 的登录与注册成功落 `/resumes` 并显示「用户中心」；`?next=/workspace%3Fresume_id%3Dxxx` 与 `?next=/demo` 登录/注册后回原深链；`?next=//evil` 回 `/resumes`；互跳链接保留 `next` 且无 `next` 时指向 `/register` 与 `/login`
  - Depends on: 2.1

## 3. 工作区顶部导出菜单与导出页签清理

- [x] 3.1 新增编辑页顶部「导出」下拉菜单并接入四格式导出与离屏渲染
  - Files: `frontend/src/app/workspace/export-menu.tsx`（新建）、`frontend/src/app/workspace/resume-editor.tsx`、`frontend/src/app/globals.css`
  - Steps: 基于 `@radix-ui/react-popover` 实现 `ExportMenu`：触发按钮文案「导出」带下拉指示，支持 Esc、点击外部与选中项后收起；菜单项按 D3 固定标签「Markdown (.md)」「Markdown (.txt)」「PDF（打印另存）」「PNG 长图 (.png)」并调用 `onSelect("markdown" | "text" | "pdf" | "png")`；导出进行中禁用并显示“导出中…”。在 `ResumeEditor` 顶部用 `<ExportMenu>` 替换原「导出 .md」单按钮，移除组件内重复的 `safeFilename`/`downloadText` 改为使用 `@/lib/resume-export`；实现 `handleExport(format)`：`.md` 用 `apiClient` 取 `format=markup`、`.txt` 取 `format=text` 并按净化标题下载；PDF 用 `format=markup` 经 `parseResumeSource` 解析为 `ResumeDocument` 后在编辑页内离屏 `.fluxcv-print-root` 渲染隐藏 `<h1 className="fluxcv-print-title">{title}</h1>` 与 `<ResumePreview document styleSettings={DEFAULT_RESUME_STYLE} />`，一帧/字体就绪后调用 `window.print()`，取消保持状态不变，调用后清理；PNG 用 `format=markup` 解析后在离屏 `.fluxcv-png-root` 渲染同一 `ResumePreview`（不显示打印标题）并调用 `captureResumePng` 下载 `<safeFilename(title, resumeId)>.png`；所有导出只读已保存快照、不含未保存源码，统一显示成功消息或可读错误且任一格式失败不影响其它格式，组件卸载清理离屏节点与异步 setState；`globals.css` 增加 `.fluxcv-png-root` 离屏样式（`position: fixed; left: -10000px; top: 0; width: 210mm; background: #ffffff; pointer-events: none`，内部预览 `min-height: 0`、去阴影/描边）并在 `@media print` 隐藏它，保留既有 `.fluxcv-print-root` 打印规则。
  - Verify: `cd frontend && npm run lint`、`npx tsc --noEmit`、`npm run build` 通过；浏览器对当前简历依次验证：顶部「导出」菜单四项标签与 Esc/点击外部收起、`.md` 内容与 `format=markup` 一致、`.txt` 与 `format=text` 一致、PDF 打印媒体只显示简历且取消无报错、PNG 下载单张白底完整长图且文件名同净化标题、只读快照可导出、未保存修改不进入导出、接口或 PNG 捕获失败显示可读错误且不影响其他格式
  - Depends on: 1.1, 1.2
- [x] 3.2 移除工作区导出页签、ExportPanel 与旧打印根
  - Files: `frontend/src/app/workspace/page.tsx`、`frontend/src/app/workspace/export-panel.tsx`（删除）
  - Steps: 从 `TabKey`、`TAB_KEYS`、`LegacyTabKey`、`LEGACY_TABS` 中移除 `export`；删除 `TabsContent value="export"`、`ExportPanel` 引入、`printDoc`/`printTitle` 状态及 `DialogPortal` 内的 `.fluxcv-print-root` 渲染（确认编辑页的离屏根已接管打印）；保留 `overview/profile/entry/ai/select/snapshot` 的展开定位、常驻挂载、状态冻结、`tab` 同步与未知值收起；确认 `?tab=export` 与未知 tab 一样不展开模态框、点击「功能」时打开当前一级入口并写回合法 `tab`；删除 `export-panel.tsx`。
  - Verify: `cd frontend && npm run lint`、`npx tsc --noEmit`、`npm run build` 通过；浏览器检查 `/workspace?tab=export` 模态框不展开且无报错、`?tab=profile|entry|select|snapshot` 定位、面板状态冻结与地址栏同步、无 AI 时只显示「简历信息库」「快照」两个入口、AI 可用时显示「简历信息库」「AI 增强」「快照」且无「导出」入口
  - Depends on: 3.1

## 4. 独立演示页 `/demo`

- [x] 4.1 演示预置数据、18 步定义与派生视图纯函数
  - Files: `frontend/src/app/demo/demo-data.ts`（新建）、`frontend/src/app/demo/demo-steps.ts`（新建）、`frontend/src/app/demo/demo-steps.test.ts`（新建）
  - Steps: 参考 `fluxcv-demo.html` 与设计 D7 整理类型化只读常量：张明档案（南京大学计算机硕士、东南大学软件本科）、6 个预置项目与 18 个经历点（含 `pt-01`、`pt-02`）、3 份简历摘要与完整快照源码、字节跳动算法 JD、追问与补全经历点、示例简历「李雷 · 算法工程师.pdf」解析预览、草稿审阅原句与建议，使用固定 id 与时间戳，不引入 `apiClient` 或 `localStorage`；定义 18 步数组（索引 0..17 对应第 1..18 步：`targetId`、标题、操作说明、目标按钮文案、`hint` 名称）与 `deriveDemoView(stepIndex)` 纯函数（0..18，18 为完成态）及 `prevStepIndex`/`nextStepIndex` 辅助；先写测试断言：步骤数 18、每步 `targetId` 唯一且非空、第 1 步不可再上一步、`deriveDemoView` 在每个阈值后的模态框开关/tab、勾选点、快照存在与查看态、导出菜单与提示、AI section 与预设结果正确、回退与重新开始清空派生结果、完成态保持。
  - Verify: `cd frontend && node --experimental-strip-types src/app/demo/demo-steps.test.ts` 全部 PASS；`npx tsc --noEmit`、`npm run lint` 通过
- [ ] 4.2 演示页引导面板、舞台与页面装配（零副作用隔离）
  - Files: `frontend/src/app/demo/demo-guide.tsx`（新建）、`frontend/src/app/demo/demo-stage.tsx`（新建）、`frontend/src/app/demo/page.tsx`（新建）
  - Steps: 实现引导面板：`演示模式` 标识、进度「第 x / 18 步」与完成态「演示完成，共 18 步」、当前步骤标题与操作说明、`aria-live="polite"` 提示区、错误点击提示文本、常驻「上一步」（第 1 步禁用）「重新开始」「退出演示」（`<Link href="/resumes">`）；提供高亮辅助（`data-demo-target="<id>"`、当前步骤 `data-demo-active`、品牌色 ring + 脉冲动画 + 可见文字徽标「点这里」、步骤变化时把当前目标滚入可视区域且不抢焦点）与统一禁用控件样式（`disabled`、`aria-disabled`、置灰不可聚焦）。`demo-stage.tsx` 按 `deriveDemoView(stepIndex)` 渲染各阶段仿真实界面：简历列表（3 份预置，仅第 1 份「编辑」在步骤 1 高亮）、工作区编辑页（禁用表单/源码 + `ResumePreview` A4 预览 + 顶部「功能」「导出」）、功能模态框（仅「简历信息库」「AI 增强」「快照」一级入口，无导出页签；「快照」面板含 1 个已选点、禁用表单、「创建快照」与卡片「查看快照」）、信息库（张明人设/6 项目/点列表，`pt-01` 在步骤 3 可勾选，底部已选计数，其余勾选与自由修改禁用）、导出菜单（四项，仅 PNG 在步骤 8 高亮，点击仅显示预设提示、不下载不打印）、AI 主窗口（左对话与四个快捷入口、禁用统一输入框、右欢迎态与 JD/追问/导入/草稿审阅预设结果、预设回答/示例简历导入/采纳建议按钮）与完成态摘要；所有输入/文本域/选择框/文件选择/编辑/删除/新增/保存控件 `disabled`；非高亮但可点击的导航、页签、快捷入口、其他导出项点击只设 `hint` 提示「请点击高亮的「…」继续」而不改 `stepIndex`；`page.tsx` 用 `<SessionGate>` 包裹，仅 `useState(stepIndex, hint)`，绝不导入/调用 `apiClient`、不调用 `window.print` 或真实下载、不向 `localStorage`/`sessionStorage` 写入业务键，刷新即回第 1 步；点击高亮只 `setStepIndex(i + 1)` 并清提示，上一步 `max(0, i - 1)`、重新开始 `0`、退出 `<Link href="/resumes">`；完成态展示审阅采纳文案、流程摘要与「未调用真实 AI、未扣积分、未写入真实账号数据」说明并自动滚动到完成说明；按 D8 实现桌面左侧固定引导栏 + 右侧舞台、窄屏上方引导卡 + 下方舞台。
  - Verify: `cd frontend && npm run lint`、`npx tsc --noEmit`、`npm run build` 通过且静态导出 8 条路由含 `/demo`；浏览器按 D7 逐步点对 18 步核对每步预设结果、唯一高亮带「点这里」且滚入可视区、点错/非高亮不推进出提示、禁用控件无效果、上一步/重新开始/退出/刷新重置、完成态自动滚动到说明、未登录跳 `/login?next=%2Fdemo` 并回跳；Network 无任何业务 `/api` 请求、无真实下载/打印、localStorage/sessionStorage 无业务写入；后端/LLM 不可用时本地已有会话仍可完整走通；键盘 Tab 与 `aria-live` 可读、375px 无页面级横向溢出
  - Depends on: 4.1

## 5. 端到端检查

- [ ] 5.1 静态检查、前端单测与构建完整执行一遍
  - Files: 无（仅运行命令；发现问题回到对应任务修复）
  - Steps: 在 `frontend` 依次运行 `npm run lint`、`npx tsc --noEmit`、全部 `node --experimental-strip-types src/**/*.test.ts`（含新增 `src/lib/resume-export.test.ts`、`src/app/demo/demo-steps.test.ts` 与既有 `api-base`、`ai-*`、`plain-text-to-source` 等，已知失败按基线区分）、`npm run build`、`npm audit --omit=dev --audit-level=high`；确认构建输出 8 条静态路由含 `/demo`、`frontend/dist` 不纳入提交、`git diff --stat backend` 为空。
  - Verify: 上述命令全部通过并记录输出；`git status --short` 无 `frontend/dist` 与临时文件；无后端、数据库或配置改动
- [ ] 5.2 真实浏览器端到端走查并记录验证证据
  - Files: `.viberigor/changes/user-center-demo/verification.md`（记录走查证据）
  - Steps: 使用 Edge 单实例按用户路径走查（先清理 :3000 遗留 `next dev`，不同时运行 `next dev` 与 `npm run build`）：登录/注册默认落地 `/resumes` 与 `?next=` 深链/非法 next/互跳；用户中心标题、用户名、积分（普通/演示账号）、修改密码、登出、演示入口与全部原简历操作回归；编辑页顶部「导出」四格式（`.md`/`.txt` 内容与响应一致、PDF 打印媒体只显示简历且取消无报错、PNG 单张完整长图白底 A4 宽文件名同标题、只读快照可导出、未保存修改不进入、接口/捕获失败提示且不影响其它格式）；工作区 `?tab=export` 不展开、其它 `?tab=` 与状态冻结回归、模态框无导出页签；`/demo` 18 步全流程、点错/非高亮不推进、禁用、上一步/重新开始/刷新/退出、完成态、未登录回跳、Network 无业务 `/api`、无下载/打印、存储无业务写入、后端不可用时走通、键盘/`aria-live`/375px 无溢出；把每条结果与观察证据写入 `verification.md`，发现缺陷回到对应任务修复后重跑相关检查。
  - Verify: `verification.md` 中 proposal 的 9 条验收条件与 design 回归项逐条有实际操作/命令证据且全部通过或明确记录非本任务项
  - Depends on: 2.1, 2.2, 3.2, 4.2
