# Design

## Context

本变更涉及四块前端改造，现状事实如下：

- **用户中心（原「我的简历」）**：`frontend/src/app/resumes/page.tsx` 由 `SessionGate` 包裹，标题为「我的简历」，顶部有「返回编辑」「新建简历」与 `LogoutButton`；页面主体是简历列表、新建/重命名/投递/淘汰/复制/删除、加载/空态/重试与操作提示，全部读写走后端会话接口。当前没有账号信息区、积分展示或演示入口。`components/credits-balance.tsx` 已有挂载/聚焦/可见/事件/手动刷新与失败重试，`components/change-password.tsx` 已有改密弹窗（成功后清会话回登录页），`components/session-gate.tsx` 的 `LogoutButton` 登出后回登录页，三者可以直接复用。
- **登录/注册默认落地**：`frontend/src/app/login/page.tsx:21-44` 与 `register/page.tsx:21-44` 的 `safeNext` 在缺少同站 `?next=` 时返回 `/workspace`，两份页面用 `next === "/workspace"` 判断是否在登录/注册互链上携带 `next`。`SessionGate` 未登录时把当前 `pathname + search` 编码成 `/login?next=...`（`session-gate.tsx:10-13`），所以深链回跳机制已经存在，只需改默认值。
- **工作区导出**：`frontend/src/app/workspace/page.tsx:53-69` 的 `TabKey`/`TAB_KEYS`/`LEGACY_TABS` 含 `export`，`TabsContent value="export"` 渲染 `frontend/src/app/workspace/export-panel.tsx`（列出每份快照的 md/txt/PDF 按钮）；`resume-editor.tsx:468-483,582-591` 顶部只有一个「导出 .md」按钮，只请求 `format=markup`。`safeFilename` 与 `downloadText` 在两个文件里各有一份。打印根节点 `.fluxcv-print-root` 目前放在工作区模态框的 `DialogPortal` 内（`workspace/page.tsx:750-755`），只有 `modalMounted` 才存在；导出入口迁到编辑页顶部后必须把它移出模态框。`globals.css:99-138` 定义了 `.fluxcv-print-root { display: none }`、`@page { size: A4; margin: 0 }` 与 `@media print` 下的可见性/分页规则。`components/resume-preview.tsx` 的根节点 `[data-resume-preview="true"]` 固定 `width: 210mm`、`minHeight: 297mm`、`padding: 16mm`，内容用内联颜色/字号/主题色变量，Logo 是普通 `<img>`（内置 `/company-logos/*` 同源、上传地址为后端 `CORSMiddleware` 下的 `/uploads/logos/*`、源码也允许用户填外链）。`frontend/package.json` 当前没有任何 DOM 截图库，但已安装 `@radix-ui/react-popover`。后端 `GET /api/resumes/{user_id}/{resume_id}/export` 仍只接受 `format=markup|text`，`format=pdf` 返回 422，本次不改。
- **演示参考**：根目录 `fluxcv-demo.html` 是之前的单文件原型，带一套脱敏预置数据（张明的档案、6 个项目、18 个经历点、3 份简历与字节跳动 JD 文本），但它有自己的一套 localStorage 账号与交互，AI 面板未完整接线，不能直接嵌入或照搬其运行逻辑；只把预置人设/项目/点/简历/快照当作数据蓝本，迁成类型化的只读模块。
- **相关归档经验与规避**：
  - `archive/2026-12-24-workspace-modal-unified-nav/knowledge.md`：`forceMount` 下 `TabsContent` 必须显式写 `hidden`；关闭走统一 `closeModal`；Radix `DialogContent` 缺 `DialogDescription` 会打 warning，需 `aria-describedby={undefined}`；QA 要同时监听 console warning。本次删除导出页签时保持这些规则，只改 `TAB_KEYS` 与入口标签，不动模态框关闭与滚动保留逻辑。
  - `archive/2026-12-22-user-auth/knowledge.md`：本机浏览器自动化用 Edge headless（venv playwright 的 chromium build 不匹配）；走查前清理遗留 `next dev`/`:3000` 进程；`next build` 与 `next dev` 不能并行（共写 `frontend/dist`）；后端接口用 `Invoke-RestMethod` 发 JSON。阶段 4/5 的浏览器 QA 与构建按此执行。
  - `archive/2026-12-22-unified-library-panel/knowledge.md`：不要存“打开时实体对象快照”；演示页用 `stepIndex` 一次性派生全部视图状态，不保存会与数据源脱节的对象副本；走查断言按 fixture 副作用排序。
  - `archive/2026-12-29-credits-billing/knowledge.md`：余额展示通过既有 `CreditsBalance` 与 `CREDITS_CHANGED_EVENT`，不另写轮询；演示页不得调用 `apiClient`，自然满足零扣费。用户中心复用 `ChangePasswordButton`、`LogoutButton` 与 `CreditsBalance`，不复制逻辑。

## Goals / Non-Goals

**Goals:**

- `/resumes` 原地成为「用户中心」，保留全部简历管理行为，同时集中展示用户名、积分余额、修改密码、登出与「演示使用」入口。
- 登录/注册在没有 `?next=` 时默认落到 `/resumes`；带同站 `?next=` 的深链（含 `/workspace?resume_id=...`、`/demo`）保持原样回跳。
- 新增 `/demo` 独立演示页：纯前端预置数据、0 个业务 `/api` 请求、0 真实 AI/积分/账号数据写入，18 步确定性引导 + 高亮唯一控件 + 禁止自由修改 + 预设结果 + 上一步/重新开始/退出演示。
- 工作区顶部「导出」下拉菜单承接当前打开简历的 md / txt / PDF / PNG 四种导出；删除模态框导出页签、`ExportPanel` 与 `?tab=export` 行为；PNG 生成单张完整长图（A4 宽度、高度随内容）。
- 规格与文档同步更新，不改动后端、数据库、部署配置或 API 契约。

