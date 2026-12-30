# 验证记录：user-center-demo

任务起点提交：2ba6ec2

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `node --experimental-strip-types src/lib/resume-export.test.ts`；`npx tsc --noEmit`；`npm run lint` | 9 tests passed；tsc 0 错误；eslint 0 错误 | 覆盖 safeFilename/exportFilename/MIME/computePixelRatio/normalizePngError；下载辅助仅调用时访问 DOM |
| 1.2 | `npm install --save-exact html-to-image`；`npm ls html-to-image`；`npm audit --omit=dev --audit-level=high`；`node --experimental-strip-types src/lib/resume-export.test.ts`；`npx tsc --noEmit`；`npm run lint`；`npm run build` | `html-to-image@2.3.86` 已锁定；10 tests passed；tsc/eslint/build 通过（7 条静态路由）；audit 因 npmmirror 镜像 `NOT_IMPLEMENTED` 无法执行 | 新增 `captureResumePng`（动态 import、等字体/图片/两帧、自适应像素比、toBlob、错误归一）；无 DOM 环境错误归一用例通过 |
| 2.1 | `npx tsc --noEmit`；`npm run lint`；`npm run build` | tsc/eslint/build 通过 | `/resumes` 标题「用户中心」、账号信息卡（用户名/CreditsBalance/修改密码/登出）与演示使用卡（`/demo`），header 登出移除；浏览器走查见 QA 5.2 |
| 2.2 | `npx tsc --noEmit`；`npm run lint`；`npm run build` | tsc/eslint/build 通过；grep 确认 login/register 默认 `/resumes`、互跳条件 `next === "/resumes"` | 深链与非法 next 行为由浏览器走查在 5.2 记录 |
| 3.1 | `npx tsc --noEmit`；`npm run lint`；`npm run build`；`node --experimental-strip-types src/lib/resume-export.test.ts` | tsc/eslint/build 通过；10 tests passed | 新增 `ExportMenu`（Radix Popover 四项固定标签）、编辑页四格式导出与离屏 `.fluxcv-print-root`/`.fluxcv-png-root`、`globals.css` 离屏/打印/PNG 白底去阴影样式、`captureResumePng` 静态定位与图片占位兜底；浏览器四格式走查见 5.2 |
| 3.2 | `npx tsc --noEmit`；`npm run lint`；`npm run build`；grep `export-panel|ExportPanel|tab=export` | tsc/eslint/build 通过；grep 0 匹配；`export-panel.tsx` 已删除 | 移除 `TabKey`/`TAB_KEYS`/`LEGACY_TABS` 的 export、导出页签、`ExportPanel` 引入、`printDoc`/`printTitle` 与模态框内打印根；顺带移除仅服务导出面板的 `snapshotsLoading`/`snapshotsError` 状态；`?tab=export` 浏览器行为见 5.2 |
| 4.1 | `node --experimental-strip-types src/app/demo/demo-steps.test.ts`；`npx tsc --noEmit`；`npm run lint` | 17 tests passed；tsc 0 错误；eslint 0 错误 | 新建 `demo-data.ts`（张明档案、6 项目、18 点、3 简历完整源码、JD/追问/导入预览/草稿审阅，固定 id 与时间戳）、`demo-steps.ts`（18 步定义、`deriveDemoView` 0..18、`prevStepIndex`/`nextStepIndex`）、`demo-steps.test.ts`；不引入 `apiClient` 或存储 |
| 4.2 | `npx tsc --noEmit`；`npm run lint`；`npm run build`；grep demo 目录 `apiClient|localStorage|sessionStorage|window.print|createObjectURL|download` | tsc/eslint/build 通过，静态导出 8 条路由含 `/demo`；grep 仅注释与 `Download` 图标名，无调用 | 新建 `demo-guide.tsx`（进度/说明/错误提示/上一步/重新开始/退出 `/resumes`）、`demo-stage.tsx`（18 步仿真实界面、唯一高亮 `data-demo-active` + 「点这里」、禁用表单/编辑/删除/选择文件、非高亮只提示不推进、完成态摘要）、`page.tsx`（`SessionGate`、仅 `stepIndex`/`hint`、目标滚入可视区不抢焦点）；`globals.css` 演示高亮脉冲与徽标样式；浏览器端到端走查见 5.2 |
| 5.1 | `cd frontend && npm run lint`；`npx tsc --noEmit`；`npm run build`；逐一运行 `node --experimental-strip-types` 测试（`api-base`、`api-error`、`ai-composer`、`ai-conversation`、`ai-errors`、`ai-intent`、`gap-prefill`、`import-profile-merge`、`resume-export`、`plain-text-to-source`、`demo-steps`）；`npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org`；`git diff --stat 2ba6ec2 -- backend`；`git status --short` | lint 0 错误；tsc 0 错误；build 通过并输出 8 条静态路由（含 `/demo`）；10 个测试文件通过（demo-steps 17、ai-composer 5、ai-conversation 11、ai-errors 6、ai-intent 13、gap-prefill 4、import-profile-merge 6、api-base 5、api-error 3、resume-export 10）；`plain-text-to-source.test.ts` 为历史失败（硬编码 fixture `backend/data/resumes/user_1798036151206_c5n1pm.json` 不存在，基线已记）；audit 官方 registry `found 0 vulnerabilities`（默认 npmmirror 不支持 audit 端点）；`backend` diff 为空；工作区仅改动 `tasks.md`/`verification.md`，`frontend/dist` 未入库 | 新增失败 0；已知历史失败 1；文档改动不涉及前端产物 |
| 5.2 | 临时 PostgreSQL 18.6（`127.0.0.1:55600`）+ 后端 uvicorn（`127.0.0.1:8000`）+ `frontend/dist` 静态服务（`127.0.0.1:3000`），Playwright（Python + Edge，`ucd-qa/qa.py`，脚本在临时目录未入库）运行完整端到端走查；发现缺陷后分别提交 `e3b6863`（窄屏演示模态框改为舞台文档流内渲染）与 `a3bd6b5`（未登录时跳过积分余额请求），重跑 `npm run lint`、`npx tsc --noEmit`、`npm run build` 与完整 QA | lint/tsc/build 通过（8 条静态路由）；QA 381/381 通过、0 失败（第 1–7 节均 0 失败；各节细目见 QA 节） | 缺陷 1：375px 下演示模态框原为 `fixed` 覆盖层，顶部被高亮引导卡遮挡导致模态框内高亮目标无法点击；修复为 `< lg` 舞台文档流内渲染、`lg:` 保留 fixed 居中覆盖与遮罩；缺陷 2：未登录访问 `/resumes` 时 `CreditsBalance` 先发 `/api/credits/balance` 产生 401 控制台报错，修复为无会话时跳过请求；修复后两项均在 QA 中复验通过 |

## 规格一致性

检查时间：2026-12-30　轮次：第 1 轮
改动范围：2ba6ec2..ac5bda3，共 23 个文件（含本任务规格/设计/任务/验证文档；代码与依赖文件 18 个，`backend` 无改动）
检查方式：按规格一致性检查逐条对照（读 `tasks.md`、8 份规格增量、`design.md` D1–D9 与任务起点以来的 `git diff`，逐文件搜索实现位置；未运行任何测试）

### 对照汇总

