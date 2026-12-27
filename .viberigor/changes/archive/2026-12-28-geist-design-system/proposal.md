# Proposal

## Why

当前前端混用 shadcn 默认主题、slate/blue 调色板、硬编码蓝色和多种圆角/阴影，登录页、首页与工作区观感不统一。按 Vercel Geist 设计系统统一全部前端界面，可以建立清晰的 canvas/ink/hairline 层级、Geist 字体与一致的控件形状，同时保持现有功能与操作路径不变。

## Classification

- **Type**: refactor
- **Level**: L2（C2 跨多个前端页面与共享组件，但位于单一 `frontend/` 模块；R1 仅视觉样式，不改接口、数据与交互；取较高 → L2）

## What Changes

1. 引入仓库已有的 Geist Sans / Geist Mono 字体，建立 Geist 色彩、字号、字重、圆角、阴影、间距与容器令牌。
2. 重做共享 UI 基础组件（Button、Card、Input、Textarea、Select、Dialog、Tabs、Badge、SecretInput）的视觉样式。
3. 按 Geist 视觉系统重排首页的表面、按钮、卡片、hero 渐变与 CTA 带；统一登录、注册、我的简历、工作区及弹窗的配色与控件外观。
4. 将前端源码里的旧蓝色/灰蓝色硬编码替换为 Geist 令牌或 Tailwind 语义色；保留简历预览与导出文档自身的排版样式。

## Existing Behavior To Preserve

- 全部路由、页面文案、模块顺序、表单字段、按钮文案与交互流程不变。
- 登录/注册/会话门禁、工作区 Tabs、弹窗打开/收起、滚动位置恢复、AI 增强状态机、快照与导出逻辑不变。
- `ResumePreview` 的简历排版、字体/主题色设置、打印导出与 `fluxcv-print-root` 规则不变。
- 静态导出配置、API 地址读取方式、数据结构与后端接口不变。

## Acceptance Criteria

1. 全部前端页面使用 Geist Sans（正文）与 Geist Mono（代码/等宽），字重仅 400/500/600。
2. 全局使用 `#fafafa` canvas、白色 elevated、`#171717` ink、hairline 边框与 Geist 黑白按钮；主页面主 CTA 为全圆角胶囊，应用/导航控件为 6px 圆角，卡片为 12px 圆角，大面板为 16px 圆角。
3. 首页 hero 使用品牌渐变 mesh，AI/CTA 带去除旧蓝色装饰，卡片为 hairline 扁平样式，无重阴影。
4. 登录、注册、我的简历、工作区与各弹窗视觉与令牌一致，1920/1440/768/390 宽度无横向溢出或明显遮挡。
5. `cd frontend && npm run lint` 0 错误 0 警告；`cd frontend && npx tsc --noEmit` 退出码 0；`cd frontend && npm run build` 通过，并还原 `frontend/dist`。
6. 真浏览器截图检查首页、登录、注册、我的简历与工作区，无新增 console/page error，关键交互仍可用。

## Capabilities

### New Capabilities

None

### Modified Capabilities

None（纯视觉样式调整，`skip_specs: true`）

## Impact

- 受影响文件集中在 `frontend/src/app/**`、`frontend/src/components/**`、`frontend/src/app/globals.css`、`frontend/tailwind.config.ts`。
- 不涉及后端、API 契约、存储数据、第三方依赖或部署配置。