**Non-Goals:**

- 不在演示页模拟注册/登录、修改密码、积分、账号管理等页面；演示不写真实简历/点库/快照，也不产生真实下载或打印。
- 不新增后端导出格式、PDF 生成库或打印服务；PDF 继续走浏览器打印另存。
- 不重做工作区模态框的信息库/AI/快照面板，不恢复「简历信息库」拆散多层入口，不改 AI 增强行为与 LLM 可用性判断。
- 不把演示页做成真实工作区的可操作副本或可输入沙盒；不持久化演示进度（刷新即回到第 1 步）。
- 不修复历史遗留的 375px 溢出等无关问题（需要时记入 `.viberigor/issues.md`）。

## Impact Analysis

- **Direct changes**：
  - `frontend/src/app/resumes/page.tsx`：标题改「用户中心」，新增账号信息卡（用户名、`CreditsBalance`、`ChangePasswordButton`、`LogoutButton`）与「演示使用」卡（进入 `/demo`）；登出从顶部 header 迁入账号卡，header 保留返回编辑/标题/数量/新建简历；现有列表状态、提示、弹窗与请求逻辑不改。
  - `frontend/src/app/login/page.tsx`、`frontend/src/app/register/page.tsx`：`safeNext` 缺省值、`readNextParam` 的 SSR 回退、`next` 初始值与登录/注册互链判断从 `/workspace` 改为 `/resumes`。
  - 新增 `frontend/src/app/demo/`：`page.tsx`（`SessionGate` + 演示壳）、`demo-data.ts`（只读预置人设/项目/点/简历/快照/JD/导入预览/审阅建议）、`demo-steps.ts`（18 步定义与纯函数 `deriveDemoView(stepIndex)`）、`demo-guide.tsx`（步骤面板与上一步/重新开始/退出）、`demo-stage.tsx`（按派生视图渲染简历列表/工作区/模态框/导出菜单/AI 主窗口/完成页）及必要的局部子组件。
  - 新增 `frontend/src/app/workspace/export-menu.tsx`：基于已安装的 `@radix-ui/react-popover` 实现「导出」下拉菜单（Markdown (.md)、纯文本 (.txt)、PDF（打印另存）、PNG 长图 (.png)）。
  - 新增 `frontend/src/lib/resume-export.ts`：`safeFilename`、文本/Blob 下载、`captureResumePng`（动态加载 `html-to-image`、等待字体/图片、自适应像素比、错误归一化）。
  - 修改 `frontend/src/app/workspace/resume-editor.tsx`：顶部按钮替换为 `ExportMenu`；`handleExport` 扩展为四种动作（md/txt/PDF/PNG）；在编辑器内挂载离屏渲染根，统一打印/截图；移除重复的 `safeFilename`/`downloadText`、原单格式导出逻辑。
  - 修改 `frontend/src/app/workspace/page.tsx`：从 `TabKey`/`TAB_KEYS`/`LEGACY_TABS` 去掉 `export`；移除 `ExportPanel` 引入与 `TabsContent value="export"`、打印状态与 `DialogPortal` 内的打印根；清理不再使用的导入（`Download`、`ExportPanel`、`ResumePreview` 等），其余信息库/AI/快照逻辑与 `?tab=` 行为不变。
  - 删除 `frontend/src/app/workspace/export-panel.tsx`。
  - 修改 `frontend/src/app/globals.css`：`.fluxcv-print-root` 改为离屏但参与布局（`position: fixed; left: -10000px; top: 0; width: 210mm; background: #fff; pointer-events: none;`，不再 `display: none`）；`@media print` 用 `body > *:not(.fluxcv-print-root) { display: none !important; }` 只保留 portal 到 `body` 顶层的打印根，避免原 `visibility: hidden` 保留整页布局产生空白页；新增 `.fluxcv-png-root [data-resume-preview="true"] { min-height: 0; box-shadow: none !important; }` 与演示高亮/脉冲样式（`demo-highlight` 等）。
  - 修改 `frontend/package.json` 与 `frontend/package-lock.json`：新增 `html-to-image`（MIT，实现时锁定精确版本并审计）；无其他依赖。
  - 不改 `components/resume-preview.tsx`、`components/session-gate.tsx`、`change-password.tsx` 的行为；`credits-balance.tsx` 仅增加无会话时不发起余额请求的守卫，展示与刷新行为不变；`types/index.ts` 的 `ExportFormat` 仍为 `"markup" | "text"`。
  - 规格与文档：阶段 3 新建 `demo-mode` 规格，修改 `resume-management`、`user-auth`、`resume-export`、`core-workspace`、`resume-library`、`resume-editor`、`workspace-ai` 七份；阶段 6 更新 `README.md`、`项目说明文档.md` 的页面与导出描述。
