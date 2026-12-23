---
modules: [backend/resume_import, backend/point_library, backend/experience, frontend/workspace, frontend/api-client, specs]
tags: [完整简历导入, 文件解析, PDF, DOCX, pypdf, 逐字保存, markup, 去重标注, 建议更新, expected_version, client_key, 部分失败重试, 隔离QA, stub-LLM, Playwright, 前端bug]
problem_type: 其他
---

# 经验记录：完整简历导入（full-resume-import）

## 现象

CP4 隔离环境浏览器 QA（Playwright + stub LLM）走「部分失败→重试保存剩余项」时：首次提交部分失败后，前端显示「重试保存剩余项」，点击后重试请求体 `projects: []` 为空，剩余失败点永远无法补交，且界面误显示「已保存 0 条草稿点」。

## 根因

后端点级导入失败的 `failed_item` 只有 `client_key`（形如 `p0-pt2`），没有 `point_id`（点还没创建，无 id）；项目级失败的 `client_key` 是项目行的 key（形如 `p0`）。前端 `buildCommitRequest` 的重试分类用「有无 `point_id`」区分点级/项目级失败，于是点级失败被误归入 `failedProjectKeys`；行循环按 `failedPointKeys` 过滤点，结果为空，项目行被 `continue` 跳过，请求体为空。

## 失败的尝试

- 只看后端日志推断重试行为：commit 接口不打印请求体，日志只有 200 OK，判断不了前端发了什么。
- 凭消息文本断言成功：成功消息「已保存 N 条草稿点」与快照提示「原文已保存为草稿快照」同屏共存，宽泛匹配 `text=已保存` 会命中旧提示而误判通过。

## 有效的方案

- 前端分类改为「`client_key` 是否命中某行点的 `client_key`」区分点级/项目级失败（`point_id` 仅用于建议更新的失败）。
- Playwright `page.on("request")` 捕获 commit 请求体做断言，直接验证重试 payload。
- 成功断言用精确文案「已保存 1 条草稿点」+ API 侧点库状态（`draft`+`ai` 计数、`line` 归一重复计数、`project_id` 落点）双重验证。

## 验证证据

- Stage 2 全绿：P13a-e 部分失败→重试请求体含 `p0-pt2`→重试成功且首次成功项不重复；P9a draft+ai=3、P9b 种子行出现 1 次、P9c 爬虫点入新项目/灰度点并入种子项目。
- 后端定向回归：导入相关 134 passed + 点库 87 passed；前端 tsc/lint/build 通过。
- QA 脚本与 fixture 在 `%TEMP%\opencode\s45-qa\`（`qa45_stage1.py` 无 AI 分支、`qa45_stage2.py` 有 AI 分支、`stub_llm.py`、`build_fixtures.py`），未入库。

## 预防

- 断言接口结果时优先在 Playwright 里挂 `page.on("request")`/`page.on("response")` 捕获真实请求体，不要只凭 UI 消息推断；部分成功类 UI 上常有多种并存提示，匹配文案必须精确。
- 设计「失败项分类」契约时，判断字段要能唯一区分类别：本项目里点级失败天然无 `point_id`，不能拿「有无 point_id」当分类依据；前端做对账逻辑时应以自己维护的 key 集合（行点 client_key）为准。
- QA 断言受 `default_scenario` 等全局状态影响时，在会改动它的步骤之前先抓基线，避免把脚本自己的副作用当 bug。