| 承诺来源 | 行数 | 符合 | 有问题 | 不适用 | 未核实 |
|---|---|---|---|---|---|
| 任务 | 10 | 10 | 0 | 0 | 0 |
| 需求（新增、修改） | 20 | 20 | 0 | 0 | 0 |
| 需求（删除） | 0 | 0 | 0 | 0（本次增量无删除类需求） | 0 |
| 需求（改名） | 0 | 0 | 0 | 0（本次增量无改名块） | 0 |
| 场景 | 98 | 97 | 1（W1，已修复） | 0 | 0 |
| 设计决定 | 9（D1–D9） | 7 | 2（S1、S2，措辞已校正） | 0 | 0 |
| 规格外行为 | — | — | 1（S3，文档已校正） | — | — |

- 任务 10 行（1.1、1.2、2.1、2.2、3.1、3.2、4.1、4.2、5.1、5.2）：全部已勾选且“任务验证”表有通过记录；5.2 的 QA 证据见后文 QA 与验收条件。
- 需求 20 行：`demo-mode` 8 条（入口/零副作用/预置数据/引导高亮/点对点错/18 步覆盖/回退重置/完成态）、`resume-management` 1、`user-auth` 1、`resume-export` 2（打印另存 PDF + PNG 长图）、`core-workspace` 3、`resume-library` 2、`resume-editor` 1、`workspace-ai` 2；逐条在改动范围或未改动的既有代码中找到对应实现（`demo-steps.ts:34-215,345-384`、`demo-stage.tsx:208-220,688-698,1137-1141`、`demo-guide.tsx:33-102`、`demo/page.tsx:28-54`、`resume-export.ts:14-144`、`export-menu.tsx:10-78`、`resume-editor.tsx:465-555,654,827-838`、`workspace/page.tsx:49-66,277-291`、`resumes/page.tsx:237-316`、`login/page.tsx:21-40,113`、`register/page.tsx:21-40,114`、`credits-balance.tsx:24-30`）。
- 场景 98 行按 8 份规格增量计数（core-workspace 13、demo-mode 27、resume-editor 8、resume-export 8、resume-library 12、resume-management 8、user-auth 12、workspace-ai 10）：实现分支均存在；纯函数场景由 `demo-steps.test.ts`（17 项）与 `resume-export.test.ts`（10 项）断言，UI 场景由 5.2 真实浏览器走查逐条覆盖（含点错、禁用、回退、重置、完成态、离线、375px）；AI 既有行为（意图确认、状态冻结）本次未改逻辑，由既有模块与 QA 回归核对。唯一场景文本问题见 W1（已修复）。
- 设计决定 9 行：D1/D2/D4/D5/D6/D7/D8/D9 在代码中均按设计路径实现（未采用放弃方案：未给真实页面加 demo 开关、未新增后端 PNG 接口、未手写截图或 canvas 重绘、未保留 ExportPanel）；D3/D4 有措辞问题见 S1/S2，已校正文档不改决定。
- 规格外行为检查：逐文件检查了新增/改变的对外行为，未发现规格未覆盖的新接口、新枚举或新页面行为；仅 `credits-balance.tsx` 新增“无会话时不发余额请求”的内部守卫（S3），已在设计中补记。

### CRITICAL

无。

### WARNING

- **W1** 场景“上一步回退派生状态”（`demo-mode`）步数描述与实现差 1：场景写“已点对第 1–6 步 … 页面回到第 5 步”，而实现 `prevStepIndex(6)=5`（0 基索引 5 对应进度“第 6 / 18 步”，第 7 步起才显示完整快照预览）
  - 位置：`.viberigor/changes/user-center-demo/specs/demo-mode/spec.md:120-123`（`frontend/src/app/demo/demo-steps.ts:217-219`、`demo-steps.ts:349-362`）
  - 归因：规格 → 阶段 3
  - 修法：把场景的“页面回到第 5 步，第 6 步的完整快照预览不再显示”改为“页面回到第 6 步，刚查看的完整快照预览不再显示”
  - 处理：`ac5bda3` 已修正规格场景文字（代码未变，`prevStepIndex` 行为符合需求正文“回到上一步”）

### SUGGESTION

- **S1** D3 写“迁到 ResumeEditor 内始终挂载（按需渲染）的离屏组件 ExportRenderRoot”，代码为仅在导出期间条件挂载的离屏 `div`（`resume-editor.tsx:827-838`），无 `ExportRenderRoot` 组件名
  - 位置：`.viberigor/changes/user-center-demo/design.md:82`
  - 修法：改为“按需渲染（仅导出期间挂载）的离屏根，不再依赖模态框生命周期”
  - 处理：`ac5bda3` 已改措辞，决定与行为不变
- **S2** D4 写 safeFilename“去掉 `\ / : * ? " < > |`”，实现沿用既有导出面板规则替换为 `_`（`resume-export.ts:14-17`，原 `export-panel.tsx` 同样替换为 `_`）
  - 位置：`.viberigor/changes/user-center-demo/design.md:105`
  - 修法：写明“替换为 `_` 并 trim，沿用既有导出面板净化规则”
  - 处理：`ac5bda3` 已改措辞，文件名兼容行为不变
- **S3** 规格外内部行为：`credits-balance.tsx` 增加 `getSession() === null` 时不发起 `/api/credits/balance` 的守卫（修复未登录访问 `/resumes` 时的必然 401），设计 Impact 原写“不改 credits-balance.tsx 的行为”已不准确
  - 位置：`frontend/src/components/credits-balance.tsx:24-30`、`.viberigor/changes/user-center-demo/design.md:48`
  - 修法：设计 Impact 改为说明仅增加无会话守卫、展示与刷新行为不变
  - 处理：`ac5bda3` 已补记设计说明

### 未核实

无（8 份规格增量、`design.md`、`tasks.md` 均可读并已逐条对照）。

### 结论

没有 CRITICAL，WARNING 1 条（W1，已按规格归因修正场景文字并记录提交 `ac5bda3`），SUGGESTION 3 条（S1–S3，均已校正文档措辞，不改变决定与行为）。本检查未运行测试，验收证据见本文件后续各节。

## 回归验证