- **Upstream / downstream and interfaces**：
  - 后端接口契约零改动：导出仍用 `GET .../export?format=markup|text`，账号/积分/会话接口不变；PDF 仍由浏览器打印，`format=pdf` 仍 422。
  - `ExportFormat` 与 `api-client.exportResumeSnapshot` 签名不变；新增动作枚举只在前端局部定义。
  - `LoginPage`/`RegisterPage` 的 `?next=` 接受规则不变（同站绝对路径、`//` 拒绝），只是缺省值与互链判断改变。
  - `session-gate` 的 `loginTarget` 不变，`/demo` 复用后自然受保护。
  - 工作区 URL `?tab=` 合法值减少一个（`export` 变未知值），其余键不变。
  - 静态导出路由由 7 条增至 8 条：`/`、`/_not-found`、`/admin/accounts`、`/demo`、`/login`、`/register`、`/resumes`、`/workspace`。
- **Existing data and state**：
  - 无数据库/后端数据/环境变量/部署变更。
  - 浏览器侧：登录/注册仍只写 `fluxcv_session` 并清废弃键；演示页不写 localStorage/sessionStorage；用户中心只读会话用户名、积分余额（`GET /api/credits/balance` 走既有钱包开立语义）与简历列表；已有下载文件不受影响。
  - 旧书签 `?tab=export`：页面正常加载，模态框不展开，无报错；用户可通过顶部导出菜单完成导出。

## Decisions

### D1：用户中心原地扩展，登出只留在账号信息卡

- 保留 `/resumes` 路由与 `ResumesContent` 的列表状态机、请求、`SessionGate` 包裹。页面结构改为：header（返回编辑、标题「用户中心」、简历数量、右侧「新建简历」）→ 顶部两栏卡片（桌面并排、窄屏堆叠）：「账号信息」与「演示使用」→ 原有「全部简历」卡片（标题、说明、刷新按钮与列表全部操作保持原样）。
- 「账号信息」卡：显示 `getUser()?.username`（SessionGate 保证已登录，读不到时显示「—」）；复用 `<CreditsBalance />`（自带读取、刷新、失败重试、演示账号「免扣」徽标）；放置 `<ChangePasswordButton />` 与 `<LogoutButton />`。
- `LogoutButton` 从 header 移到账号卡，避免重复入口；header 的登出不再是必需，但登出能力仍在页面首屏。原有创建/操作错误与成功提示仍保留在列表上方，不因卡片插入改变出现顺序（`createError`/`actionMessage`/`actionError` 的渲染位置随「全部简历」卡上方）。
- 「演示使用」卡：说明「使用预置数据跟随引导体验完整流程，不消耗积分、不调用真实 AI」+ 按钮 `<Link href="/demo">进入演示</Link>`（主按钮样式）。不增加任何演示相关 API 请求。
- 放弃方案：把用户中心拆成新路由或新页签。原因是用户已确认原地扩展 `/resumes`，且登录默认落地与既有链接都指向它；拆路由会造成重复入口和规格分叉。

### D2：登录/注册默认落地 `/resumes`，深链优先

- 两页把缺省常量统一改为 `"/resumes"`：`safeNext` 回退、`readNextParam` 的 `typeof window` 回退、`useState(next)` 初值；登录页到注册页、注册页到登录页的链接条件从 `next === "/workspace"` 改为 `next === "/resumes"`（这样显式 `?next=/workspace`、`?next=/demo` 或简历深链会被保留传递，而默认落地不再携带多余参数）。
- 校验规则、错误内联、429 保留输入、成功写会话与清旧键、`SessionGate` 行为全部不变。未登录访问 `/demo`：`SessionGate` 跳 `/login?next=%2Fdemo`，登录/注册后按 `safeNext` 回到 `/demo`；访问 `/resumes` 同理回到 `/resumes`。
- `LogoutButton` 与改密成功仍回 `/login`（不带 `next`），下一次登录默认落 `/resumes`。

### D3：导出入口统一到编辑页顶部，打印/截图根移出模态框

- 在 `ResumeEditor` 顶部原来的「导出 .md」位置放置 `ExportMenu`，触发按钮文案「导出」（带 Download 图标与下拉指示，`aria-expanded`，导出中显示「导出中…」并禁用菜单项）。菜单项固定顺序：Markdown (.md)、纯文本 (.txt)、PDF（打印另存）、PNG 长图 (.png)。菜单用 `@radix-ui/react-popover`（项目已安装）管理定位、外部点击与 Esc，选中后关闭；不新增 UI 依赖。
- 导出目标固定为 `ResumeEditor` 当前打开的 `snapshot`（`userId` + `resumeId`）；只读状态（已投递/已淘汰）仍可导出；导出内容以服务端快照为准（未保存的编辑修改不进入导出，保持既有「导出只读快照冻结内容」语义，不给导出加自动保存）。
- 删除 `ExportPanel` 与工作区「导出」页签；打印根从 `workspace/page.tsx` 的 `DialogPortal` 迁到 `ResumeEditor` 内按需渲染（仅导出期间挂载）的离屏根，且用 `createPortal` 挂到 `document.body` 顶层（PNG 根留在编辑页内），不再依赖模态框生命周期，解决原来模态框从未打开时打印根不存在的问题。
- 导出组件拆分：
  - `export-menu.tsx` 只负责菜单 UI 与选择回调（`busyAction` 禁用）；
  - `resume-export.ts` 提供 `safeFilename`/`downloadBlob`/`downloadText`/`captureResumePng` 等可单测纯逻辑；
  - `ResumeEditor` 持有 `exporting`、`exportError`、`exportMessage` 与 `exportRender` 状态，继续用现有提示条展示错误/成功，不改动其它状态。
