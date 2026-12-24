# 方案设计：工作区三项体验改进 + AI 增强轻量诊断工作台

## Context

- 起点提交 `8137dfb`，分支 `main`，工作区业务源码干净；`frontend/dist` 已还原到 HEAD，`core.hooksPath=tools/git-hooks`。
- 相关归档经验：
  - `archive/2026-12-24-workspace-modal-unified-nav/knowledge.md`：`forceMount + modal={false}` + 自绘遮罩、`aria-describedby={undefined}`、遮罩 `onClick` 位移阈值、Esc 层栈、QA 断言细节。
  - `archive/2026-12-23-full-resume-import/knowledge.md`：Playwright 捕获请求体与精确文案断言，避免宽泛文案误判。
- 前端目录规则：静态导出（`output: 'export'`）、`npm run build` 后按规则还原 `frontend/dist`；组件用 shadcn/ui + lucide-react；`NEXT_PUBLIC_API_URL` 统一地址。
- 竞品参考（2026-12-24 调研）：Teal Job Matcher 以关键词红/绿分组 + 一键动作呈现；Rezi Finish Up 给出缺失关键词的建议 bullet 与采纳/换一版；HireSweep 建议卡含变更理由与 Accept/Skip；Resume-Matcher 左右分栏对比。本次取「先诊断、再一键动作」的轻量包装，不新增后端能力。

## 直接修改点

| 文件 | 改动 |
|---|---|
| `frontend/src/app/workspace/page.tsx` | `DialogPrimitive.Content` 尺寸 `max-w-[960px] max-h-[90vh]` → `max-w-[1280px] max-h-[94vh]`；HTML 打印容器挂到该组件顶层（`hidden` 关闭态不显示） |
| `frontend/src/app/workspace/library-panel.tsx` | 「项目点库」标题下增加类型标签 + 计数 + 关键词搜索；`projects.map` 改为过滤后的列表 |
| `frontend/src/app/workspace/export-panel.tsx` | 增加「导出 PDF」按钮、打印状态与打印容器内容准备 |
| `frontend/src/app/workspace/ai-panel.tsx` | 四子入口改 Radix Tabs；默认 `jd`（JD 诊断） |
| `frontend/src/app/workspace/jd-match-panel.tsx` | 匹配结果增加诊断概览、要求三态分组、紧凑建议卡样式 |
| `frontend/src/app/globals.css` | `@page` 与 `@media print` 仅打印 `.fluxcv-print-root` |

## 技术决策

1. **模态框尺寸（D1）**：`w-[calc(100%-2rem)] max-w-[1280px] max-h-[94vh]`，保留 `-translate-x-1/2 -translate-y-1/2`、`overflow-y-auto`、`rounded-lg`。375/768/1280 三档：`w-[calc(100%-2rem)]` 在小屏自适应，`TabsList` 保持 `grid grid-cols-2 sm:inline-flex`，不引入横向滚动。
2. **筛选状态（D2）**：`library-panel.tsx` 内 `const [typeFilter, setTypeFilter] = useState<ProjectType | "all">("all")` 与 `const [keyword, setKeyword] = useState("")`。派生 `typeCounts`（按 `projects` 一次遍历）、`filteredProjects`（按 `type` 与 `keyword` 同时过滤，关键词去首尾空白转小写后匹配 `name`/`organization`/`role`）。「全部」标签显示 `projects.length`。
   - 过滤只替换 `projects.map(...)` 的源；摘要条统计、`pendingCount`、`selectedCount`、兜底无项目点列表、`ArchiveSection` 全部继续读原始 `projects`/`points`/`archivedPoints`，行为不变。
   - 过滤结果为空且 `projects.length > 0` 时显示空态与「清除筛选」按钮（同时清 `typeFilter` 与 `keyword`）；`projects.length === 0` 时保持原「还没有项目」空态。
   - 标签用普通 `<button>` 而非 Radix Tabs：避免与外层一级 Tabs 嵌套造成焦点/键盘语义冲突；用 `aria-pressed` 标记选中态；搜索框用现有 `<Input>` + `aria-label="按项目名、组织或角色搜索"`。
3. **打印 PDF（D3）**：
   - 在 `export-panel.tsx` 增加 `printDoc: ResumeDocument | null`、`printTitle: string`，由「导出 PDF」点击调用 `apiClient.exportResumeSnapshot(userId, snapshot.id, "markup")` 后 `parseResumeSource(content)` 得到；成功后 `setPrintDoc(doc); setPrintTitle(filename)`，在 `requestAnimationFrame` / `useEffect` 等待渲染后调用 `window.print()`。打印完成或取消不改变 `snapshots`、不删 `printDoc`（靠 CSS 隐藏），下次点击覆盖。
   - 打印容器 `<div className="fluxcv-print-root" aria-hidden={!printDoc}>` 在 `page.tsx` 的 `DialogPrimitive.Content` 内挂载（与 Modal 同源、不额外开 Portal）：仅 `printDoc !== null` 时渲染 `<ResumePreview document={printDoc} styleSettings={DEFAULT_RESUME_STYLE} />` 与标题 `<h1 className="fluxcv-print-title">{printTitle}</h1>`（标题在打印时隐藏，仅用于设置 `document.title` 便于「另存为 PDF」的默认文件名；标题文本不进入简历正文）。`document.title` 在打印前临时设为基础名，打印后恢复原值（`afterprint` 事件或 `setTimeout` 兜底）。
   - `globals.css`：`@media print { body * { visibility: hidden !important; } .fluxcv-print-root, .fluxcv-print-root * { visibility: visible !important; } .fluxcv-print-root { position: fixed; inset: 0; display: block; z-index: 2147483647; background: #fff; } .fluxcv-print-title { display: none; } @page { size: A4; margin: 0; } }`。用 `visibility` 而非 `display:none` 隐藏其他元素，避免 Radix `forceMount` 的常驻遮罩/模态框在 `display:none` 时仍影响 `ResumePreview` 的布局测量；`position: fixed; inset: 0` 将打印根定位到页面顶端，`ResumePreview` 自带 `210mm × 297mm` 与 `16mm` 内边距。
   - `ResumePreview` 已在编辑器中用于 A4 预览，无需复制样式；`parseResumeSource` 是纯函数、解析永不抛错。打印时 `printBackground` 由用户系统对话框控制，主题色等都在元素内联样式里，中文由系统字体栈渲染不乱码。
   - `ExportFormat` 类型与后端 `format=markup|text` 契约不动；PDF 为前端打印产物，不新增 `pdf` 枚举值，不触碰后端 `422 format=pdf` 规格。
