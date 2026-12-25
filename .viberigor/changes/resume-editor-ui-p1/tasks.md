# 任务清单：简历编辑器编辑模式优化（P1）

## [ ] 任务 2.1 桌面端右侧固定 A4 实时预览
Files: `frontend/src/app/workspace/resume-editor.tsx`
Steps:
- 在 xl 及以上断点将主区改为左右分栏：左侧 `min-w-0` 放大纲导航 + 表单编辑，右侧 `min-w-[320px]` 放固定预览容器（`xl:fixed xl:inset-y-0 xl:right-0`，内部 `overflow-y-auto`，宽度约 A4 打印宽度 210mm + 边距）。
- 右侧容器渲染 `ResumePreview`，随 `doc` 即时更新；样式工具栏保持在编辑区上方，行为不变。
- 移动端（< xl）保持原有上下结构，不改变。
Verify: `npx tsc --noEmit`、`npm run lint` 无新消息；浏览器走查：桌面端预览固定右侧且即时更新，移动端预览在下方。
Depends on: 无

## [ ] 任务 2.2 粘贴大段文字自动拆分为要点
Files: `frontend/src/components/resume-form-editor.tsx`
Steps:
- 在 `BulletListEditor` 的 `AutoTextarea` 上绑定 `onPaste`：读取剪贴板文本，按换行拆分为行，每行去除要点前缀（`·`/`•`/`-`/数字.`）后若非空则生成一条 `bullet`；无前缀非空行也生成一条 `bullet`（按段落拆分）。
- 拆分结果插入当前光标所在行之后（当前行为空时替换当前行），光标定位到最后一条新增要点。
- 仅在 `readOnly=false` 时生效；只读快照下 `AutoTextarea` 已 disabled，粘贴不触发拆分。
Verify: `npx tsc --noEmit`、`npm run lint` 无新消息；浏览器走查：粘贴带前缀多行拆为多条要点，粘贴无前缀多段拆为多条要点，光标定位到最后一条，只读时不拆分。
Depends on: 无

## [x] 任务 2.3 集成回归：构建与旧数据兼容
Files: `frontend/src/app/workspace/resume-editor.tsx`, `frontend/src/components/resume-form-editor.tsx`
Steps:
- 运行 `npx tsc --noEmit`、`npm run lint`、`npm run build`，通过后按规则还原 `frontend/dist`。
- 确认旧数据加载、编辑、保存不丢内容（与 P0 一致，无新增字段）。
Verify: 三项检查命令全部通过；浏览器走查 P1 验收条件 1–7。
Depends on: 2.1, 2.2

## [x] 任务 2.4 日期格式规范化（预览/导出显示）
Files: `frontend/src/lib/resume-source.ts`, `frontend/src/components/resume-preview.tsx`
Steps:
- 在 `resume-source.ts` 新增 `normalizeTime(value: string): string` 并导出：支持 `YYYY.MM - YYYY.MM`、`YYYY-MM - YYYY-MM`、`YYYY.MM - 至今` 等，统一显示为 `YYYY.MM - YYYY.MM`；至今/present/now/current 统一为“至今”；单年份保留；不可识别原样返回；仅用于预览/导出显示，编辑与存储保留原样。
- 在 `resume-preview.tsx` 导入 `normalizeTime`，在 `buildEntryHeading` 中将 `const time = values.get("time") ?? ""` 改为 `const time = normalizeTime(values.get("time") ?? "")`。
Verify: `npx tsc --noEmit`、`npm run lint` 无新消息；浏览器走查：预览中日期统一显示为 YYYY.MM - YYYY.MM，编辑框与存储保留原样，无新增字段。
Depends on: 无

## [x] 任务 2.5 一键段落转要点
Files: `frontend/src/components/resume-form-editor.tsx`
Steps:
- 在 `BulletListEditor` 新增 `splitBlockIntoBullets(index)`：按换行拆分该条要点的文本，各行保留原级别并转为独立 `bullet`；单行或空文本不做处理。
- 在每条要点行的操作列追加 hover-only 剪刀按钮（`aria-label="拆分为多条要点"`），仅 `readOnly=false` 时显示，点击调用 `splitBlockIntoBullets`。
Verify: `npx tsc --noEmit`、`npm run lint`、`npm run build` 通过；浏览器走查：段落含换行时点击剪刀拆为多条独立 bullet，级别保留；单行不拆；只读态不显示按钮。
Depends on: 无

## [x] 任务 2.6 切换模板自动适配
Files: `frontend/src/app/workspace/resume-editor.tsx`
Steps:
- 新增 `reorderSectionsByTemplate(sections, template)`：按新场景模板的 `modules` 顺序重排已有 section，模板外模块保留原相对顺序并排后，模板中但文档不存在的模块不新增，不改字段、不删模块、不丢内容。
- 在 `handleScenarioChange` 完成后调用 `reorderSectionsByTemplate(doc.sections, template)`，若 section key 序列变化则更新 doc 并重置 `collapsedSections`（折叠状态按索引记录，顺序变更后重置）。
Verify: `npx tsc --noEmit`、`npm run lint`、`npm run build` 通过；浏览器走查：切换简历场景后已有模块按模板顺序重排，内容不增不删不丢。
Depends on: 无

## [x] 集成检查组（P1 验收逐条取证）
Files: 无（沿用上述任务验证记录）
Steps:
- 对照验收清单 1–9 条，在 `verification.md` 中逐条填写证据与结论。
Verify: 9 条验收均有对应证据；无新增失败。
Depends on: 2.3, 2.4, 2.5, 2.6