- Markdown / 纯文本：分别请求 `format=markup` / `format=text`，文件名 `${safeFilename(snapshot.title, resumeId)}.md|.txt`，MIME 与现有 `ExportPanel` 一致（`text/markdown;charset=utf-8` / `text/plain;charset=utf-8`），下载逻辑从 `ExportPanel` 迁移。
- PDF：请求 `format=markup` → `parseResumeSource` → 渲染 portal 到 `body` 顶层的离屏打印根（`ResumePreview` + `DEFAULT_RESUME_STYLE` + 隐藏的 `.fluxcv-print-title`），effect 临时把 `document.title` 设为 `${safeFilename}.pdf`，下一帧调用 `window.print()`（抛错时显示可读错误并复位状态），`afterprint` 或 5 秒兜底恢复原标题；取消打印不报错、不改状态。沿用既有打印 CSS 并改为 `display:none` 隐藏其余 `body` 子节点，不新增 PDF 依赖。
- 放弃方案：把导出菜单继续放在模态框或新增后端 `/export?format=png`。前者违背用户「顶部统一导出、仅当前简历」的要求并保留列表式界面；后者扩大后端契约与图片生成依赖，用户已明确纯前端生成。

### D4：PNG 用 `html-to-image` 离屏捕获真实预览，自适应像素比保证完整长图

- 采用纯前端库 `html-to-image`（MIT，`toBlob`，SVG `foreignObject` 渲染真实 DOM），动态 `import("html-to-image")` 仅在用户点 PNG 时加载，不进主包；在 `resume-export.ts` 中单点封装，后续可替换。放弃另两种方案：
  - 不加依赖手写 SVG `foreignObject` 序列化：需要自己处理全部计算样式、字体、图片内联与浏览器差异，代码量与本 change 不匹配且易漏样式。
  - 用 canvas 逐块重绘简历文档：会与 `ResumePreview` 的排版/字体/主题色产生第二套实现，必然漂移。
  - 页面级 `window.print` 只能出 PDF，不能给用户 PNG 文件。
- 渲染节点：`ExportRenderRoot` 使用真实 `<ResumePreview document={doc} styleSettings={DEFAULT_RESUME_STYLE} />`，保证与预览/打印同源。PNG 模式的根加 `.fluxcv-png-root`：根节点固定宽度 `210mm`（96dpi 下 794 CSS px），覆盖预览的 `min-height: 297mm` 为 `0`、去掉阴影与描边，使图片高度等于内容实际高度（含 16mm 内边距），不会截断也不会因固定 A4 页高留下大片空白。
- 捕获流程：
  1. 请求 `format=markup` → `parseResumeSource` → 设置 `exportRender { mode: "png", doc, title: safeFilename }`；等待组件渲染完成后取预览节点。
  2. 等待 `document.fonts?.ready` 与节点内所有 `<img>` 完成（`decode()`/`complete`，加超时兜底），再等两帧布局稳定，避免字体未就绪或 Logo 缺失。
  3. 取节点宽度与 `scrollHeight`；默认 `pixelRatio = 2`（输出约 1588px 宽，清晰），若 `height * 2` 超过安全阈值（如 16000px）或 2 倍画布总面积超过 16,000,000 像素（低于 Safari/移动端 canvas 常见上限）则降为 `pixelRatio = 1`，始终保留完整高度，不裁切；`backgroundColor: "#ffffff"`，避免透明底。
  4. `toBlob(node, options)` 得到 PNG Blob → `URL.createObjectURL` 用 `<a download="${safeFilename(title, id)}.png">` 下载并回收 URL；成功后提示 `已导出“xxx.png”`，清空离屏节点，解锁菜单。
  5. 任一步失败（接口失败、库加载失败、节点未就绪、`toBlob` 返回空/抛错）统一转为可读 `exportError`（如「PNG 导出失败，请稍后重试」），不影响其它三种格式；组件卸载时取消后续 setState 并清理离屏节点。
- 图片边界：内置 `/company-logos/*` 同源、上传 Logo 走后端 `/uploads/logos/*`（已在 CORS 白名单）；用户源码里任意外链图片若目标站未给 CORS 头，浏览器禁止前端读取像素，可能无法进入 PNG，这是不新增后端代理的前提下的固定限制，记入风险与文档提示。
- 文件名：四种格式都使用同一 `safeFilename(title, resumeId)`（把 `\ / : * ? " < > |` 替换为 `_` 并 trim，沿用既有导出面板的净化规则，空则 `resume-${resumeId}`），PNG 为 `${name}.png`，与简历标题一致。

### D5：工作区删除导出页签，旧 `?tab=export` 按未知值收起

- `TabKey` / `TAB_KEYS` 去掉 `"export"`，`LegacyTabKey` 只剩 `"snapshot"`，`LEGACY_TABS` 只剩快照；删除 `TabsContent value="export"`、`ExportPanel` 引入及 `printDoc`/`printTitle` 状态与打印根。一级入口按 AI 可用性为两组或三组：「简历信息库」「AI 增强」（仅 `aiAvailable`）「快照」。
- 现有 `tabParam` effect 在 `!isTabKey(tabParam)` 时执行 `setModalOpen(false)`；`isTabKey("export")` 变为 false 后，打开 `/workspace?tab=export` 模态框不展开、不报错，其它 tab 键的展开、锚点、滚动位置恢复、状态冻结、Esc/遮罩/关闭按钮与 `tab` 同步行为全部保留。
- 点击「功能」时如果地址栏残留未知 `tab=export`，沿用现有 `else` 分支 `selectTab(activeTab)` 打开当前一级入口（默认 overview）并写回合法 tab。

