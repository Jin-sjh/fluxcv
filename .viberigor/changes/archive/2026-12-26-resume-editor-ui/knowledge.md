---
modules: [frontend, resume-editor]
tags: [简历编辑器, 编辑模式, 模块模板化, 要点重构, 大纲导航, 模块折叠, 视觉降噪, 旧数据兼容, 保存状态]
problem_type: 需求
---

# 经验记录：resume-editor-ui（P0 编辑模式优化）

## 现象

1. P0 前编辑页存在：模块级与条目级同时出现「添加要点/添加段落」入口重复；每条要点常驻「要点/一级」下拉挤压文本区；基本信息字段常驻垃圾桶图标；页面超长且模块不可折叠、无大纲导航、排序仅靠上下箭头；`::education`、`::campus_experience`、`::custom` 等系统标识直接暴露；技能模块混入奖学金/竞赛；卡片嵌套边框过多、操作按钮常驻、视觉碎片化。
2. 旧数据中模块级段落/要点、条目级段落/要点、`custom` 模块共存，改动后必须保持加载、编辑、保存不丢内容。

## 根因

1. 编辑逻辑未按 `section.key` 分类，所有模块共用同一套「条目+要点」渲染路径，导致文本/标签类模块也出现条目卡片和要点下拉。
2. 操作按钮缺少 hover/focus 受控，常驻展示导致视觉噪声。
3. 内部模块 key 直接作为标题展示，用户可见系统标识。
4. 无前端适配层，旧数据结构与新渲染路径不匹配，直接保存会丢模块级段落等内容。

## 失败的尝试

- 最初尝试在 `ResumeFormEditor` 内用条件渲染全部判断，组件过大难以维护；改为拆分出 `BasicInfoSection`、`SectionCard`、`EntryCard`、`BulletListEditor`、`ParagraphEditor`、`TagsEditor`、`BlocksEditor` 子组件后职责清晰。
- 最初尝试把 `::key` 直接隐藏不显示标题，用户反馈不知道模块是什么；改为「模板徽章 + 可编辑标题」，兼顾识别性与可编辑性。

## 有效的解决方案

- `resume-source.ts` 新增 `normalizeModule / denormalizeModule` 前端适配层：仅做内存分类与结构副本，`key`/`title`/`entries`/`blocks`/`basicFields` 保持不变，序列化输出与旧结构完全一致，旧数据往返不丢内容（回归 1 passed, 0 failed）。
- `resume-form-editor.tsx` 按 `section.key` 归类为 `experience/text/tags/custom`，经历类仅保留条目级入口，文本类仅段落，标签类仅标签芯片。
- 要点行移除常驻下拉，文本区占满并自动增高；Enter 新增/空行 Backspace 合并/Tab 层级；复制删除拖拽手柄仅 hover/focus 显示。
- 基本信息删除 hover/focus 显示，模块/条目删除改为 hover 或更多菜单，删除调用 `window.confirm` 并支持撤销。
- 模块标题用 `defaultModuleTitle(key)` 模板徽章代替 `::key`；模块可折叠且折叠态有摘要；大纲导航 `SectionOutline` 支持点击定位 `[data-resume-section]` 锚点；上下箭头保留为兜底。
- 底部保存状态三种互斥（已保存/有未保存/保存中）。

## 验证证据

- `npx tsc --noEmit` 0 错误；`npm run lint` 0 错误/警告；`npm run build` 通过并还原 `frontend/dist`。
- 旧数据兼容回归（Node 脚本 `parse→normalize→denormalize→serialize` 往返）：1 passed, 0 failed。
- 11 条 P0 验收标准全部满足，见 `verification.md`。
- 提交 `e063f6f`（代码+需求目录）、`c5964b4`（执行记录），commit-msg hook 放行。

## 预防

- 新增模块类型时需同步更新 `getModuleType`、`SEMANTIC_TEMPLATES` 与 `normalizeModule/denormalizeModule`，保持旧数据往返等价。
- 危险操作（删除）一律加 `window.confirm` 并提供撤销，避免误操作丢数据。