运行时间：2026-12-30　代码版本：`989f898`（审查修复提交后复跑；QA 使用按该提交重新 `npm run build` 生成的 `frontend/dist`，工作区仅阶段 6 规格同步与本文档改动）

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查（CI `frontend` 等价） | `cd frontend && npm run lint`；`npx tsc --noEmit` | lint 退出码 0（0 错误）；tsc 退出码 0（0 错误） | 0 | 0 |
| 构建（CI `frontend` 等价） | `cd frontend && npm run build` | 退出码 0；静态导出 8 条路由（`/`、`/_not-found`、`/admin/accounts`、`/demo`、`/login`、`/register`、`/resumes`、`/workspace`） | 0 | 0 |
| 单元测试（前端纯函数） | 逐一 `node --experimental-strip-types <test>` 运行 `src/` 下 12 个 `*.test.ts`（含审查修复新增的 `safe-next.test.ts`） | 11 个文件通过：`resume-export.test.ts` 11（新增画布面积用例）、`safe-next.test.ts` 4（新增）、`demo-steps.test.ts` 17、`ai-composer.test.ts` 5、`ai-conversation.test.ts` 11、`ai-errors.test.ts` 6、`ai-intent.test.ts` 13、`gap-prefill.test.ts` 4、`import-profile-merge.test.ts` 6、`api-base.test.ts` 5、`api-error.test.ts` 3 | 0 | 1：`src/lib/plain-text-to-source.test.ts` 退出码 1，ENOENT 缺失 fixture `backend/data/resumes/user_1798036151206_c5n1pm.json`（基线已记，非本任务改动） |
| 集成测试 | 后端无改动（`git diff --stat 2ba6ec2..HEAD -- backend` 为空，退出码 0）；隔离环境 QA 见下 | 现有前后端接口契约未变（导出仍只 `format=markup\|text`，未新增枚举；PNG 纯前端；`/demo` 无 `/api`）；后端全量 pytest 未重跑（无改动，沿用基线 1814 passed、1 skipped） | 0 | 0 |
| 兼容性回归 | QA 第 1–4i 节（真实 Edge）；`git diff --stat 2ba6ec2..HEAD -- backend` | 登录/注册落地与深链、用户中心简历管理 9 类操作、修改密码/登出、工作区模态框各 `?tab=`、状态冻结、AI 不可用降级、只读快照导出、PDF/MD/TXT/PNG 回归均通过（QA 381/381） | 0 | 0 |
| 端到端测试 | 真实浏览器 QA（见 QA 节）：临时 PG 18.6 + 后端 uvicorn + `frontend/dist` 静态服务，Edge 1440×900 / 375×812 | 381/381 通过，0 失败；含演示 18 步全流程、零副作用、后端不可用离线走通、375px 无横向溢出 | 0 | 0 |
| 性能与安全 | `npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org`；QA 第 5/6 节副作用断言 | audit `found 0 vulnerabilities`，退出码 0；演示全程业务 `/api` 0、下载 0、打印 0、无业务存储写入；PNG 超过 `MAX_CANVAS_HEIGHT=16000` 或 `MAX_CANVAS_AREA=16,000,000` 像素自动降为 1x 防画布超限；高亮脉冲在 `prefers-reduced-motion` 下禁用；`safeNext` 拒绝反斜杠/控制字符并校验同源（W1）；无新增后端接口/依赖仅 `html-to-image@2.3.86`（已锁精确版本） | 0 | 0 |
| 提交信息检查 | `D:\Git\bin\sh.exe tools/check-commit-msg.sh --range 2ba6ec2..HEAD` | 退出码 0；任务起点 `2ba6ec2` 至审查修复提交 `989f898`（含）全部提交信息合格，本地 `commit-msg` hook（`core.hooksPath=tools/git-hooks`）同脚本放行；阶段 6/7 文档与归档提交后复跑同一范围保持退出 0 | 0 | 0 |

## 审查

- 审查范围：任务起点 `2ba6ec2` 到审查基线 `ac5bda3`（13 个提交、23 个文件，+3421/-354）；独立只读子 agent `ses_d3ae11357ffemSjK302dfS8trf`（全新上下文，未创建 worktree、未修改文件、未运行测试）。修复提交 `989f898` 后最终范围为 `2ba6ec2..989f898`（14 个提交、27 个文件）。
- 审查结论：**0 CRITICAL / 2 WARNING / 8 SUGGESTION**。全部 10 条已逐条核实并修复（W1、W2 与 S1–S8），无未处理意见。

| 编号 | 级别 | 位置 | 意见 | 核实与处置 | 修复提交 |
|---|---|---|---|---|---|
| W1 | WARNING | `frontend/src/app/login/page.tsx:21-24`、`register/page.tsx:20-23` | `safeNext` 只判断 `startsWith("/") && !startsWith("//")`，`URLSearchParams` 解码后的 `/\evil.com` 或控制字符可通过校验并被浏览器解析为外站 `https://evil.com/` | 已核实成立（Node 验证 `new URL` 行为）。已修复：抽取 `frontend/src/lib/safe-next.ts`，拒绝反斜杠/控制字符、对解码结果二次校验、用 `new URL(raw, 固定基准).origin` 验证同源，失败统一回退 `/resumes`；新增 `safe-next.test.ts` 4 项（含 `/\evil.com`、`/%5Cevil.com`、`/\t/evil.com`、`//`、`https://`）；浏览器验证 `/login?next=/%5Cevil.com` 互链为 `/register`（回退默认无 next）；lint/tsc/build 通过 | `989f898` |
| W2 | WARNING | `frontend/src/app/demo/demo-stage.tsx:560-568` | 演示模态框声明 `aria-modal="true"`，但窄屏为文档流区域、桌面端无焦点陷阱/背景 inert，且引导面板在 dialog 外部始终可用，读屏器会误认外部引导区不可交互 | 已核实成立。已修复：移除 `aria-modal="true"`，保留 `role="dialog"` 与 `aria-label="工作区功能"`；不强制抢焦点、引导面板始终可访问的设计不变；QA 18 步与 375px 走查复跑通过 | `989f898` |
| S1 | SUGGESTION | `export-menu.tsx:16`、`demo-data.ts:620`、`demo-stage.tsx:335`、规格/设计/任务/验证文档 | 现有 `.txt` 菜单文案为 `Markdown (.txt)`，与设计 D3、demo-mode 规格和用户要求的「纯文本 (.txt)」不一致 | 已核实成立。已修复：实现、演示预置菜单与完成态摘要、规格增量、正式规格（`resume-export`/`core-workspace`/`resume-editor`）、`tasks.md`/`knowledge.md`/`verification.md` 统一为「纯文本 (.txt)」；`qa.py` 断言同步更新并重跑真实浏览器 QA 381/381；`check_specs.py` 自检 `SPEC_SELF_CHECK_OK` | `989f898` + 本提交 |
| S2 | SUGGESTION | `login/page.tsx:73`、`register/page.tsx:74,109` | 默认落地已改为 `/resumes` 用户中心，但登录/注册页文案仍写「工作台」 | 已核实成立。已修复：登录描述改为「使用用户名和密码登录你的账号」，注册描述/按钮改为「进入用户中心 / 注册并进入用户中心」；无逻辑改动，QA 复跑通过 | `989f898` |
| S3 | SUGGESTION | `workspace/resume-editor.tsx:509-514` | PDF 打印 effect 在 `window.print()` 抛错时不会复位 `exportRender`/`exporting`，菜单会一直禁用 | 已核实成立。已修复：`try { window.print(); } catch (error) { setExportError(errorMessage(error)); } finally { setExportRender(null); setExporting(false); }`；保留 `afterprint`/5 秒标题恢复；lint/tsc/build 与 QA 通过 | `989f898` |
| S4 | SUGGESTION | `lib/resume-export.ts:54` | `waitForImages` 只跳过 `complete && naturalWidth > 0`，已失败图片不会触发事件，每次 PNG 导出最多等满 3000ms | 已核实成立。已修复：`if (img.complete) { resolve(); return; }`（失败图片直接交给占位图处理）；lint/tsc/build 与 PNG QA 通过 | `989f898` |
| S5 | SUGGESTION | `lib/resume-export.ts:23-29` | `computePixelRatio` 只限制高度，2x 长图总面积可能超过 Safari/移动端 canvas 约 1600 万像素上限 | 已核实成立。已修复：新增 `MAX_CANVAS_AREA = 16_000_000` 与宽度参数（默认 `A4_CAPTURE_WIDTH = 794`），高度或面积任一超限降为 1x；`resume-export.test.ts` 增加面积用例（11 tests passed）；`design.md` D4 同步说明 | `989f898` + 本提交 |
| S6 | SUGGESTION | `workspace/export-menu.tsx:50-76` | 声明 `role="menu"`/`menuitem` 但未实现方向键/Home/End 键盘模型 | 已核实成立。已修复：打开时自动聚焦首个可用菜单项，支持 `ArrowDown`/`ArrowUp`/`Home`/`End` 循环焦点；保留 Radix Popover 的 Esc/外部点击与选中关闭；lint/tsc/build 与 QA 菜单点击回归通过 | `989f898` |
| S7 | SUGGESTION | `globals.css:164-172`、`resume-editor.tsx:827-838` | `@media print` 用 `visibility:hidden` 保留整页布局，打印根位于文档末尾，真实打印/另存 PDF 可能产生空白页；未做真实 PDF 检查 | 已核实并复现：用 Edge `page.pdf()` 打印同样内容 Hello 9 段项目简历（打印根在 `<main>` 内时）得到 5 页、其中 4 页空白、正文在第 4 页。已修复：打印根用 `createPortal` 挂到 `document.body` 顶层，`@media print` 改为 `body > *:not(.fluxcv-print-root) { display: none !important; }` 只保留打印根（`position: static; width: 210mm`）；修复后真实导出 portal 根（`body > .fluxcv-print-root`）用 `page.pdf()` 生成 A4 PDF 为 1 页且 9 段项目内容完整、页面标题/界面未进入 PDF；QA 打印媒体断言改为 `header getClientRects=0 && root getClientRects>0 && visibility=visible` 并重跑 381/381；`design.md` 同步说明 | `989f898` + 本提交 |
| S8 | SUGGESTION | `demo/demo-stage.tsx:143,151,156,280` | `DemoButton` 的 `disabledWhenInactive` 从未传 `true`、`{active && null}` 为无意义占位 | 已核实成立。已修复：移除未使用的 `disabledWhenInactive`/`disabled` 分支与 `{active && null}`，统一走 `TargetWrap` + `data-demo-target` + 点对推进/点错提示；`demoStepAt` 保持完成态索引返回 `null`（`demo-steps.test.ts` 17 项通过） | `989f898` |