### D6：演示页独立于工作区，`stepIndex` 单一状态派生全部视图

- 新增 `frontend/src/app/demo/page.tsx`，和 `/resumes`、`/workspace` 一样用 `<SessionGate>` 包裹（只读 localStorage，不请求接口）。页面内绝对不引入/调用 `apiClient`，不读后端 profile/project/point/snapshot/AI/credits 接口，不读写业务 localStorage，不调用 `window.print` 或真实下载。退出演示用 `<Link href="/resumes">`，强制回到用户中心。
- 演示数据放 `demo-data.ts`，取自 `fluxcv-demo.html` 的脱敏预设（张明：南京大学计算机硕士、东南大学软件本科；字节跳动/美团/校企联合/阿里等 6 项目与精简后的经历点；3 份简历摘要；字节跳动算法 JD 与完整快照源码），改成带类型的只读常量（固定时间戳、固定 id），不引用 `fluxcv-demo.html` 文件本身。复用 `ResumePreview`、`parseResumeSource`、`DEFAULT_RESUME_STYLE` 渲染预设快照，节省重复排版实现。
- 状态只有 `stepIndex`（0..18；18 为完成态）与 `hint`（非高亮点击后的引导提示，不参与流程推进）。视图是纯函数 `deriveDemoView(stepIndex)`：根据当前步骤阈值派生场景（简历列表 / 工作区）、模态框开关与当前 tab、勾选点、是否已生成快照、正在查看的快照、导出菜单开关与导出提示、AI 主窗口当前 section（home/jd/gap/import/draft）及右侧预设结果；不存任何可被自由修改的实体状态。点对高亮控件只做 `setStepIndex(i + 1)` 并清提示；上一步 `max(0, i - 1)`；重新开始 `0`；刷新即回第 1 步。
- 演示壳包含顶部/侧边引导面板与主舞台：引导面板显示「演示模式」标识、`第 x / N 步`（完成态显示「演示完成，共 N 步」）、当前步骤标题与操作说明、错误点击提示，以及「上一步」「重新开始」「退出演示」三个常驻控制（上一步在第 1 步禁用）。主舞台按派生视图渲染不同阶段的仿真实界面，所有界面文案、按钮、标签与新导出菜单/无导出页签的模态框保持一致，避免演示与真实产品脱节。
- 放弃方案：给真实 `/workspace` 与 `/resumes` 加 `demo` 开关、注入假 API。那会让真实页面的请求副作用、路由参数、模态框状态与演示流程纠缠，难以证明「零业务请求/零数据写入」，也会把展示用的高亮/禁用逻辑污染到主流程。独立页代价是展示 UI 有精简复刻，但换来完全隔离和确定性。

### D7：演示步骤清单（18 步）与预设结果

舞台模拟「我的简历列表 → 工作区编辑页 → 功能模态框（简历信息库 / 快照 / AI 增强）→ 顶部导出菜单」的真实结构；引导点击的高亮控件带 `data-demo-target="<id>"`，当前步骤唯一高亮。步骤与结果如下：

| # | 舞台 / 目标控件 | 引导说明 | 点对后的预设结果（下一步可见） |
|---|---|---|---|
| 1 | 我的简历列表 / 第 1 份简历的「编辑」 | 浏览预置的 3 份简历，点击高亮「编辑」打开字节跳动校招简历 | 进入工作区，编辑页显示预置简历与 A4 预览（编辑区只读） |
| 2 | 工作区 / 顶部「功能」 | 点击「功能」打开简历信息库与 AI 工具 | 模态框展开，显示「简历信息库」 |
| 3 | 信息库 / 预置点 `pt-01` 的勾选框 | 浏览预置人设、项目与经历点，勾选高亮的这条经历点 | 该点勾选，底部已选条显示「已选 1 条」 |
| 4 | 模态框一级入口 / 「快照」 | 点击「快照」，用已选经历点生成快照 | 切到快照面板，显示当前选择 1 个点与禁用表单 |
| 5 | 快照面板 / 「创建快照」 | 点击「创建快照」，查看预置的生成结果 | 出现快照卡片「2026 届校招-算法工程师-字节跳动」与成功提示「快照已生成（演示：未写入真实数据）」 |
| 6 | 快照卡片 / 「查看快照」 | 点击「查看快照」，在编辑页预览刚生成的简历 | 模态框收起，预览更新为完整预设快照源码，顶部提示正在查看演示快照 |
| 7 | 工作区 / 顶部「导出」 | 点击顶部「导出」，把这份简历导出 | 导出下拉菜单展开（四项：Markdown、纯文本、PDF、PNG），PNG 项成为下一步高亮 |
| 8 | 导出菜单 / 「PNG 长图 (.png)」 | 导出菜单支持四种格式，点击「PNG 长图 (.png)」体验完整长图导出 | 菜单收起，状态提示「已导出“2026 届校招-算法工程师-字节跳动.png”（演示：不产生真实文件）」（保留预设菜单学习） |
| 9 | 工作区 / 顶部「功能」 | 再次点击「功能」打开面板，体验 AI 增强 | 模态框重新展开（保留快照入口状态），准备点击 AI 入口 |
| 10 | 模态框一级入口 / 「AI 增强」 | 点击「AI 增强」，进入统一 AI 助手窗口 | 切到 AI 主窗口：左侧预设对话与四个快捷入口（解析 JD / 补充项目细节 / 导入简历 / 优化项目描述）、唯一输入框禁用；右侧为欢迎态 |
| 11 | AI 快捷入口 / 「解析 JD」 | 点击「解析 JD」，查看预置 JD 的匹配选点结果 | 右侧显示预置字节跳动 JD（只读）与匹配推荐的 2 条经历点（`pt-01`、`pt-02`） |
| 12 | JD 结果 / 「带入所选点」 | 点击「带入所选点」，把推荐点带入信息库已选（演示） | 左侧对话新增结果提示「已带入 2 条推荐点（演示，不写入点库）」 |
| 13 | AI 快捷入口 / 「补充项目细节」 | 点击「补充项目细节」，查看 AI 的追问 | 右侧显示 AI 追问（关于抖音电商精排特征迭代的细节）与高亮的「使用预设回答」按钮 |
| 14 | 追问面板 / 「使用预设回答」 | 输入已禁用；点击「使用预设回答」，查看追问补齐结果 | 右侧出现预设的补全经历点卡片（含原文、`metric`、标签）与「已生成 1 条补全经历点（演示）」提示 |
| 15 | AI 快捷入口 / 「导入简历」 | 点击「导入简历」，体验导入抽取与预览 | 右侧显示模拟文件区与高亮按钮「使用示例简历导入」（文件选择控件禁用） |
| 16 | 导入面板 / 「使用示例简历导入」 | 点击「使用示例简历导入」，查看预置的简历解析预览 | 右侧显示预置「李雷 · 算法工程师.pdf」解析预览（基本信息、教育、项目、技能）与「已解析示例简历（演示，不保存）」提示 |
| 17 | AI 快捷入口 / 「优化项目描述」 | 点击「优化项目描述」，查看 AI 草稿审阅 | 右侧显示预设原句、AI 审阅建议与对比示例，高亮「采纳建议」按钮 |
| 18 | 草稿审阅 / 「采纳建议」 | 点击「采纳建议」，查看审阅后的效果 | 进入完成态：展示审阅采纳后的文案、全流程结果摘要与「演示未调用真实 AI、未扣积分、未写入真实账号数据」说明，提供重新开始 / 退出演示回 `/resumes` |

