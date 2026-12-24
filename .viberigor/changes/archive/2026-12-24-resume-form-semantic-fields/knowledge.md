---
modules: [frontend/resume-editor, workflow/browser-qa]
tags: [编辑模式, 语义字段, 模板字段, 折叠区, 源码往返, 隔离QA]
problem_type: 功能
---

# 经验记录：简历编辑模式语义字段表单（resume-form-semantic-fields）

## 现象

用户反馈编辑模式「把每行内容变成了一个编辑框，并不是按照项目结构等构建的」。核对 `.viberigor/specs/resume-editor/spec.md:106` 与 `frontend/src/components/resume-form-editor.tsx` 确认：编辑模式把源码行级 `@[key](值)` 原样摊成 `[key 输入][value 输入]`，条目抬头固定「条目 N」，裸 key 直接暴露。这是现行规格的设计，不是渲染错乱，因此需要改规格而非修 bug。

## 根因

初版编辑模式按「源码行 → 字段对」的通用结构建模，只保留 `preferredEntryKeys` 决定新增条目的字段顺序，没有按模块类型定义中文语义模板、固定字段顺序与可读摘要抬头；`logo`/`tags`/`city` 等额外字段与模板字段混排，用户必须记住 key 才能填写。

## 失败的尝试

隔离浏览器 QA 初次脚本把 `fluxcv_session` 写成 `{token:'x', user_id:...}`，而 `frontend/src/lib/session.ts` 实际读取 `userId`（驼峰），导致页面判定未登录并重定向 `/login`；改用真实登录表单后通过。另一次用 PowerShell `ConvertTo-Json` 发送中文源码，被默认编码转成 `????`，改用 Python `json.dumps(ensure_ascii=False)` 并以 UTF-8 编码写请求体后通过。

## 有效的方案

- 定义 `SEMANTIC_TEMPLATES`：`education` → 学校/专业/学历/时间，`internship_experience` 等六类经历 → 组织/项目/角色/时间；模板字段全显示、缺失为空、写入按模板顺序、空值不写回源码。
- `entrySummary` 按模板字段非空值以「 · 」拼接抬头，全空回退「教育经历条目 N / 经历条目 N」；`splitEntryFields` + `withTemplateFieldValue` / `withExtraFields` 把模板外字段收进默认折叠的「其他字段」，保留增删改与学校标签/Logo 控件。
- 非模板模块沿用原「条目 N + `[key][value]`」渲染，源码语法、`ResumeDocument` 与组件 props/handle 均不变。

## 验证证据

`npx tsc --noEmit`、`npm run lint`、`npm run build` 均通过；Playwright（msedge headless，隔离后端 `8129` + 临时静态服务 `8130`）主路径 27/27、边界路径 12/12 断言通过，0 pageerror、0 console warning/error；`frontend/dist` 已还原 0 行改动，临时后端与静态服务已停止。详见 `verification.md`。

## 预防

前端静态导出的隔离浏览器 QA 需设置 `NEXT_PUBLIC_API_URL` 指向隔离代理地址再构建，且 `frontend/dist` 路径在 Windows 下要用 `path.normalize()` 后再做 `startsWith` 校验；测试完按前端目录规则还原 `frontend/dist` 并停掉临时进程。避免用 PowerShell 拼中文 JSON 请求体。
