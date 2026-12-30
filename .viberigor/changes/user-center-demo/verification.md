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

## 回归验证

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|

## 审查

| 意见 | 来源 | 处理 |
|---|---|---|

## QA

- 环境：临时 PostgreSQL 18.6（`127.0.0.1:55600`，库 `fluxcv_qa_ucd`）、后端 uvicorn `127.0.0.1:8000`（`FLUXCV_DEMO_ACCOUNT_ENABLED=true`、普通注册 100 积分）、`frontend/dist` 静态服务 `127.0.0.1:3000`（修复后重新 `npm run build` 生成）；浏览器 Edge（Playwright，桌面 1440×900 与窄屏 375×812）。走查脚本与日志在临时目录 `ucd-qa/`，不纳入仓库。
- 结果：最终一轮 **381/381 项断言通过，0 失败**（第 4 轮，修复 `e3b6863`/`a3bd6b5` 后重跑；其中 1 条「演示全程无真实文件下载」断言在脚本中重复计数）。分节：1 登录/注册落地与深链 20；2 用户中心与简历管理回归 18；3 修改密码与登出 7；4 工作区模态框与导出 40；4i 只读快照导出 5；5 演示页 18 步全流程与副作用 188；6 后端不可用时离线走通 92；7 375px 窄屏 11。
- 第 1 节：未登录 `/demo` → `/login?next=%2Fdemo` 并登录后回跳 `/demo`；未登录 `/resumes` → `/login?next=%2Fresumes` 并登录后落 `/resumes`「用户中心」；demo 账号积分显示「免扣」、普通新注册账号 100 积分；注册无 `next` 落 `/resumes` 并显示用户名；登录/注册互链保留 `next` 深链；带 `?next=/workspace?resume_id=...` 与 `next=/demo` 登录/注册后跳深链；`//evil.com`、`https://evil.com` 等非法 next 回退 `/resumes` 且互链不保留 next；错误密码 401 与重复注册 409 内联报错且保留输入。
- 第 2 节：在用户中心新建简历跳 `/workspace?resume_id=...`；列表 2 份；重命名为空本地校验；重命名接口 500 保留输入并内联报错；重命名成功刷新；标记已投递（空公司本地校验、成功后出现「标记已淘汰」）；标记已淘汰成功并出现「查看」只读入口；复制提交中禁用行按钮（页面内 monkeypatch `fetch` 延迟 `/copy` 验证「复制中…」禁用与同排按钮共 8 个禁用）；复制成功新增 1 份（副本标题「（副本）」）；删除取消数量不变、确认删除成功并刷新；列表加载失败提示与重试恢复；刷新列表保持数量；未保存修改时点击「我的简历」取消确认后留在编辑页（`window.confirm` 保留）。
- 第 3 节：修改密码（旧密码错误/新密码校验/成功后旧会话失效回登录页）与登出清会话回登录页；控制台在负向断言（401/409/400）之外无新增 warning/error。
- 第 4 节：编辑页顶部「导出」菜单固定四项 `Markdown (.md)`、`Markdown (.txt)`、`PDF（打印另存）`、`PNG 长图 (.png)`；`.md`/`.txt` 下载内容分别与 `GET .../export?format=markup|text` 一致且文件名按 `safeFilename` 规则（`导出回归:测试/简历?` → `导出回归_测试_简历_`）；PDF 点击后 `window.print` 被调用 1 次，打印根已挂载（`794×1147`、白底、仅含简历内容，`title` 为导出文件名）且取消打印无报错；PNG 下载 `导出回归_测试_简历_.png`，PNG 签名与 IHDR 有效、620117 字节、`1588×2110`（约 A4 宽 2x、高度随内容），与离屏根 `794×1055` 2x 高度 `2110` 一致（无截断），离屏根背景 `rgb(255,255,255)`；导出请求失败时 PNG 显示可读错误并解锁菜单；PNG 捕获失败显示归一可读错误且其它格式仍可用；导出前存在未保存修改时，导出内容不包含未保存标记（仅导出已保存源码）；「功能」弹窗无导出页签/入口；`?tab=export` 不展开模态框（`visible=0`）且页面可用；其余 `?tab=` 键（overview/profile/entry/ai/select/snapshot 等）与状态冻结、Esc 关闭并同步 URL、关闭后 URL 移除 `tab` 回归通过；AI 不可用时「AI 增强」入口隐藏与 `?tab=ai` 降级到信息库；模态框关闭再开保留面板状态；控制台无新增 warning/error。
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
| 9. 前端 lint/tsc/build 通过，静态导出新增 `/demo`；既有页面不回归；无后端或数据库改动 | `npm run lint` 0 错误、`npx tsc --noEmit` 0 错误、`npm run build` 输出 8 条静态路由含 `/demo`；10 个前端测试文件通过（`plain-text-to-source` 历史 fixture 缺失已记）；`git diff --stat 2ba6ec2 -- backend` 为空；QA 第 1–4i 节既有页面回归无新增失败 | 通过 |

## 未覆盖的范围

- 浏览器与设备：仅用 Edge（Chromium 内核）在 1440×900 与 375×812 两个视口走查；Firefox、Safari、移动端真实设备、平板/其它视口宽度及触屏手势未实测。
- 物理打印：只验证 `window.print()` 调用、打印根内容与 `@media print` 样式；真实打印机/另存 PDF 的最终文件外观未人工目检。
- PNG 视觉：校验 PNG 签名/IHDR/尺寸/白底/非截断高度/字节大小，未做逐像素比对或字体渲染差异人工检查。
- 读屏：验证 `aria-live="polite"`、`role="dialog"`、`aria-label`、键盘 Tab 聚焦与 `prefers-reduced-motion`，未在真实 NVDA/JAWS/VoiceOver 中实读。
- 演示不涉及真实 LLM 调用、真实注册登录/修改密码/积分管理页面（按提案范围）；演示中预置「导入简历」「草稿审阅」等只验证预设展示与流程推进，不验证真实 AI 输出质量。
- 后端导出接口不新增 PDF 枚举（仍只有 `markup|text`；`format=pdf` 返回 422 为既有契约，未改动）。

## 交付

变更说明：

| 步骤 | 状态 | 链接或说明 |
|---|---|---|

本任务记下的范围外问题：无。