- 修复后复查：`cd frontend && npm run lint`（退出 0）、`npx tsc --noEmit`（退出 0）、`npm run build`（退出 0，8 条静态路由含 `/demo`）；12 个前端纯函数测试文件 11 个通过（`resume-export.test.ts` 11、`safe-next.test.ts` 4、`demo-steps.test.ts` 17 等），`plain-text-to-source.test.ts` 仍为历史 fixture 缺失；真实 Edge 浏览器 QA（`qa.py`）修复后重跑 **381/381 通过，0 失败**；真实 PDF 打印验证见 S7 与 QA；未由独立子 agent 做第二轮只读审查（修复后由主执行者逐行复核、单测、构建与浏览器 QA 覆盖）。

## QA

- 环境：临时 PostgreSQL 18.6（`127.0.0.1:55600`，库 `fluxcv_qa_ucd`）、后端 uvicorn `127.0.0.1:8000`（`FLUXCV_DEMO_ACCOUNT_ENABLED=true`、普通注册 100 积分）、`frontend/dist` 静态服务 `127.0.0.1:3000`（审查修复 `989f898` 后重新 `npm run build` 生成）；浏览器 Edge（Playwright，桌面 1440×900 与窄屏 375×812）。走查脚本与日志在临时目录 `ucd-qa/`，不纳入仓库。
- 结果：最终一轮 **381/381 项断言通过，0 失败**（审查修复 `989f898` 后重新 `npm run build` 并按修复后断言全量重跑；其中 1 条「演示全程无真实文件下载」断言在脚本中重复计数）。分节：1 登录/注册落地与深链 20；2 用户中心与简历管理回归 18；3 修改密码与登出 7；4 工作区模态框与导出 40；4i 只读快照导出 5；5 演示页 18 步全流程与副作用 188；6 后端不可用时离线走通 92；7 375px 窄屏 11。相对上一轮通过版本（`e3b6863`/`a3bd6b5` 修复后）的脚本变化：菜单标签断言改为「纯文本 (.txt)」（S1）；打印媒体断言从 `visibility` 改为 `header getClientRects=0 && root getClientRects>0 && root visibility=visible`（S7，匹配 `display:none` 新实现）；其余断言不变全部复跑通过。重跑过程中两轮失败分别由一轮 `wait_for_url` 超时与注册限流（429 `RATE_LIMITED`，QA 连续多轮注册测试账号触发）导致脚本异常中断，重启隔离后端后全量通过，均为测试环境问题非产品缺陷。
- 第 1 节：未登录 `/demo` → `/login?next=%2Fdemo` 并登录后回跳 `/demo`；未登录 `/resumes` → `/login?next=%2Fresumes` 并登录后落 `/resumes`「用户中心」；demo 账号积分显示「免扣」、普通新注册账号 100 积分；注册无 `next` 落 `/resumes` 并显示用户名；登录/注册互链保留 `next` 深链；带 `?next=/workspace?resume_id=...` 与 `next=/demo` 登录/注册后跳深链；`//evil.com`、`https://evil.com` 等非法 next 回退 `/resumes` 且互链不保留 next；错误密码 401 与重复注册 409 内联报错且保留输入。
- 第 2 节：在用户中心新建简历跳 `/workspace?resume_id=...`；列表 2 份；重命名为空本地校验；重命名接口 500 保留输入并内联报错；重命名成功刷新；标记已投递（空公司本地校验、成功后出现「标记已淘汰」）；标记已淘汰成功并出现「查看」只读入口；复制提交中禁用行按钮（页面内 monkeypatch `fetch` 延迟 `/copy` 验证「复制中…」禁用与同排按钮共 8 个禁用）；复制成功新增 1 份（副本标题「（副本）」）；删除取消数量不变、确认删除成功并刷新；列表加载失败提示与重试恢复；刷新列表保持数量；未保存修改时点击「我的简历」取消确认后留在编辑页（`window.confirm` 保留）。
- 第 3 节：修改密码（旧密码错误/新密码校验/成功后旧会话失效回登录页）与登出清会话回登录页；控制台在负向断言（401/409/400）之外无新增 warning/error。
- 第 4 节：编辑页顶部「导出」菜单固定四项 `Markdown (.md)`、`纯文本 (.txt)`、`PDF（打印另存）`、`PNG 长图 (.png)`；`.md`/`.txt` 下载内容分别与 `GET .../export?format=markup|text` 一致且文件名按 `safeFilename` 规则（`导出回归:测试/简历?` → `导出回归_测试_简历_`）；PDF 点击后 `window.print` 被调用 1 次，打印根已挂载（`794×1147`、白底、仅含简历内容，`title` 为导出文件名）且取消打印无报错；PNG 下载 `导出回归_测试_简历_.png`，PNG 签名与 IHDR 有效、620117 字节、`1588×2110`（约 A4 宽 2x、高度随内容），与离屏根 `794×1055` 2x 高度 `2110` 一致（无截断），离屏根背景 `rgb(255,255,255)`；导出请求失败时 PNG 显示可读错误并解锁菜单；PNG 捕获失败显示归一可读错误且其它格式仍可用；导出前存在未保存修改时，导出内容不包含未保存标记（仅导出已保存源码）；「功能」弹窗无导出页签/入口；`?tab=export` 不展开模态框（`visible=0`）且页面可用；其余 `?tab=` 键（overview/profile/entry/ai/select/snapshot 等）与状态冻结、Esc 关闭并同步 URL、关闭后 URL 移除 `tab` 回归通过；AI 不可用时「AI 增强」入口隐藏与 `?tab=ai` 降级到信息库；模态框关闭再开保留面板状态；控制台无新增 warning/error。
- 第 4i 节：只读快照（已投递）禁用保存、不可编辑，顶部导出仍可下载 Markdown 且内容与接口一致。
- 第 5 节：`/demo` 未登录走 `SessionGate` 回跳（已在第 1 节）；桌面 1440×900 从第 1 步走到第 18 步并进入完成态：每步唯一高亮 `data-demo-active="true"` 且带「点这里」徽标；每步点一个非高亮控件不推进并显示提示「请点击高亮的「…」继续」（如 `请点击高亮的「功能」继续`）；第 3 步 pt-01 勾选后只读且高亮 id 为 `library-point-pt-01`；第 7 步导出菜单四项预设标签且 PNG 项含「点这里」；第 8 步导出只展示预设提示 `已导出“2026 届校招-算法工程师-字节跳动.png”（演示：不产生真实文件）`；第 11/15/16/17 步高亮滚入可视区域（`scrollIntoView`）；引导面板进度/说明 `aria-live="polite"`、`aside` 标签「演示引导」；键盘 Tab 可聚焦当前高亮控件；`prefers-reduced-motion` 下高亮动画 `animationName: none`；完成态进度「演示完成，共 18 步」、采纳文案与流程摘要、声明未调用真实 AI/未扣积分/未写入真实账号数据、自动滚入视野且不抢焦点；上一步、刷新回第 1 步、重新开始回第 1 步并重置视图、退出链接 `href="/resumes"` 且点击回到用户中心；演示期间 Network 记录业务 `/api` 请求 0 条、下载 0 次、`window.print` 0 次、`localStorage`/`sessionStorage` 仅登录会话键无业务写入、退出后真实账号简历列表与积分（`balance=100, exempt=false`）不变；控制台无新增 warning/error。
- 第 6 节：拦截所有发往后端（`:8000` 及非 `:3000` 的 `127.0.0.1`）的请求，`/demo` 仍从第 1 步走到第 18 步完成态，被拦截请求 0 条。
- 第 7 节：375×812 视口走完 18 步与完成态：引导卡在上方、舞台在下方；第 1/3/7/8/10/12/14/16/18 步与完成态 `documentElement.scrollWidth`/`body.scrollWidth` 均 ≤ 375（无页面级横向溢出）；修复前第 4 步模态框内目标被引导卡遮挡的问题在 375px 全程点击中不再出现。
- 已知非阻断噪声（不属本任务改动）：Windows 上 Next 16.5.3 本地 RSC prefetch 404（`__PAGE__.txt?_rsc=`）仅控制台记录，不影响功能；QA 脚本对负向用例故意触发的 401/409/400/500 网络日志做了显式过滤。

