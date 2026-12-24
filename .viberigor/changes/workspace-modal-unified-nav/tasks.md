# Tasks

## 1 居中模态框容器与单层四入口导航（CP1）

- [x] 1.1 用 Radix Dialog 常驻容器替换 `page.tsx` 自研抽屉，落定居中尺寸、自绘遮罩与关闭路径
  - Files: `frontend/src/app/workspace/page.tsx`
  - Steps: 把 `page.tsx:433-631` 的 `<aside role="dialog">` 抽屉替换为 `<Dialog modal={false} open={modalOpen} onOpenChange={(open) => { if (!open) closeModal(); }}>` + `<DialogPortal forceMount>` + 自绘遮罩 `<div className="fixed inset-0 z-40 bg-slate-900/30" onClick={closeModal} aria-hidden />` + `DialogPrimitive.Content forceMount`（`max-w-[960px] max-h-[90vh] overflow-y-auto`，居中，小屏自适应全宽）；保留 `DialogTitle`「工作区功能」、关闭 X（`DialogClose`）与原「收起」按钮；用 `modalMounted` 首次打开后常驻、关闭只 `hidden`；定义 `closeModal`（置 `modalOpen=false`、删 `?tab=`，不卸载子树）；`tabParam` effect 消失分支与 Esc/遮罩/关闭 X 统一走 `closeModal`；不修改共享 `ui/dialog.tsx`。先写 Playwright 断言脚本（居中尺寸、遮罩可见、常驻 DOM、四类关闭路径与 `tab` 清理）再实现
  - Verify: `npx tsc --noEmit`、`npm run lint`、`npm run build` 均 0 错误；3000 生产构建实测：居中 960px 上限/90vh 滚动、遮罩可见、Esc/遮罩/关闭 X/`tab` 消失均关闭模态框并删 `?tab=`、关闭态编辑器主区可交互/可滚动/无 `aria-hidden` 残留、DOM 常驻未卸载

- [x] 1.2 单层四入口统一 `Tabs`，四个 `TabsContent` 常驻挂载 + 显式 `hidden`
  - Files: `frontend/src/app/workspace/page.tsx`
  - Depends on: 1.1
  - Steps: 删除顶部两按钮（`page.tsx:450-475`）与底部 `LEGACY_TABS`（`page.tsx:558-627`），改为一个 `<Tabs value={navTab} onValueChange={selectTab} activationMode="manual">`，`TabsList` 为「简历信息库」`overview`、「AI 增强」`ai`（仅 `aiAvailable`）、「快照」`snapshot`、「导出」`export`（窄屏 `grid w-full grid-cols-2 sm:inline-flex`）；`navTab` 由 `effectiveTab`（`page.tsx:382`）派生，`profile/entry/select` 映射到 `overview`；四个面板分别放进 `<TabsContent forceMount hidden={navTab !== value}>`，显式写死四处的 `hidden`；默认选中「简历信息库」。先写 Playwright 断言（四入口单一层级、逐入口仅一个面板可见、切换同步 `tab`）再实现
  - Verify: `npx tsc --noEmit`、`npm run lint`、`npm run build` 通过；实测单层四入口、无第二层导航，点击每个入口只显示对应面板且地址栏 `tab` 同步；`?tab=profile/entry/select` 下「简历信息库」高亮；375/768/1280 三档 `TabsList` 不溢出

- [x] 1.3 「功能」按钮开/关与防「关了又开」，统一关闭路径
  - Files: `frontend/src/app/workspace/page.tsx`
  - Depends on: 1.1
  - Steps: 给 `DialogPrimitive.Content` 的 `onPointerDownOutside` 与 `onInteractOutside` 增加对「功能」按钮 ref 的豁免（`event.preventDefault()`）；按钮 `onClick` 改为 `if (modalOpen) closeModal(); else selectTab(activeTab);`，`aria-expanded={modalOpen}`；核验「功能」按钮与 Esc/遮罩/关闭 X 四类关闭路径都经 `closeModal` 且不会重新打开。先写 Playwright 断言再实现
  - Verify: 实测点击「功能」打开再点击关闭（模态框保持关闭、`tab` 已删）、关闭后点其他位置不会误触发重开；Esc/遮罩/关闭 X 后焦点与按钮状态可用；CP1 用户确认外观、遮罩、单层四入口与状态保留

## 2 深链、锚点与状态保留（CP2）

