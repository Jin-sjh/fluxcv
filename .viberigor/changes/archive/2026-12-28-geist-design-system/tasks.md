# Tasks

## 1. 设计令牌与基础组件

- [x] 1.1 建立 Geist 主题令牌与字体
  - Files: `frontend/src/app/globals.css`, `frontend/src/app/layout.tsx`, `frontend/tailwind.config.ts`
  - Steps: 挂载本地 Geist 字体变量；更新根布局字体与背景类；定义 Geist 色板、字号、字重、圆角、阴影、容器与 hero mesh 类；重映射 slate/blue 及功能色
  - Verify: `cd frontend && npm run lint` 0 错 0 警告、`npx tsc --noEmit` 退出码 0
  - No test needed: 纯样式令牌与字体挂载，无行为逻辑

- [x] 1.2 升级共享 UI 基础组件
  - Files: `frontend/src/components/ui/button.tsx`, `card.tsx`, `input.tsx`, `textarea.tsx`, `select.tsx`, `dialog.tsx`, `tabs.tsx`, `badge.tsx`, `secret-input.tsx`
  - Steps: 按钮改为黑白 6px 控件 + 胶囊 CTA 尺寸与圆形 icon；卡片改 hairline 扁平 12px；输入/下拉/文本域 6px 白底 hairline；弹窗大面板 16px 与轻阴影；Tabs 胶囊分段；Badge/SecretInput 统一令牌
  - Verify: `cd frontend && npm run lint`、`npx tsc --noEmit` 通过
  - Depends on: 1.1
  - No test needed: 仅调整组件视觉变体与类名，不改事件和 DOM 结构

## 2. 页面与遗留色值迁移

- [x] 2.1 首页 Geist 视觉重做
  - Files: `frontend/src/app/page.tsx`
  - Steps: 重写 header/hero/highlights/各 section/CTA/footer 的类名与装饰，使用 mesh hero、黑白胶囊 CTA、hairline 卡片、深色信息带与浅色黑字 CTA 带；保留所有数据数组、锚点、Link、模型配置和加载遮罩逻辑
  - Verify: 浏览器截图检查 390/1440 宽度与锚点/按钮可用
  - Depends on: 1.1, 1.2
  - No test needed: 纯视觉类名调整，保留全部交互

- [x] 2.2 登录/注册与共享弹窗外壳统一
  - Files: `frontend/src/app/login/page.tsx`, `register/page.tsx`, `frontend/src/components/model-config-modal.tsx`, `change-password.tsx`, `admin-token-gate.tsx`, `session-gate.tsx`, `frontend/src/app/workspace/page.tsx`, `loading-screen.tsx`
  - Steps: 登录/注册卡片改大面板与 Geist 文案色；错误提示改 error 令牌；工作区功能弹窗改 16px 白底/hairline/轻阴影；移除旧灰蓝页面背景
  - Verify: 浏览器截图检查登录/注册与工作区弹窗
  - Depends on: 1.1, 1.2
  - No test needed: 仅改视觉类名，不改认证与弹窗逻辑

- [x] 2.3 我的简历、工作区与编辑器旧色值迁移
  - Files: `frontend/src/app/resumes/**`, `frontend/src/app/workspace/**`, `frontend/src/components/**`（除 `resume-preview.tsx` 的简历文档色）
  - Steps: 将硬编码 `#2563EB/#eef4ff/#3b66f5/#2c55e0/#f5f6f8/#f3f5f9/#e9ecf2` 与旧阴影迁移为 Geist 令牌/语义类；保留布局、高度、滚动、状态和事件逻辑；不改简历预览内容样式
  - Verify: `cd frontend && npm run lint`、`npx tsc --noEmit` 通过；搜索确认前端源码不再残留旧硬编码主色
  - Depends on: 1.1, 1.2
  - No test needed: 仅颜色/圆角/阴影类替换

## 3. 验证与收尾

- [x] 3.1 前端回归与真浏览器视觉检查
  - Files: 无（只读验证，截图放临时目录）
  - Steps: 运行 lint、tsc、build 并还原 `frontend/dist`；Playwright 检查首页/登录/注册/我的简历/工作区在 390/768/1440 的截图、无横向溢出、无新增 console/pageerror，验证关键入口与弹窗交互
  - Verify: 所有命令通过、截图与断言通过
  - Depends on: 2.1, 2.2, 2.3

- [x] 3.2 文档、归档与本地提交
  - Files: `.viberigor/changes/geist-design-system/**`, `.viberigor/state/workflow-state.md`, `.viberigor/artifacts/project/context/baseline.md`
  - Steps: 写验证记录与经验记录，归档需求目录，更新执行记录与基线，本地提交并跑提交信息检查
  - Verify: 提交信息检查通过；`git status` 仅剩既有运行时产物
  - Depends on: 3.1