## 验收条件

| 验收条件 | 证据（测试名、命令输出或可观察结果） | 结论 |
|---|---|---|
| 1. 无 `?next=` 登录/注册后落 `/resumes` 显示「用户中心」；`?next=/workspace?resume_id=xxx` 仍跳深链 | QA 第 1 节：未登录 `/resumes` → `/login?next=%2Fresumes` → 登录落 `/resumes` 标题「用户中心」；注册无 next 落 `/resumes`；带 `?next=/workspace?resume_id=...` 登录/注册均跳该深链；非法 next 回退 `/resumes` | 通过 |
| 2. `/resumes` 显示标题、账号信息区（用户名、积分、修改密码、登出）与演示入口；简历列表全操作回归 | QA 第 1/2/3 节：标题「用户中心」、用户名、demo 账号「免扣」/普通账号「100 积分」、修改密码与登出、演示入口指向 `/demo`；新建/重命名（含空校验与接口失败）/标记投递/淘汰/「查看」只读入口/复制（含提交中禁用）/删除（取消与确认）/刷新/加载失败重试/未保存确认全部通过 | 通过 |
| 3. 点击演示入口进 `/demo`；引导面板显示第 x/N 步与说明并高亮当前控件；输入/编辑/删除禁用；点错或非高亮不推进 | QA 第 5 节：用户中心「进入演示」→ `/demo` 第 1/18 步；每步唯一 `data-demo-active="true"` + 「点这里」；非高亮点击不推进并出提示；演示舞台表单/编辑/删除/选择文件禁用只读（`demo-steps.test.ts` 另验证 18 步派生与 pt-01 勾选） | 通过 |
| 4. 按引导走完全部步骤（信息库选点、快照、导出菜单、AI 增强四项），每步预置内容与结果；支持上一步、重新开始、退出回 `/resumes` | QA 第 5 节桌面 18 步全走通：pt-01 勾选、创建/查看快照、导出菜单四项与 PNG 预设、解析 JD、带入所选点、补充项目细节、使用预设回答、导入简历与使用示例导入、优化项目描述；上一步/重新开始/刷新/退出（固定 `/resumes`）通过 | 通过 |
| 5. 演示全程无真实 LLM 调用/积分扣费/账号数据写入（无业务 `/api` 请求）；退出后账号简历与积分不变；后端不可用时仍能走通 | QA 第 5/6 节：业务 `/api` 请求 0、下载 0、`window.print` 0、存储无业务写入、退出后真实账号简历与积分不变；拦截后端请求后 18 步走通且被拦截 0 | 通过 |
| 6. 顶部「导出」四项：`.md` 与 `format=markup` 一致、`.txt` 与 `format=text` 一致、PDF 进入打印视图并调用 `window.print()`、PNG 单张完整长图（A4 宽、文件名同标题）；任一路失败显示可读错误 | QA 第 4/4i 节：MD/TXT 内容逐字节等于接口响应；PDF 打印根 794×1147 白底仅含简历、标题为文件名、打印后取消无报错；PNG `1588×2110` 白底有效长图且高度覆盖离屏完整内容、文件名 `导出回归_测试_简历_.png`；导出失败提示、PNG 捕获失败归一错误且其它格式仍可用；只读快照可导出 | 通过 |
| 7. 「功能」弹窗无「导出」页签，一级入口仅信息库/AI 增强（可用时）/快照；`?tab=export` 不展开模态框；其余 `?tab=` 与面板状态保留回归通过 | QA 第 4 节：弹窗内无导出入口、`?tab=export` 模态框不展开且页面可用、各 `?tab=` 定位与状态冻结、Esc/关闭同步 URL、关闭再开保留输入、无 AI 降级均通过；代码 grep `ExportPanel|export-panel|tab=export` 0 匹配（5.1） | 通过 |
| 8. 未登录访问 `/demo` 跳登录页并回跳 `/demo`；未登录访问 `/resumes` 按既有行为跳登录并回 `/resumes` | QA 第 1 节：`/demo` → `/login?next=%2Fdemo` → 回 `/demo`；`/resumes` → `/login?next=%2Fresumes` → 回 `/resumes` | 通过 |
| 9. 前端 lint/tsc/build 通过，静态导出新增 `/demo`；既有页面不回归；无后端或数据库改动 | `npm run lint` 0 错误、`npx tsc --noEmit` 0 错误、`npm run build` 输出 8 条静态路由含 `/demo`；12 个前端测试文件 11 个通过（`plain-text-to-source` 历史 fixture 缺失已记）；`git diff --stat 2ba6ec2 -- backend` 为空；QA 第 1–4i 节既有页面回归无新增失败 | 通过 |