- 回到上一步或重新开始只改 `stepIndex`，之前步骤的勾选、快照卡片、导出提示、AI 右侧面板与对话记录都按派生状态回退或重置，不会残留。
- 完成后仍可通过「上一步」回到第 18 步，或用「重新开始」回第 1 步。

### D8：引导交互、禁用规则与无障碍

- **高亮唯一化**：当前步骤只有一个控件可推进；高亮使用品牌色描边 + 脉冲动画 + 明确文字徽标「点这里」（不只靠颜色），并由 `useEffect` 在步骤变化时把它滚入可视区域（不影响固定引导面板）。`data-demo-target` 标记所有可点控件 id，`data-demo-active` 标记当前高亮，供 QA 定位。
- **禁用与错误点击**：
  - 输入/编辑/删除/选择文件/表单提交等「自由修改」控件始终 `disabled`（`<input>/<textarea>/<select>` 加 `disabled`，按钮加 `disabled` 与 `aria-disabled`），视觉置灰不可聚焦。
  - 非当前步骤的导航/菜单/tab/快捷入口/其它导出项保持可点击但点击只显示引导提示「请点击高亮的「…」继续」，绝不推进或改变 `stepIndex`；非高亮勾选框等同自由修改控件禁用。
  - 引导面板的「上一步 / 重新开始 / 退出演示」属于演示控制，始终可用（上一步仅首步禁用），不属于步骤推进目标。
- **键盘与读屏**：引导说明容器 `aria-live="polite"`，步骤变化与错误提示可被读出；所有可点控件使用真实 `<button>`/`<input type="checkbox">`/`<Link>`；禁用控件保留可理解的文本；高亮元素可 Tab 聚焦（不强制抢焦点，避免打断读屏）；完成后自动把焦点/滚动移到完成说明。
- **布局**：桌面左侧固定引导栏 + 右侧舞台，窄屏上方引导卡 + 下方舞台；舞台内预览按容器宽度缩放或允许横向滚动而不撑破页面，不引入新的 375px 页面级横向溢出。

### D9：规格与文档影响映射

- 新增 `demo-mode`（Purpose、入口与会话门、零副作用隔离、预置数据、18 步覆盖、引导/高亮/禁用/错误点击、上一步/重新开始/退出、完成态）。
- `resume-management`：页面更名「用户中心」，新增账号信息区（用户名、积分余额、修改密码、登出）与「演示使用」入口；保留列表标题/数量/操作场景（把原「我的简历」标题描述改掉，场景重写）。
- `user-auth`：登录/注册默认跳转 `/resumes`（场景改为注册成功进入用户中心），`/demo` 纳入会话门并支持 `?next=/demo` 回跳；修改密码与登出入口的归属更新到用户中心（工作区仍保留修改密码/登出入口以不破坏工作区已有行为）。
- `resume-export`：导出入口改为工作区顶部「导出」菜单且只针对当前打开简历；新增 PNG 完整长图需求（内容、尺寸、文件名、纯前端、不新增接口、失败提示）；把「浏览器打印另存 PDF」改写成当前简历的顶部菜单行为，保留 `format` 枚举与打印视图/取消语义；移除每份快照列表导出的描述。
- `core-workspace`：一级入口去掉「导出」，`?tab=` 合法键去掉 `export`、`?tab=export` 按未知值收起；「导出为 Markdown 与纯文本」相关需求指向编辑页顶部四格式菜单；无 Key 时核心导出仍可用。
- `resume-library`：模态框入口改为两或三个（简历信息库 / 可选 AI 增强 / 快照），移除「导出」；同步「summary 条/切换入口同步地址栏」等涉及 export 的场景。
- `resume-editor`：「编辑页与实时预览」顶部按钮从「导出 .md」改为「导出」四格式菜单，导出当前简历；其它只读/保存/预览行为不变。
- `workspace-ai`：入口清单/场景去掉「导出」，说明 AI 增强不改顶部导出菜单与信息库/快照行为；AI 可用性、意图确认、状态冻结等不变。
- 文档：`README.md`、`项目说明文档.md` 更新页面清单（用户中心、演示页 `/demo`）、导出能力（四格式/PNG）与 `?tab=` 值；`backend/API.md` 不需要改。