4. **AI 诊断工作台（D4）**：
   - `ai-panel.tsx` 四子入口换 `<Tabs value={section} onValueChange={(v) => onSectionChange(v as AiSection)} activationMode="manual">` + `<TabsList className="grid grid-cols-2 sm:inline-flex h-auto sm:h-10 w-full sm:w-auto">` + `<TabsContent forceMount hidden={section !== option.value}>`（显式写死 `hidden`，沿用 S48 经验）。标签文本不变，仅「JD 匹配选点」在诊断页标题处写为「JD 诊断 / 匹配选点」，不改变任何既有按钮文案断言关键字（如「匹配选点」「带入选点」「用此要求补点」）。
   - `jd-match-panel.tsx` 在 `result` 存在时：先渲染诊断概览卡（覆盖率进度条 + `已覆盖 X / 全部 N`、`未覆盖 M`、`推荐点 K` + `一键带入选点`），再渲染三色要求分组（绿色「已覆盖要求」：从 `jd_requirements` 中剔除 `uncovered_requirements` 的 id，并列出命中它的推荐点摘要；红色「未覆盖要求」：保留原 `用此要求补点` 按钮），之后保留原「推荐项目与点」区块但用紧凑建议卡样式（保留 `point.line`、`reason`、`matched_requirements`、标签/量化徽标与项目理由原文），最后保留提示码中文映射与警告。
   - `covered = jd_requirements.filter(r => !uncoveredIds.has(r.id))` 完全由后端响应派生，不新增接口、不调用 LLM、不改变 `hints`/`warnings` 映射。
   - `onGoDraftReview` 仍调用 `setAiSection("draft")` + `selectTab("ai")`；`aiSection` 默认值仍 `"jd"`，仅视觉上默认落点从四平铺按钮变成诊断工作台标签。

## 界面状态清单

| 界面 | 状态 |
|---|---|
| 模态框 | 关闭（hidden 常驻）/ 打开；375/768/1280 断点；内容滚动 |
| 项目点库筛选 | 全部/六类型标签 + 计数；关键词空/非空；组合 AND 命中/空结果；清除筛选；`projects=[]` 原空态 |
| 导出 PDF | 空闲/取 markup 中/打印中/失败（`exportError`）；打印视图仅简历 |
| AI 诊断 | 未匹配（输入 JD + 场景）；匹配中；匹配后（概览 + 已覆盖/未覆盖 + 推荐建议卡 + 提示/警告）；带入选点消息；失败；四子入口切换与状态保留 |

## 兼容与影响

- 无公共接口、无数据格式、无鉴权变化；`?tab=` 七值、深链、关闭路径、导出 `.md`/`.txt` 逐字不变。
- AI 增强四个子入口文案与接口参数不变；`resume-library`、`core-workspace`、`workspace-ai` 三份正式规格相关需求需补记新增行为。
- 打印视图只影响 `@media print`，不改变屏幕态；浏览器打印对话框由用户确认另存路径。

## 回归范围

- 前端：`npm run lint`、`npx tsc --noEmit`、`npm run build`（然后按规则还原 `frontend/dist`）。
- 后端：不改代码，可跑 `cd backend && ./venv/Scripts/python -m pytest -q tests` 确认全量通过（1476 passed, 1 skipped 基线）。
- 浏览器 QA：3000 生产静态服务 + 8000 后端（隔离 `DATA_DIR` 与 `FLUXCV_ENV_FILE` 保护真实数据），Playwright 覆盖模态框三档尺寸、类型标签与计数、关键词 AND 与清除、PDF 打印视图（emulate print + `page.pdf()` 验证 A4 与中文）、AI 诊断概览与要求分组、带入选点与补点跳转、`.md`/`.txt` 回归；断言 `pageerror` 与 console warning/error 为 0。

## 回退方式

四个前端文件与 `globals.css` 均可用 `git checkout HEAD -- <files>` 单独或整体回退；无数据迁移、无环境变更。

## 检查点与任务分组

- CP1（任务 1.3 后）：模态框放大 + 项目点库分类筛选完成，浏览器走查后停下。
- CP2（任务 3.2 后）：PDF 导出 + AI 诊断工作台完成，集成回归后停下，随后进入阶段 5–7。