## 未覆盖的范围

- 浏览器与设备：仅用 Edge（Chromium 内核）在 1440×900 与 375×812 两个视口走查；Firefox、Safari、移动端真实设备、平板/其它视口宽度及触屏手势未实测。
- 物理打印：`window.print()` 调用、打印根内容与 `@media print` 样式已验证，并另用 Edge `page.pdf()`（Chromium 打印管线）对修复后的 portal 打印根生成真实 A4 PDF 核对（1 页、9 段项目内容完整、页面标题/界面未混入、修复前 5 页含 4 页空白的问题不复现）；但真实打印机纸面输出、Safari/Firefox 打印分页与最终文件排版外观未人工目检。
- PNG 视觉：校验 PNG 签名/IHDR/尺寸/白底/非截断高度/字节大小，未做逐像素比对或字体渲染差异人工检查。
- 读屏：验证 `aria-live="polite"`、`role="dialog"`、`aria-label`、键盘 Tab 聚焦与 `prefers-reduced-motion`，未在真实 NVDA/JAWS/VoiceOver 中实读。
- 演示不涉及真实 LLM 调用、真实注册登录/修改密码/积分管理页面（按提案范围）；演示中预置「导入简历」「草稿审阅」等只验证预设展示与流程推进，不验证真实 AI 输出质量。
- 后端导出接口不新增 PDF 枚举（仍只有 `markup|text`；`format=pdf` 返回 422 为既有契约，未改动）。

## 交付

### 变更说明（给使用者与运维）

- 用户中心：`/resumes` 标题改为「用户中心」，保留既有简历列表全部管理功能（新建、重命名、标记已投递/已淘汰、查看、复制、删除），新增账号信息区（用户名、积分余额、修改密码、登出）与「演示使用」入口（指向 `/demo`）；顶部原有登出按钮移入账号信息区。
- 登录/注册落地：无 `?next=` 时登录或注册成功默认落 `/resumes`（不再落 `/workspace`）；带 `?next=` 的深链（如 `/workspace?resume_id=...`、`/demo`）仍优先，非法 next 回退 `/resumes`，登录/注册互跳链接不保留 next。
- 演示模式：新增独立静态页 `/demo`（走 `SessionGate`，未登录跳 `/login?next=%2Fdemo` 并回跳），全部内容为纯前端预置数据（档案、6 个项目/18 个经历点、3 份简历、模拟 JD/追问/导入预览/草稿审阅），提供 18 步引导：我的简历列表 → 信息库（档案/项目/经历点并勾选 pt-01）→ 生成/查看快照 → 导出菜单四项与 PNG 预设结果 → AI 增强全部（JD 匹配选点、经历补齐追问、导入简历预览、草稿审阅）→ 完成态。演示期间不发起任何业务 `/api` 请求、不调用真实 LLM、不扣积分、不读写真实账号数据；页面只读，每步唯一高亮当前目标（`data-demo-target` + `data-demo-active` + 品牌色描边/脉冲 + 「点这里」徽标），只有点对推进，非高亮控件只提示「请点击高亮的「…」继续」；引导面板显示「演示模式」「第 x / 18 步」（完成态「演示完成，共 18 步」）、说明与提示，支持上一步（第 1 步禁用）、重新开始、退出回用户中心（固定 `/resumes`）；刷新重置回第 1 步；完成态展示采纳文案、流程摘要与「未调用真实 AI、未扣积分、未写入真实账号数据」。演示内导出仅展示预设菜单与结果，不产生真实下载或打印。桌面（≥ lg）左侧固定引导栏 + 右侧舞台，窄屏（< lg）上方引导卡 + 下方舞台；目标滚入可视区域不抢焦点；`prefers-reduced-motion` 下禁用高亮脉冲。
- 导出入口调整：编辑页顶部按钮从「导出 .md」改为「导出」下拉菜单，固定四项：`Markdown (.md)`（后端 `format=markup`）、`纯文本 (.txt)`（`format=text`）、`PDF（打印另存）`、`PNG 长图 (.png)`（纯前端 `html-to-image` 单张 A4 宽完整长图，不上传后端）；仅导出当前打开的简历；文件名按 `safeFilename` 净化（`\ / : * ? " < > |` 替换为 `_` 并 trim）；PNG 超过画布高度上限（16000px）或面积上限（约 1600 万像素）自动降为 1x；任一路失败显示可读错误且其它格式仍可用。打印根与 PNG 离屏根在导出期间按需挂载，不依赖弹窗生命周期；打印根经 `createPortal` 挂到 `document.body` 顶层，`@media print` 用 `display:none` 隐藏其余 body 子节点（真实另存 PDF 不再产生空白页）；导出菜单支持方向键/Home/End 键盘导航并在打开时聚焦首项。
- 「功能」弹窗移除「导出」页签与 `ExportPanel`，一级入口保留信息库 / AI 增强（可用时）/ 快照；旧 `?tab=export` 按未知 tab 处理，模态框不展开；其余 `?tab=` 键与面板状态冻结行为不变。
- 依赖与后端：新增精确锁定依赖 `html-to-image@2.3.86`；后端、数据库、API 契约与导出 `format` 枚举（仍为 `markup|text`）零改动，除 `/demo` 外无新增页面（静态路由保持 7 条既有 + `/demo` 共 8 条）。
- 顺带修复：未登录访问 `/resumes` 时 `CreditsBalance` 不再先发起 `/api/credits/balance`（消除必然 401 噪声）；窄屏（< lg）下演示模态框改为舞台文档流内渲染，避免被高亮引导卡遮挡导致目标无法点击。
- 审查修复（独立只读审查 0 CRITICAL / 2 WARNING / 8 SUGGESTION，全部修复于 `989f898` 及文档同步，详见「审查」节）：`?next=` 校验加固为独立 `safeNext`（拒绝反斜杠/控制字符/编码绕过并校验同源，非法回退 `/resumes`）；演示模态框移除名不副实的 `aria-modal`；`.txt` 菜单标签统一为「纯文本 (.txt)」；登录/注册文案改为「登录你的账号 / 进入用户中心」；PDF 打印抛错时状态可复位；PNG 捕获不再为已失败图片等满超时并新增画布面积上限；导出菜单补齐键盘模型；演示组件清理死代码与未用属性。
- 规格同步（阶段 6 已完成）：新建正式规格 `.viberigor/specs/demo-mode/spec.md`（8 需求 / 27 场景），合并 `resume-management`（7/29）、`user-auth`（10/45）、`resume-export`（9/35）、`core-workspace`（6/21）、`resume-library`（14/55）、`resume-editor`（16/68）、`workspace-ai`（13/69）；文档同步 `README.md`、`项目说明文档.md`、`.viberigor/artifacts/project/architecture/architecture.md`；`backend/API.md` 未改。详见下文「阶段 6 规格同步报告」。

### PR 描述草稿（按 `.viberigor/workflow/templates/pr-template.md`）

