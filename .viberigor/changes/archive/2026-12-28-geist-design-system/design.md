# Design

## Context

- `frontend/src/app/fonts/GeistVF.woff` 与 `GeistMonoVF.woff` 已随仓库提供，无需新增字体依赖；可通过 `next/font/local` 在根布局挂载 CSS 变量。
- 现有 `globals.css` 与 `tailwind.config.ts` 仍为 shadcn 默认 HSL 主题；页面大量使用 `slate-*`、`blue-*` 与硬编码 `#2563EB`、`#f3f5f9` 等，共享组件决定跨页一致性。
- 归档经验 `2026-12-27-ai-enhancement-unified-input` 表明工作区弹窗的滚动恢复、`forceMount` 与 Tabs 交互容易受布局/样式改动影响；本次仅改类名与视觉令牌，不调整组件结构、事件处理、条件渲染与滚动逻辑。

## Goals / Non-Goals

**Goals:**
- 建立一套可复用的 Geist 设计令牌，并在全部页面和共享组件中生效。
- 首页呈现明确的 Geist 页面节奏：hero mesh → 数据条 → hairline 卡片区 → 深色信息带 → 流程/对比/信任 → CTA 带 → 灰底页脚。
- 应用、表格、编辑器、弹窗等密集界面保持紧凑可用，视觉层级一致。

**Non-Goals:**
- 不重排信息架构、不更改页面文案与交互流程。
- 不改简历预览/打印样式与用户可选简历主题色。
- 不新增字体/图标/UI 依赖。

## Impact Analysis

- **Direct changes**:
  - `frontend/src/app/globals.css`、`frontend/src/app/layout.tsx`、`frontend/tailwind.config.ts`
  - `frontend/src/components/ui/*` 共享基础组件
  - `frontend/src/app/page.tsx` 首页
  - `frontend/src/app/login/page.tsx`、`register/page.tsx`、`resumes/**`、`workspace/**` 与 `frontend/src/components/**` 中旧色值/硬编码样式
- **Upstream / downstream and interfaces**: 无接口变更；仅样式类名与主题令牌。
- **Existing data and state**: 不触及 localStorage、会话、API 请求、简历快照与导出数据。

## Decisions

1. **令牌优先，同时在 Tailwind 中重映射 `slate` / 功能色**：直接逐文件改色风险大且容易遗漏；将 `slate` 阶梯映射为 Geist 灰度、`blue` 映射为 link 色，并新增 `canvas/ink/hairline` 等语义令牌，旧类名自动继承新视觉；例外是品牌页面与硬编码 hex，单独迁移。放弃“只改全局 CSS 变量”的方案，因为大量颜色是 Tailwind 类而非 shadcn 变量。
2. **圆角映射**：`rounded-md`=6px（控件/按钮/输入）、`rounded-lg`/`rounded-xl`=12px（卡片/代码块）、新增 `rounded-panel`=16px（大面板/登录卡片）、`rounded-pill`=64px、`rounded-full`=9999px。放弃把所有 shadcn 组件改成同一圆角，否则按钮与卡片层级会混淆。
3. **字体通过 `next/font/local` 挂载变量**：在根布局挂载 `--font-geist-sans` / `--font-geist-mono`，并由 Tailwind `fontFamily` 使用，避免 CSS 相对路径在静态导出下的不稳定性；保持回退 Inter/Arial 与 JetBrains Mono/IBM Plex Mono。
4. **首页保留原信息块与数据数组**：只重写容器表面、文字层级、徽标、按钮和装饰；保留 `highlights/painPoints/coreFeatures/aiFeatures/workflowSteps/comparisons/trustItems` 与所有 `Link`/弹窗/加载遮罩逻辑。
5. **工作区与编辑器仅做令牌迁移与基础组件升级**：保留 `flex` / `grid` / 高度/滚动相关类，只替换色值、圆角、阴影和字体，避免破坏滚动恢复和 `forceMount` 行为。
6. **简历预览不改色**：`resume-preview.tsx` 中的简历文档色值属于用户导出内容，除打印容器外不改；编辑器的应用外壳跟随 Geist 令牌。

## Compatibility

- 无 API/数据兼容问题；前端静态导出与路由不变。
- 现有 Tailwind 类名保留，主题重映射对未显式改动的组件也生效。

## Regression Scope

- 首页锚点导航、进入工作区加载遮罩、模型配置弹窗。
- 登录/注册提交与错误提示、我的简历列表与弹窗操作。
- 工作区功能弹窗、Tabs 切换、编辑器表单/源码切换、预览/打印、AI 面板。
- 响应式宽度 390 / 768 / 1440 下的布局与可点击性。

## Rollback

单次前端样式提交，可通过 `git revert <commit>` 整体回退；不涉及数据迁移。

## Risks / Trade-offs

- 全局 palette 重映射可能使某些小面积状态色对比度变化 → 用浏览器截图检查文本/按钮/错误提示可读性，必要时补语义色覆盖。
- 首页和基础组件圆角/高度微调可能造成溢出 → 检查移动端与桌面端截图，保留原有响应式断点类。
- 字体加载失败 → 保留系统/Inter/Arial 等回退字体链。

## Open Questions

None