## Compatibility

- **旧链接 `?tab=export`**：不再展开模态框（与未知 tab 一致），页面仍正常可用；其它 `?tab=overview|profile|entry|ai|select|snapshot` 及无 AI 时 `?tab=ai` 降级信息库的既有行为全部保留；模态框关闭会删除 `tab`。
- **导出契约**：后端导出接口、请求/响应、错误码、`format` 枚举、只读冻结与净化规则逐字不变；md/txt 文件名净化与 MIME 不变；PDF 仍是 `format=markup` 渲染 A4 + `window.print()`，打印视图仍只显示简历（隐藏按钮/遮罩/打印标题），取消打印不改状态；不同点是入口从模态框列表变为当前简历顶部菜单，并且新增 PNG。旧的「按每份快照列表直接导出」界面移除，用户改为先打开简历再导出，属于用户已确认的行为调整。
- **默认落地变化**：无 `?next=` 的登录/注册从 `/workspace` 改为 `/resumes`，属于本需求明确的产品行为变化；带 `?next=` 的深链（含 `/workspace?resume_id=...`、`/demo`）继续优先。`/workspace` 仍可从用户中心「返回编辑」或简历「编辑」进入。
- **会话与积分**：`SessionGate`、会话失效回登录、改密后清会话、登出清会话回登录页、积分余额刷新与 402 处理均不变；用户中心新增只读积分展示复用既有接口与组件，不改变钱包开立/扣费语义。演示账号在用户中心显示「免扣」。
- **路由与静态托管**：新增 `/demo` 静态路由与既有页面同构；`/demo` 未登录回登录页并携带 `next`。无后端协同发布要求，前后端可独立部署。
- **演示隔离兼容**：`/demo` 不依赖服务端是否配置 LLM Key、是否配置数据库或后端是否运行；后端不可用时（会话已在本地保存）演示仍完整可用；退出后真实数据不变。
- **演示内容与真实界面**：演示中的导出结果、AI 结果、快照等均为预置展示，不写入任何真实状态；真实工作区不因 demo 增加模式分支。

## Regression Scope

- **静态检查**：`cd frontend && npm run lint`（0 错误 0 警告）、`npx tsc --noEmit`、`npm run build`（新增 `/demo` 输出，路由 8 条，不提交 `frontend/dist`）；`html-to-image` 依赖锁文件更新后 `npm audit --omit=dev --audit-level=high` 检查。
- **前端单测**：运行全部既有 `node --experimental-strip-types ...test.ts`（`api-base`、`ai-*`、`plain-text-to-source` 等保持通过；已知失败按 `baseline.md` 区分）；新增纯函数测试覆盖 `safeFilename`/下载文件名、`deriveDemoView` 各步骤派生状态与上一步/重置边界、演示步骤定义唯一 target 且完成态索引正确。
- **后端**：无后端/数据库/配置改动，不需重跑后端全量；若阶段 5 需要可确认 `backend` 工作树无变更。
- **用户中心**：`/resumes` 保留全部简历管理场景（列表顺序、状态/场景/JD/投递信息、新建跳 `/workspace?resume_id=`、草稿编辑/重命名/标记已投递、已投递标记已淘汰、复制/删除及确认、加载/空列表/失败重试、操作中禁用与输入保留、会话失效回登录）；新增账号用户名/积分（普通账号余额、演示账号免扣、读取失败可重试）、修改密码弹窗（成功后回登录页）、登出（清本地会话回登录页）、演示入口跳 `/demo`；`LogoutButton` 不再出现在 header 但仍在账号卡。
- **登录/注册**：无 `next` 登录/注册落 `/resumes` 并显示「用户中心」；带 `?next=/workspace?resume_id=xxx` 与 `?next=/demo` 仍回原深链；非法的 `//evil`、`https://...` 仍回退 `/resumes`；错误内联、429 保留输入、互链保留 `next`（显式 `/workspace` 与 `/demo` 不再丢失）。
- **工作区入口**：模态框一级入口仅「简历信息库」「AI 增强」（AI 可用时）「快照」；不出现导出入口；`/workspace?tab=export` 不展开；其它所有 `?tab=` 键、锚点/滚动、常驻挂载、状态冻结、Esc/遮罩/关闭/收起同步、`tab` 操作与 AI 无 Key 行为回归通过；控制台无新增 warning（含 Radix `aria-describedby` 检查）。
- **导出四种格式**：对当前打开简历分别验证 `.md` 内容与 `format=markup` 一致、`.txt` 与 `format=text` 一致、PDF 进入只显示简历的打印视图并触发 `window.print()`、取消打印不报错；PNG 下载一张完整长图（A4 宽、高度覆盖全部内容无截断、白底、文件名同净化标题）、长内容自适应像素比不裁切；只读快照（已投递/已淘汰）可导出；接口失败（导出/PNG 捕获）显示可读错误且不影响其它格式；未保存编辑不影响导出内容；与旧 `ExportPanel` 相比不再有按快照列表导出入口。
- **编辑页其它行为**：无 id 打开最新草稿或新建、加载/错误重试、保存/未保存状态、只读提示与禁用、实时预览、场景切换、样式工具栏、未保存离开确认回归。
- **AI 增强**：AI 可用性入口、四个功能面板（JD 匹配选点、缺口追问、导入与建议、草稿审阅）、聊天/附件/偏好持久化与状态冻结回归（不改其逻辑，抽测入口与模块挂载）。
- **演示页**（真实浏览器走查）：18 步逐步点对推进并展示每步预设结果；点错/非高亮控件不推进且出提示；输入框与编辑/删除/修改控件禁用；上一步、重新开始、退出回 `/resumes` 正常，刷新回第 1 步；完成态内容与返回；未登录访问 `/demo` 跳登录并登录后回 `/demo`；全程 Network 无业务 `/api` 请求、无真实下载/打印、localStorage 无业务数据写入，退出后真实账号简历与积分不变；后端/LLM 未配置时可走通；键盘 Tab 与 `aria-live` 可读；窄屏无页面级溢出。
- **安全与副作用**：演示页不引入 `apiClient`；导出仍带会话访问既有接口，不新增接口暴露面；不记录/打印用户简历内容到 console。