- **1. 需求文档与关联任务**：需求文档 `.viberigor/changes/user-center-demo/proposal.md`（推送时若已归档则为 `.viberigor/changes/archive/2026-12-30-user-center-demo/proposal.md`），设计 `design.md`、任务清单 `tasks.md` 同目录；关联 Issue：无。
- **2. 功能描述**：三件事——① 把 `/resumes` 原地升级为「用户中心」：标题改「用户中心」，保留简历列表全部管理功能，新增账号信息区（用户名、积分余额、修改密码、登出）与「演示使用」入口；登录/注册无 `?next=` 默认落 `/resumes`，`?next=` 深链（含 `/demo`、`/workspace?resume_id=...`）仍优先，非法 next 回退 `/resumes`。② 新增独立演示页 `/demo`（走 `SessionGate`）：纯前端预置数据（张明档案、6 项目/18 经历点、3 份简历、模拟 JD/追问/导入预览/草稿审阅），18 步引导覆盖核心流程与 AI 增强全部，每步唯一高亮目标（`data-demo-target` + `data-demo-active` + 品牌色描边/脉冲 + 「点这里」徽标），点对才推进、点错只提示、内容只读，全程零业务 `/api` 请求/零 AI 调用/零积分消耗/零真实账号数据写入，支持上一步/重新开始/退出回用户中心，刷新重置回第 1 步，完成态展示流程摘要与零副作用声明。③ 工作区导出从「功能」弹窗迁移到编辑页顶部「导出」下拉菜单：四格式（Markdown `.md`、纯文本 `.txt`、PDF 打印另存、PNG 长图纯前端生成），仅导出当前打开简历，删除弹窗「导出」页签与 `ExportPanel`，旧 `?tab=export` 按未知 tab 处理。
- **3. 修改范围**：全部在 `frontend/`（后端零改动）。新增：`src/lib/resume-export.ts`（safeFilename/下载/PNG 捕获/像素比）与 `resume-export.test.ts`（11 tests）、`src/lib/safe-next.ts` 与 `safe-next.test.ts`（4 tests）、`src/app/workspace/export-menu.tsx`、`src/app/demo/`（`page.tsx`、`demo-guide.tsx`、`demo-stage.tsx`、`demo-data.ts`、`demo-steps.ts`、`demo-steps.test.ts` 17 tests）。修改：`src/app/resumes/page.tsx`（用户中心）、`login/page.tsx`、`register/page.tsx`（默认落地与 `safeNext`）、`workspace/resume-editor.tsx`（导出菜单、打印/PNG 离屏根、打印 portal）、`workspace/page.tsx`（去导出页签）、`components/credits-balance.tsx`（无会话守卫）、`app/globals.css`（离屏根/打印/演示高亮样式）、`package.json`/`package-lock.json`（`html-to-image@2.3.86`）。删除：`src/app/workspace/export-panel.tsx`。规格与文档：新建正式规格 `.viberigor/specs/demo-mode/`、合并 7 份正式规格、`README.md`、`项目说明文档.md`、`architecture.md`。有意未改动：后端接口/`format` 枚举/数据库/部署（`backend/` 无 diff）；首页导航、编辑器返回链接、`snapshot-panel.tsx`、`workspace/page.tsx` 与演示第 1 步标题中的既有「我的简历」字样（指代简历列表本身，非页面标题，非本任务文案目标）；`backend/API.md`（后端契约无变化）；登录/注册互跳链接不保留 next 的既有语义。
- **4. 实现方案**：见 `design.md` D1–D9。要点：演示页用纯函数 `deriveDemoView(stepIndex)` 派生全部视图状态（`demo-steps.ts` 0..18 可测），`page.tsx` 只存 `stepIndex`/`hint`，预置数据独立于 `apiClient`/存储；高亮用唯一 `data-demo-target` 匹配 + `data-demo-active` 属性驱动 CSS 描边/脉冲/徽标，步骤变化滚入可视区不抢焦点；零副作用靠「不引入任何业务请求代码路径」+ 引导层拦截非高亮点击保证，QA 用 Network 记录与后端拦截双重复核。导出：`ExportMenu`（Radix Popover，四项固定顺序，方向键/Home/End roving focus）+ `resume-editor.tsx` 持有导出状态；PNG 用 `html-to-image` 动态 import + 离屏真实 `ResumePreview`（794px 宽）+ 自适应像素比（高度 >16000px 或面积 >1600 万像素降 1x）+ 等字体/图片两帧后 `toBlob`；PDF 复用 `format=markup` 解析渲染，打印根经 `createPortal` 挂 `document.body` 顶层，`@media print` 只保留打印根（`display:none` 其余 body 子节点）。放弃方案：不新增后端 PNG 接口、不给真实页面加演示开关、不手写 canvas 重绘（理由见 design.md D3/D4/D6）。
- **5. 测试与验证**：见 `verification.md` 各节。`cd frontend && npm run lint`（退出 0）、`npx tsc --noEmit`（退出 0）、`npm run build`（退出 0，静态导出 8 路由含 `/demo`）；纯函数测试 12 文件 11 通过（`resume-export` 11、`safe-next` 4、`demo-steps` 17 等），唯一失败为历史 fixture 缺失（基线已记）；`npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org` → `found 0 vulnerabilities`；真实 Edge 浏览器 QA（临时 PG 18.6 + uvicorn + 静态导出，1440×900 与 375×812）最终一轮 **381/381 通过 0 失败**（登录落地与深链/用户中心回归/改密登出/模态框与四格式导出/只读导出/演示 18 步与零副作用/后端不可用离线走通/375px 无溢出）；真实另存 PDF 用 Edge `page.pdf()` 复核为 1 页无空白页；规格一致性 10/10 任务、20/20 需求、98/98 场景、9/9 设计决定（校正后）；独立只读代码审查 0 CRITICAL / 2 WARNING / 8 SUGGESTION 全部修复于 `989f898`；`check-commit-msg.sh --range 2ba6ec2..HEAD` 退出 0。
- **6. 影响与风险**：纯前端变更，API 契约、数据库、部署与环境变量零改动；新增依赖仅 `html-to-image@2.3.86`（锁定精确版本，audit 0 漏洞）；静态路由 7→8（新增 `/demo`）；`/resumes` 标题变「用户中心」、登录/注册默认落点从 `/workspace` 变 `/resumes`、编辑器顶部导出按钮变下拉菜单、`?tab=export` 不再展开模态框，均为本任务约定的行为变化（正式规格已同步）。回退：`git revert` 本任务提交区间即可，无数据迁移、无配置变更、无遗留状态（演示页无持久化，导出走既有接口）。
- **7. 效果展示**：无（QA 走查脚本、日志与生成的 PDF 均在临时目录未入库；功能行为见第 5 节命令与 `verification.md` 记录）。
- **8. 其他说明**：未覆盖项（Firefox/Safari、真实打印机、PNG 逐像素比对、真实读屏实读、375px 之外视口）如实记录在 `verification.md`「未覆盖的范围」；审查修复 10 条全部处理、无残留；既有已知噪声（Windows Next 16.5.3 静态导出 RSC prefetch 404 控台记录、`plain-text-to-source.test.ts` 历史 fixture 缺失）沿用基线；`html-to-image` 为运行时动态 import，不影响首屏包。需要 Reviewer 重点看：`demo-stage.tsx` 的 18 步派生与高亮匹配、`resume-editor.tsx` 的打印 portal 生命周期、`safe-next.ts` 的校验边界。
- **9. 提交前自检**：只勾实际做到项——PR 仅含本任务改动（范围 diff 已核对，`backend/` 为空）；Lint/类型/测试已在最终代码提交 `989f898` 运行（见第 5 节）；验收条件 9/9 逐条有证据；文档（正式规格 8 份、README、项目说明文档、架构）已随本任务更新，`backend/API.md` 已确认无需更新；第 6 节已写明影响与回退；diff 无密钥/凭证/个人数据/本机路径（QA 地址与临时路径仅在临时目录脚本中）。

