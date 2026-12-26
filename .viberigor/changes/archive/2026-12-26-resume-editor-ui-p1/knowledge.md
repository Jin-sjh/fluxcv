---
modules: [frontend, resume-editor]
tags: [简历编辑器, A4 预览, 粘贴拆分, 日期规范化, 段落转要点, 切换模板自动适配]
problem_type: 需求
---

# 经验记录：resume-editor-ui-p1（P1 编辑模式增强）

## 现象

P0 完成后，P1 剩余可选增强中成本低、收益高的五项：右侧固定 A4 实时预览、粘贴大段文字自动拆分为要点、日期格式规范化、一键段落转要点、切换模板自动适配。用户确认按「选默认的推荐的」全部实现。

## 根因

1. 预览在页面底部随内容滚动，桌面端长页面下预览与编辑视野分离，用户需反复滚动核对效果。
2. 用户从文档/网页粘贴长文时需逐条手动拆分为要点，录入繁琐。
3. 日期输入格式杂乱（`2024-09`、`2024.9`、`至今` 等），预览中显示不统一。
4. 已有段落文本要转为要点时需手动删除重建，缺少一键拆分入口。
5. 切换简历场景后仅重排快捷插入按钮顺序，已有模块顺序不随模板变化。

## 失败的尝试

- 日期规范化最初考虑在编辑框输入时实时转换，会干扰用户输入体验；改为仅预览/导出时规范化，编辑与存储保留原样，对输入零干扰。
- 切换模板自动适配最初考虑同时调整字段模板与删除不匹配模块，有数据丢失风险；改为推荐方案 A：仅重排已有模块顺序，不改字段模板、不删除模块、不丢内容。

## 有效的解决方案

- `resume-editor.tsx` 桌面端（xl 及以上）左右分栏：左侧 `min-w-0` 放大纲+表单，右侧 `xl:sticky xl:top-4 xl:h-[calc(100vh-4rem)]` 固定 `ResumePreview`，随 `doc` 即时更新；移动端保持 P0 上下结构不变。
- `BulletListEditor` 监听 `onPaste`，按 `BULLET_PREFIX_RE`（`·`/`•`/`-`/数字.` 等）或段落拆分为多条 `bullet`，光标定位到最后一条；`readOnly` 时不触发。
- `resume-source.ts` 新增 `normalizeTime`：`YYYY.MM / YYYY-MM → YYYY.MM`，至今/present/now/current 统一为「至今」，单年份保留，不可识别原样返回；`resume-preview.tsx` `buildEntryHeading` 中应用，仅影响显示。
- `BulletListEditor` 新增 `splitBlockIntoBullets`，每条要点行 hover-only 剪刀按钮，点击按换行拆为多条独立 `bullet`，级别保留；只读态不显示按钮。
- `resume-editor.tsx` 新增 `reorderSectionsByTemplate`，`handleScenarioChange` 完成后按新模板 `modules` 顺序重排已有 section，模板外模块保留并排后，重置折叠状态。

## 验证证据

- `npx tsc --noEmit` 0 错误；`npm run lint` 0 错误/警告；`npm run build` 通过并还原 `frontend/dist`（每次提交后均执行）。
- 9 条 P1 验收标准全部满足，见 `verification.md`。
- 提交 `a3da685`、`02bb60a`、`b20f9c5`、`b839e97`，commit-msg hook 均放行。

## 预防

- P1 其余项（如已全部实现，此处无）。若后续继续增强（如源码模式同步支持），需在 `resume-source.ts` 序列化路径保持与表单一致，避免旧数据丢失。