- [x] 2.1 七值 `?tab=` 与 `?resume_id=` 并存及锚点滚动三类路径验证
  - Files: `frontend/src/app/workspace/page.tsx`
  - Depends on: 1.2
  - Steps: 保持 `TAB_KEYS` 七值与 `anchorFor`；在 `tabParam` effect 与 `selectTab` 中统一处理 `anchorNonce`（保证常驻 `LibraryPanel` 在 `hidden` 期间 URL 变化、从 `snapshot/export` 切回信息库、首次直接深链三类路径下，面板可见后 `library-panel.tsx:112-121` 的 `scrollIntoView` 均能触发）；`?resume_id=` 与 `?tab=` 并存时先定位简历再展开模态框；不改 `?tab=` 集合与 `history.replaceState`。先写 Playwright 断言（七值逐一直达、三类锚点滚动路径、`?resume_id=` 联合）再实现
  - Verify: 实测 `/workspace?tab=overview|profile|entry|ai|select|snapshot|export` 七个值全部直达对应入口/锚点，`/workspace?resume_id=...&tab=profile` 并存生效；不带 `tab` 或未知值模态框收起；三类锚点路径均滚动到位

- [x] 2.2 `aiAvailable` 显隐、`?tab=ai` 降级与面板中间状态保留
  - Files: `frontend/src/app/workspace/page.tsx`
  - Depends on: 1.2、2.1
  - Steps: 核验 `aiAvailable=false` 时只渲染三个入口、不显示 AI 报错，`?tab=ai` 时 `navTab` 由 `effectiveTab` 得 `overview`、显示信息库面板且不改写地址栏 `tab=ai`；`aiAvailable` 动态 false↔true 时入口与选中态同步；核验常驻挂载下展开项目卡、录入/就地编辑未提交内容、档案表单、勾选、AI 匹配结果、快照详情、导入原文与阶段提示在切 tab/关闭重开后均保留。先写 Playwright 断言再实现
  - Verify: 实测 AI 不可用/动态切换/`?tab=ai` 降级与地址栏保持；切 tab 与关闭重开后上述中间状态逐项保留；CP2 用户确认深链、锚点、内嵌弹窗与集成回归结果

## 3 用户文档措辞同步

- [x] 3.1 同步 `README.md` 与 `项目说明文档.md` 中的抽屉措辞与导航层级描述
  - Files: `README.md`、`项目说明文档.md`
  - Steps: 改写 `README.md:47,93`、`项目说明文档.md:15,64,117` 的「抽屉」「侧边抽屉」「顶部两部分」「抽屉下方保留入口」「表格行标题工作区功能抽屉」「目录树注释」为「模态框」「单层四个一级入口」，URL 参数与功能清单保持不变；`No test needed: 纯文档措辞同步，由 grep 与人工核对确认`
  - Verify: 两份文档全文 grep 无「抽屉」；URL 参数列表与功能描述逐项与改前一致；`npm run lint` 通过

## 4 集成回归与构建验证

- [ ] 4.1 浏览器集成回归（内嵌弹窗、S47 导入三行为、既有跳转与三档宽度）
  - Files: `C:\Users\ThinkPad\AppData\Local\Temp\opencode\s48-qa\*.py`（QA 脚本，非仓库产物）
  - Depends on: 1.3、2.2
  - Steps: 基于 S47 QA 脚本模式，在 3000 生产静态服务上用 Playwright 走查：模态框内嵌的点版本历史 Dialog、公司 logo 选择 Dialog 可正常开关；`onGoSnapshot`/`onGoSelect`/`onGoDraftReview`、编辑器「导出 .md」、快照「前往简历管理」跳转正常；信息库摘要条「导入简历」与 AI 增强「完整简历导入」共享 `importState`，S47 阶段提示+已耗时、成功重置、整体失败重试三行为不回归；375/768/1280 三档宽度模态框与关闭按钮可用、控制台无异常；关闭态主区可交互/可滚动/可读屏访问
  - Verify: Playwright 全部断言通过、控制台无错误；走查记录写入 `verification.md`

- [ ] 4.2 构建与类型检查收尾
  - Files: 无代码改动（`frontend/dist` 按前端目录规则还原）
  - Depends on: 4.1
  - Steps: 串行（不与 Playwright 并发）执行 `npx tsc --noEmit`、`npm run lint`、`npm run build`；核对 `git status` 无运行产物混入待提交内容
  - Verify: 三条命令均 0 错误；`git status` 仅含本变更预期文件
