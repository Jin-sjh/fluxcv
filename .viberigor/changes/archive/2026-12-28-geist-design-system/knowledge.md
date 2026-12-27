---
modules: [frontend/design-system, frontend/ui, workflow/browser-qa]
tags: [Geist, Tailwind opacity modifiers, CSS 变量令牌, next/font/local, 静态导出, frontend/dist, 移动端横向溢出, Playwright QA, 视觉重构]
problem_type: 架构
---

# 经验记录：geist-design-system

## 现象

- 在 `tailwind.config.ts` 里用 `var(--token)` 定义颜色并在类名上使用透明度修饰符（如 `bg-ink/30`、`border-error/20`、`bg-link-soft/60`）时，透明度类不生效或颜色表现不符合预期。
- 390px 视口下 `/workspace` 出现 11px 横向溢出（`scrollWidth=401`，视口 390），溢出源是简历编辑器头部不换行的右侧操作区（`保存 .md` 等按钮被推出屏幕）。
- 运行 `next dev` 期间直接执行 `next build` 会互相改写 `frontend/dist` 导致构建/页面异常；构建后 `frontend/dist` 会被换成静态导出并与仓库已提交内容大量冲突。
- 首页 hero 静态渐变文字与 mesh 背景叠加会形成两套装饰系统，观感与 Geist 的单装饰克制原则冲突。

## 根因

- Tailwind 只对能解析为通道值的颜色生成透明度变体；CSS 变量在构建时无法被 Tailwind 拆成 alpha 通道（即便变量值是 hex），因此 `/<alpha>` 修饰符不可靠。将令牌在 `tailwind.config.ts` 中写死为 hex 值（同时保留 `globals.css` 的 CSS 变量供非 Tailwind 样式使用）即可让透明度变体正常生成。
- 编辑器头部是 `flex h-14 items-center justify-between`，右侧操作区 `shrink-0` 且不换行；在 390px 下左右两个不换行组宽度之和超过容器宽度，又没有 `overflow-x` 裁剪，导致页面整体横向滚动。
- `frontend` 为 `output: 'export'` 且 `distDir: 'dist'`，`next dev` 与 `next build` 共用该目录；仓库又提交了旧的 `frontend/dist`，所以构建后必须还原。
- 静态导出下 `next/font/local` 会随构建产物打包字体与 CSS 变量，仓库已有的 `frontend/src/app/fonts/GeistVF.woff`、`GeistMonoVF.woff` 可直接使用，无需新增依赖。

## 失败的尝试

- 只改 `globals.css` 的 shadcn HSL 变量：旧页面大量使用 `slate-*`、`blue-*` 与硬编码 hex，仅改 CSS 变量无法覆盖，视觉仍然杂乱。
- 保持令牌为 `var(--token)` 再补透明度类：透明度修饰符仍无法作用到变量，最终改为在 Tailwind 配置中使用 hex 令牌，并顺带把 `slate`/`blue`/功能色重映射到 Geist 阶梯，让未逐文件改动的类名自动继承。
- 仅在编辑器头部加 `flex-wrap`：右侧仍被挤成两行且影响桌面布局；最终改为 `<sm` 纵向堆叠、`sm+` 恢复横向，并让 `sm` 按钮内边距在窄屏收紧。
- 新增 `rounded-panel`/`rounded-pill`/`shadow-level-*`/`text-body-*` 等自定义 token 后未注册进 `tailwind-merge`：`cn("rounded-xl", "rounded-panel")` 会同时保留两个类，最终由生成 CSS 的先后顺序决定胜者（`.rounded-panel` 排在 `.rounded-xl`/`.rounded-pill` 之前，16px 面板实际退回 12px 或 64px）；只靠 Tailwind 配置无法解决。

## 有效的方案