## Rollback

- 本变更只有前端提交（外加规划文档与规格），无数据库迁移、无后端部署、无环境变量或外部系统状态。回退方式：在目标分支 `git revert` 本次实现提交（或恢复到任务起点提交并重跑前端 `npm ci && npm run build` 重新发布静态产物）。
- 新增依赖 `html-to-image` 的回退随之回退 `package.json`/`package-lock.json` 并重新 `npm ci`，无残留运行时数据；若只是 PNG 功能不可用且需要紧急止血，可先在发布中禁用 PNG 菜单项并保留其它格式与演示，但完整回退仍是还原提交。
- 回退后 `/resumes` 恢复「我的简历」与 header 登出、登录/注册默认 `/workspace`、`ExportPanel` 与 `?tab=export` 页签恢复；没有需要清理的生产数据或迁移步骤；已下载的 `.md/.txt/.pdf/.png` 文件为用户本地文件，不受回退影响。

## Risks / Trade-offs

- **PNG 渲染保真与浏览器差异** → 用真实 `ResumePreview` DOM + `html-to-image` 动态加载；固定白底与 A4 宽度；捕获前等待字体与图片；失败给可读错误；阶段 5 用 Edge/Chromium 实测中文宋体、主题色、图标与 Logo。
- **Canvas 尺寸限制导致超长简历失败/被截断** → 默认 2x，高度超过阈值自动降为 1x，始终按完整 `scrollHeight` 输出、不截断；若浏览器仍报错显示明确失败提示并允许用 PDF 打印，不做静默裁剪。
- **外链头像/Logo 因 CORS 无法进入 PNG** → 内置与上传 Logo 已验证同源/白名单；外链图片浏览器限制属不做后端代理下的固有边界，在风险与文档中说明；捕获前检测图片失败不阻断整体导出。
- **新增依赖的维护/审计成本** → 仅 MIT 的 `html-to-image`，只在 PNG 点击时动态加载，锁文件固定版本并跑 `npm audit`；封装在 `resume-export.ts` 单点，可随时替换实现。
- **演示页与真实界面漂移** → 演示步骤围绕真实交互骨架（列表→功能→信息库→快照→导出菜单→AI 主窗口）并复用 `ResumePreview` 与现有类型/文案；隔离在 `app/demo/`，后续真实入口/文案调整可同步演示；代价是可视化的局部 UI 复刻需要少量维护，换取零副作用保证。
- **18 步流程较长导致中途离开** → 固定进度「第 x / N 步」、当前唯一高亮与文字说明；随时上一步/重新开始/退出；完成态给全流程摘要。
- **默认落地从 `/workspace` 改为 `/resumes` 影响旧使用习惯/脚本** → 属于已确认需求；通过深链与用户中心「返回编辑」保持可达，阶段 6 在变更说明与 README 中明示。
- **删除导出页签影响旧 `?tab=export` 书签** → 不报错、按未知值收起，页面正常；导出能力迁移路径在用户中心/编辑页顶部可发现，规格同步记录兼容处理。
- **禁用控件与高亮可访问性不足** → 高亮同时有文字徽标（不只靠颜色）、`aria-live` 播报步骤与错误提示、真实按钮/复选框元素与键盘顺序，阶段 5 做无障碍抽查。
- **走查环境重蹈历史坑** → 按 `user-auth`/`resume-library` 经验：走查前清 :3000 遗留进程、用 Edge channel、不并行 `next dev` 与 `npm run build`、断言监听 console warning；导出与演示验证使用隔离的测试账号或预置数据副本，避免污染用户本地数据。

## Open Questions

无。PNG 依赖选择（新增 `html-to-image`，纯前端、动态加载）已在 D4 明确并随本方案一并请用户在阶段 2 门禁确认；无影响任务清单的未决项。
