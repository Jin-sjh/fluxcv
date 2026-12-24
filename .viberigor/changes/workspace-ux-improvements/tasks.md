# 任务清单：工作区三项体验改进 + AI 增强轻量诊断工作台

## 1. 模态框与项目点库筛选（CP1）

### 1.1 模态框放大到 1280px / 94vh [x]
- Files: `frontend/src/app/workspace/page.tsx`
- Steps: 将 `DialogPrimitive.Content` 的 `max-w-[960px] max-h-[90vh]` 改为 `max-w-[1280px] max-h-[94vh]`，保持其余类名与常驻挂载/关闭路径不动。
- Verify: `cd frontend && npx tsc --noEmit` 0 错误；`npm run lint` 0 错误 0 警告；浏览器 1280×800 下模态框宽度 ≤1280、高度 ≤94vh，375/768 无横向溢出，关闭/重开与深链行为不变。

### 1.2 项目点库增加类型标签 + 计数 + 关键词搜索 [x]
- Files: `frontend/src/app/workspace/library-panel.tsx`
- Steps: 增加 `typeFilter` 与 `keyword` 状态；按 `EXPERIENCE_TYPE_OPTIONS` 渲染「全部/六类型」标签与项目数；新增关键词搜索 `<Input>`（项目名/组织/角色，大小写不敏感）；`projects.map` 使用 AND 过滤结果；空结果空态与「清除筛选」；只替换项目卡列表数据源，不动摘要条/归档区/兜底列表/展开态/`?tab=`。
- Verify: `npx tsc --noEmit`、`npm run lint` 0 错；浏览器中类型计数正确、AND 过滤、清除筛选恢复，摘要条与已选数不变。

### 1.3 CP1 集成走查与提交 [x]
- Files: 无新增代码；走查记录
- Steps: 复用 3000 静态服务 + 8000 后端，Playwright 检查模态框三档尺寸、类型标签计数、关键词 AND、清除筛选、空态与状态保留、控制台 0 warning/error。
- Verify: 断言全部通过；`npm run build` 通过并按规则还原 `frontend/dist`；核对 `backend/data`、`.env` 无改动。

## 2. 导出 PDF（浏览器打印）

### 2.1 打印容器与 @media print 样式 [x]
- Files: `frontend/src/app/workspace/page.tsx`、`frontend/src/app/globals.css`
- Steps: 在工作区组件挂载 `fluxcv-print-root` 打印容器（用 `ResumePreview` + `DEFAULT_RESUME_STYLE` + `parseResumeSource` 的文档，标题仅用于 `document.title`）；`globals.css` 增加 `@page { size: A4; margin: 0; }` 与 `@media print` 仅显示打印根的规则。
- Verify: `npx tsc --noEmit`、`npm run lint` 0 错；屏幕态无视觉变化，打印媒体下只显示简历内容。

### 2.2 导出面板增加「导出 PDF」按钮 [x]
- Files: `frontend/src/app/workspace/export-panel.tsx`
- Steps: 每份快照增加「导出 PDF」按钮；点击取 `format=markup` → `parseResumeSource` → 设置打印文档与标题 → 触发 `window.print()`（恢复 `document.title`）；沿用 `exportError` 显示错误；`.md`/`.txt` 按钮不动。
- Verify: Playwright 拦截 `format=markup` 请求、断言打印容器渲染与 `window.print` 触发、`page.pdf()` A4 输出包含中文且无界面按钮；取消打印不报错；`.md`/`.txt` 逐字不变。

## 3. AI 增强轻量 JD 诊断工作台

### 3.1 四个子入口改 Tabs 并默认 JD 诊断 [x]
- Files: `frontend/src/app/workspace/ai-panel.tsx`
- Steps: 四个次级入口换 Radix `<Tabs>`（`activationMode="manual"`、`TabsList` 窄屏 2×2、`TabsContent forceMount hidden` 写死）；默认与 `onGoDraftReview` 跳转保持既有 `AiSection` 语义。
- Verify: `npx tsc --noEmit`、`npm run lint` 0 错；打开「AI 增强」默认选中「JD 诊断」，四入口切换与「去确认」跳转正常。

### 3.2 JD 匹配结果增加诊断概览与要求三色分组 [x]
- Files: `frontend/src/app/workspace/jd-match-panel.tsx`
- Steps: 在 `result` 区块顶部增加诊断概览卡（场景、已覆盖/未覆盖/推荐点数与覆盖率、一键带入选点）；将 `jd_requirements` 按 `uncovered_requirements` 分为绿色「已覆盖要求」与红色「未覆盖要求」（后者保留「用此要求补点」）；推荐项目与点改为紧凑建议卡，保留点原文、理由、命中要求与徽标；提示/警告与带入选点消息不动。
- Verify: Playwright 打桩或真实接口匹配后断言概览数值、绿色/红色分组、建议卡内容与一键动作；既有带入选点与补点预填不变。

### 3.3 CP2 集成回归与构建验证 [x]
- Files: 无新增代码
- Steps: 全链路 Playwright 走查（模态框、筛选、PDF 打印、AI 诊断、`.md`/`.txt` 导出、深链与关闭重开）；`npm run lint`、`npx tsc --noEmit`、`npm run build` 后还原 `frontend/dist`。
- Verify: 全部断言通过、控制台 0 warning/error、0 pageerror；受保护路径 `backend/data`、`backend/.env` 无改动。