- **令牌与重映射**：`tailwind.config.ts` 定义 `canvas/elevated/ink/body/mute/faint/hairline/hairline-soft/link/link-deep/link-soft/violet/cyan/pink/magenta/error/warning` 等 hex 令牌，新增 Geist 字号、字重（上限 600）、圆角（6/12/16/64/9999px）、轻阴影与 `maxWidth.container=1200px`；同时把 `slate`/`blue`/`red`/`green`/`emerald`/`indigo`/`orange`/`amber` 重映射到 Geist 值覆盖遗留类名；在 `lib/utils.ts` 用 `extendTailwindMerge({ extend: { theme: { radius, shadow, text } } })` 注册自定义 token，保证 `rounded-xl`/`rounded-pill`/`shadow-none`/`text-body-lg` 被调用方 token 正确覆盖。
- **对比度与单一主按钮 hover**：正文/描述/未激活 Tabs/页脚/浅底 eyebrow 使用 `text-body`（`#4d4d4d`），`text-mute` 只用于图标等非话语元素，深色信息带用 `text-faint`（在 `#171717` 上约 6.9:1）；小字号行内链接用 `text-link-deep` 且默认带下划线；ink 主按钮统一 `hover:bg-ink/85`；destructive Badge 用 `text-error-deep`；功能弹窗与对话框为大面板时用 `bg-elevated`。
- **字体**：`layout.tsx` 用 `next/font/local` 挂载 `GeistVF.woff` 与 `GeistMonoVF.woff` 为 `--font-geist-sans`/`--font-geist-mono`，`body` 使用 `bg-canvas font-sans text-ink antialiased`，保留 Inter/Arial 与 JetBrains/IBM Plex Mono 回退。
- **共享组件**：Button 默认黑底白字 6px、outline 白底 hairline、`lg` 全圆角、`icon` 圆形；Card 12px 扁平 hairline；Dialog 16px 面板 + level-2 轻阴影；Tabs 胶囊分段；Badge/SecretInput 统一令牌。简历预览 `resume-preview.tsx` 与主题预设色板不改，避免影响导出文档。
- **页面**：首页按 hero mesh → 数据条 → hairline 卡片 → 深色中性 AI 信息带 → 流程/对比/信任 → 浅色黑字 CTA 带（黑色胶囊按钮）→ 灰底页脚；移除渐变标题文字，只保留 mesh 一处装饰。
- **响应式修复**：`resume-editor.tsx` 头部改为 `flex-col sm:flex-row` 并允许操作区换行；`button.tsx` 的 `sm` 尺寸使用 `px-2 sm:px-2.5`；修复后 390/768/1440/1920 全页面无横向溢出。
- **浏览器 QA**：用 Playwright 真实 Chromium 驱动 `localhost:3000`，每页记录 `window.innerWidth`/`document.documentElement.scrollWidth` 判断溢出，读取 `getComputedStyle(body)` 验证字体与背景色，并监听 console/pageerror/requestfailed；公共页用独立未登录上下文，登录后复用同一上下文检查工作区/简历页。

## 验证证据

- 静态检查：`cd frontend && npx tsc --noEmit` 退出码 0；`npm run lint` 输出 `✔ No ESLint warnings or errors`。
- 构建：`cd frontend && npm run build` 成功（9/9 静态页，Next.js 14.2.35），随后 `git restore --source=HEAD --staged --worktree -- frontend/dist` 与 `git clean -fd -- frontend/dist` 还原 `frontend/dist`。
- 浏览器 QA：`%TEMP%\opencode\geist-qa.py`（390/768/1440 共 17 页）+ `geist-qa-1920.py`（1920 共 4 页），全部 `overflow=False`，`console_errors=[]`、`page_errors=[]`、`failed_requests=[]`，`anchor_features_visible=true`；`geist-style-check.py` 实测登录卡片 16px、功能弹窗 16px/`rgb(255,255,255)`、Tabs 64px、390 无溢出；报告与截图存于 `%TEMP%\opencode\geist-after\`。
- 旧色值搜索：`frontend/src/**/*.{ts,tsx,css}` 中 `#2563EB|#eef4ff|#3b66f5|#2c55e0|#f5f6f8|#f3f5f9|#e9ecf2` 命中 0（简历预览/主题预设中的其他色值按设计保留）。
- 独立只读审查：0 CRITICAL / 5 WARNING + 4 SUGGESTION；W1–W4、S1、S3 修复后复跑 lint/tsc/build 与 QA 通过，W5（编辑器头部响应式最小调整）与 S2（pill Tabs/圆形 icon 按钮）按设计保留并记录理由。

## 预防

- 新增 Tailwind 语义颜色令牌时，在 `tailwind.config.ts` 写 hex 值而不是 `var(--x)`，确保 `/alpha` 修饰符可用；如需同步 CSS 变量，两处值保持一致。
- 新增自定义 `borderRadius`/`boxShadow`/`fontSize` token 时，同时在 `lib/utils.ts` 的 `extendTailwindMerge` 里登记对应 `theme.radius`/`theme.shadow`/`theme.text`，并用 `cn("rounded-xl", "rounded-panel")` 之类断言或浏览器 `getComputedStyle` 验证覆盖顺序；否则 `cn()` 会保留冲突类，样式由 CSS 生成顺序偶然决定。
- 改动编辑器/工作区头部或工具栏的宽度与 `shrink-0` 时，在 390px 视口跑一次 Playwright 溢出检查，优先让容器换行/纵向堆叠而不是裁切。
- 运行 `npm run build` 前确认 3000 端口没有 `next dev` 进程；构建后按 `.viberigor/rules/scopes/frontend.md` 还原并清理 `frontend/dist`，不提交构建产物。
- 静态导出 + `next/font/local` 场景优先使用本地字体文件与 CSS 变量，不引入外部字体网络请求；浏览器 QA 同时断言 `getComputedStyle(body).fontFamily` 与 `backgroundColor` 以确认令牌真正生效。
