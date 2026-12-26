# Design

## Context

- P0 已完成编辑模式重构：`ResumeFormEditor` 拆分为子组件，`BulletListEditor` 负责条目内要点；`resume-editor.tsx` 已有 `SectionOutline` 大纲导航、模块折叠、保存状态；预览组件 `ResumePreview` 已支持 A4 白底单栏渲染，随 `doc` 即时更新，当前在页面底部随内容滚动。
- 前端已有 `convertPlainTextToResumeSource`（`frontend/src/lib/plain-text-to-source.ts`）可识别 `·`/`•`/`-`/数字.` 等要点前缀并转为 `- ` 源码行，可复用于粘贴拆分。
- 技术栈：Next.js 14 + React 18 + Tailwind + shadcn/ui，无新依赖；前端无单测框架，验证用 `tsc` + `lint` + `build` 与浏览器走查。

## Goals / Non-Goals

**Goals:**
- 桌面端左右分栏：左编辑、右固定 A4 预览，编辑即所见；移动端保持原有预览行为。
- 粘贴大段文字自动拆分为多条要点，减少手动拆分。
- 旧数据兼容，不改源码语法，不引入新依赖。

**Non-Goals:**
- 不改后端契约与鉴权；不新增持久化字段。
- 不做粘贴后的 AI 润色、日期规范化、一键段落转要点（属 P1 其余项，另立任务）。

## Impact Analysis

- **Direct changes**:
  - `frontend/src/app/workspace/resume-editor.tsx`：布局改为左右分栏（xl 及以上），右侧固定 `ResumePreview`，预览区可滚动；移动端保持原结构。
  - `frontend/src/components/resume-form-editor.tsx`：`BulletListEditor` 监听 `paste`，按要点前缀拆分为多条 `bullet`。
- **Upstream / downstream and interfaces**: `ResumeFormEditorProps` 契约不变；`handleDocChange` 继续调用 `serializeResumeDocument`。
- **Existing data and state**: 无新增字段，无迁移；粘贴拆分后的结果走现有序列化路径，旧数据往返不丢内容；只读快照禁用粘贴拆分。

## Decisions

### D1 布局：桌面端左右分栏，右侧固定预览

- xl 及以上：主区 `grid-cols-[minmax(0,1fr)_minmax(0,320px)]`，左侧 `min-w-0` 放大纲 + 表单，右侧 `min-w-[320px]` 放固定预览容器（`xl:fixed xl:inset-y-0 xl:right-0`，内部 `overflow-y-auto`）。
- 预览容器固定宽度（约 A4 打印宽度 210mm + 边距，按 `max-w-[242mm]`），居中显示，避免过宽；`ResumePreview` 已用 `210mm` 固定页宽，右侧容器只需不压缩它。
- 移动端（< xl）：保持 P0 的上下结构，预览在编辑区下方，不改变。
- 放弃「右侧预览固定宽度为屏幕固定比例」：固定像素宽度更贴近 A4 打印效果，避免屏幕过宽时预览被拉伸。

### D2 粘贴拆分：复用 convertPlainTextToResumeSource 的前缀规则

- 在 `BulletListEditor` 的 `AutoTextarea` 上绑定 `onPaste`：读取 `event.clipboardData.getData('text')`，按换行拆分为行，每行去除前缀后若非空则生成一条 `bullet`；若某行无可识别前缀且非空，也生成一条 `bullet`（按段落拆分）。
- 拆分结果插入当前光标所在行之后，或替换当前行（当前行为空时替换，非空时插入之后），光标定位到最后一条新增要点。
- 放弃「只拆分带前缀的行，不带前缀的合并为一段」：用户粘贴长文通常期望每段都成要点，按段落拆分更符合预期；无前缀文本也作为独立要点，避免丢内容。

### D3 交互细节

- 粘贴仅在 `readOnly=false` 时生效；只读快照下 `AutoTextarea` 已 `disabled`，粘贴事件不触发。
- 粘贴内容过长（> 1000 字符）时仍拆分，不做截断，保持与源码 100000 字符限制一致（后端 source 接口限制，前端不额外限制）。
- 放弃「粘贴前弹窗确认」：粘贴是轻量编辑操作，弹窗会打断录入流程；用户可通过撤销（P0 的删除撤销机制不覆盖粘贴，但粘拆分后仍可手动删除）恢复。

## Compatibility

- 源码语法与 `serializeResumeDocument` / `parseResumeSource` 不变；粘贴拆分结果经正常序列化，旧数据往返不丢内容。
- 只读快照、源码模式、快捷插入、参考案例、样式工具栏与导出不受影响；`ResumeFormEditorProps` 契约不变。
- 无新依赖，复用 shadcn/ui、lucide-react、Tailwind、Radix UI 及已有 `convertPlainTextToResumeSource`。

## Regression Scope

- `npx tsc --noEmit`、`npm run lint`、`npm run build`（并还原 `frontend/dist`）。
- 浏览器实际走查：桌面端左右分栏与预览固定、移动端预览不变、粘贴带前缀/不带前缀文本拆分、光标定位、只读快照禁用粘贴。

## Risks / Trade-offs

- 风险：粘贴拆分后的多条要点若用户不满意，P0 未提供「粘贴撤销」。对策：粘贴后用户可手动删除多余要点，或切回源码模式手动调整；后续如需可追加「撤销粘贴」。
- 风险：右侧固定预览在极窄桌面窗口下可能压缩编辑区。对策：xl 断点仅在较宽屏幕生效，窄屏幕保持上下结构；左侧 `min-w-0` 确保编辑区可收缩。