### 阶段 6 规格同步报告

#### 一、门禁前要用户处理的

无（全部能力合并/新建成功，无阻塞、无 `TBD` Purpose、无退役能力）。

#### 二、本次同步明细

- `.viberigor/specs/demo-mode/spec.md`：**新建**（8 需求 / 27 场景，Purpose 取自规格变更原文）。
  - 新增（8 条）：演示入口与会话门（5 场景）、零副作用隔离（3）、预置只读数据与刷新重置（3）、步骤引导与唯一高亮（3）、点对推进与点错不推进（4）、演示流程覆盖与预设结果（4）、上一步、重新开始与回退（4）、完成态（1）。
- `.viberigor/specs/resume-management/spec.md`：**合并**（7 需求 / 29 场景）。
  - 修改（1 条）：管理页列表与入口（4→8 场景；页面更名「用户中心」、新增账号信息区与「演示使用」入口，场景重写）。
- `.viberigor/specs/user-auth/spec.md`：**合并**（10 需求 / 45 场景）。
  - 修改（1 条）：前端登录、注册页与会话门（7→12 场景；无 `next` 默认进用户中心、`/demo` 纳入会话门；原正式规格场景「注册成功直接进入工作区」在规格变更中有意改写为「无 next 登录与注册默认进入用户中心」）。
- `.viberigor/specs/resume-export/spec.md`：**合并**（9 需求 / 35 场景）。
  - 修改（1 条）：浏览器打印另存 PDF（2→4 场景；入口改为编辑页顶部「导出」菜单并只针对当前打开简历）。
  - 新增（1 条）：PNG 完整长图导出（4 场景）。
- `.viberigor/specs/core-workspace/spec.md`：**合并**（6 需求 / 21 场景）。
  - 修改（3 条）：工作区入口相互独立（7→8 场景；入口去掉「导出」、`?tab=export` 按未知值收起）、导出为 Markdown 与纯文本（2→3 场景；指向编辑页顶部四格式菜单）、无 Key 时工作区可用（2→2 场景）。
- `.viberigor/specs/resume-library/spec.md`：**合并**（14 需求 / 55 场景）。
  - 修改（2 条）：功能区两部分切换（6→6 场景；一级入口去掉「导出」；原正式规格场景「切换到快照或导出入口」在规格变更中有意改写为「切换到快照入口」）、简历信息库入口与地址栏定位（5→6 场景；`?tab=` 合法键去掉 `export`）。
- `.viberigor/specs/resume-editor/spec.md`：**合并**（16 需求 / 68 场景）。
  - 修改（1 条）：编辑页与实时预览（7→8 场景；顶部按钮从「导出 .md」改为「导出」四格式菜单，导出当前简历）。
- `.viberigor/specs/workspace-ai/spec.md`：**合并**（13 需求 / 69 场景）。
  - 修改（2 条）：AI 增强入口按 Key 显示（6→6 场景；入口清单去掉「导出」）、意图确认与窗口状态冻结（4→4 场景）。

自检：8 份正式规格均无 `## ADDED/MODIFIED/REMOVED/RENAMED Requirements` 标题，所有需求位于唯一 `## Requirements` 下；修改/新增的需求块与规格增量逐字节一致，均含 SHALL/MUST 与符合 WHEN/GIVEN+THEN 的场景；未提及的需求块与改前逐字节一致且顺序不变；无同名需求、无 `\ufffd`；8 份均判定为已同步。说明：`resume-editor` 的既有需求「编辑模式优化（P0+P1）」为历史遗留的非本变更块（无 SHALL/MUST 与 `#### Scenario:` 标题，正文用子标题与条目描述），本次未触碰，保持原样。同步脚本：`C:\Users\ThinkPad\AppData\Local\Temp\opencode\ucd-qa\sync_specs.py`，自检脚本：`C:\Users\ThinkPad\AppData\Local\Temp\opencode\ucd-qa\check_specs.py`（输出 `SPEC_SELF_CHECK_OK`）。未改动需求目录内的规格增量原文与未涉及的正式规格。

文档同步：`README.md`（产品简介、核心功能、项目结构、页面清单：登录/注册默认落地、用户中心 `/resumes`、演示模式 `/demo`、工作区导出四格式、`?tab=` 去掉 `export` 且旧 `?tab=export` 按未知值处理）、`项目说明文档.md`（能力边界、账号与演示、2.3 导出四格式/PNG、3.1 页面清单与 3.2 使用流程、项目结构、已知限制）、`.viberigor/artifacts/project/architecture/architecture.md`（前端页面与 `lib` 模块说明）；`backend/API.md` 未改（后端接口与 `format` 枚举无变化）。

本任务记下的范围外问题：无。

### 交付状态

- **本地提交**：已完成（阶段 1–4、阶段 5 QA 缺陷修复与文档、审查修复 `989f898`、阶段 5–6 验证与规格/文档同步均已本地提交，`check-commit-msg.sh --range 2ba6ec2..HEAD` 退出 0）。
- **推送**：已完成（2026-12-30，用户当次明确同意「push」后执行 `git push origin main`，范围 `6814f48..2d64dc8` 共 22 个本地提交，含本任务全部阶段提交与此前已完成未推送的 credits-billing 等变更；远端提示仓库已迁移 `SinanHammer/fluxcv` → `Jin-sjh/fluxcv`，已按提示更新本地 `origin` URL，推送经重定向成功；随后记录推送结果的 `71bace3` 一并推送，远端 GitHub Actions run `52683653224` 三 job（backend pytest + pip-audit、frontend tsc/lint/build/audit、commit-messages）全部 success）。
- **创建 PR**：未做（未获用户当次明确同意；PR 描述草稿见上）。
- **合并**：未做（未获用户当次明确同意）。
- **发布**：未做（未获用户当次明确同意）。
- **阶段 6（规格与文档同步）**：已完成——新建正式规格 `.viberigor/specs/demo-mode/spec.md`（8 需求 / 27 场景），合并 `resume-management`（7/29）、`user-auth`（10/45）、`resume-export`（9/35）、`core-workspace`（6/21）、`resume-library`（14/55）、`resume-editor`（16/68）、`workspace-ai`（13/69），自检脚本输出 `SPEC_SELF_CHECK_OK`；`README.md`、`项目说明文档.md`、`.viberigor/artifacts/project/architecture/architecture.md` 已同步；`backend/API.md` 未改（后端契约零变化）；未改动需求目录内的规格增量原文。
- **阶段 7（归档）**：已完成——`knowledge.md` 已写（`modules`/`tags`/`problem_type` 已填）；需求目录整体归档到 `.viberigor/changes/archive/2026-12-30-user-center-demo/`（归档前核对 `change.yaml`/`proposal.md`/`design.md`/`tasks.md`/`verification.md`/`knowledge.md`/`specs/` 齐全，`tasks.md` 10/10 勾选，正式规格已同步且自检通过）；`.viberigor/artifacts/project/context/baseline.md` 已更新（前端 lint/tsc/build 8 路由、纯函数测试 11 文件通过、QA 381/381、审查 10 条全修复）；`workflow-state.md` 已记录阶段 4–7 并关闭执行段 70。
- **范围外问题**：无新增（`.viberigor/issues.md` 无本任务条目）。
