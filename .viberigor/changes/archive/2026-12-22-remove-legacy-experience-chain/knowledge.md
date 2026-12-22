---
modules: [backend, frontend, point-library, data-entry, specs]
tags: [功能移除, REST 路由, 规格同步, 数据清理, 浏览器 QA]
problem_type: 架构
---

# 经验记录：remove-legacy-experience-chain

## 现象

1. 恢复中断的执行段时，执行记录停在「阶段 3 进行中」，但 `af9e97e` 已提交阶段 3 的规格与任务清单，且工作区已有与 `tasks.md` 组 1 一一对应的 backend 测试改动（`test_point_migration.py` 已删）——记录落后于实际进度。
2. 删除 `POST /api/points/{user_id}/migrate` 后，带会话请求该路径返回 **405**，不是预期的 404。
3. 阶段 3 写的 4 份规格变更（resume-library、resume-structure、user-profile、workspace-ai）只写需求正文 + 括号说明，省略了场景，还用了「MODIFIED Scenarios」「REMOVED Scenarios」这类非标准小节；规格同步定性为阻塞。
4. 隔离浏览器 QA 里：注册页 `fill` 后提交按钮一直禁用；点「抽取草稿」后 `[role=alert]` 命中一个空文本元素。

## 根因

1. 上一会话在阶段 3 提交后直接开始阶段 4 的测试改造，未回写执行记录与打勾，中断点只留在工作区。
2. `/{user_id}/migrate` 与保留的点详情路由 `/{user_id}/{point_id}` 同属两段路径；删掉 migrate 路由后，Starlette 仍按路径匹配到 `/{user_id}/{point_id}`，但该路由没有 POST 方法 → 返回 405（路径命中、方法不允许），而非 404（路径不存在）。
3. 规格变更格式只定义 ADDED/MODIFIED/REMOVED/RENAMED **Requirements** 四种；MODIFIED 必须整块复制正式规格需求连同全部保留场景。用自造的场景级小节和省略场景的正文，同步时无法安全整块替换（会删掉没写到的场景）。
4. Next dev 首屏水合未完成时，受控 `<input>` 的 `fill` 值会被 React 水合重置，按钮 `disabled` 条件（依赖 state）不满足；`[role=alert]` 全局唯一命中是 Next.js 的 `#__next-route-announcer__`（恒为空文本），不是面板里的错误 `<div role="alert">`。

## 失败的尝试

- 直接按 delta 整块替换正式规格：会把「信息库总览」6 个场景、「读取档案」5 个未写场景等整段冲掉。不可取。
- 用环境变量 `FLUXCV_API_KEY=""` 让隔离后端「未配置 LLM」：`config.py` 的 `refresh_settings_from_env_file()` 每次调用会从 `.env` 重载（且 PowerShell `$env:X=""` 语义不定），`/api/ai/status` 仍报 `has_api_key=true`；改用 provider/base_url 覆盖也受 `.env` 干扰，最终接受「LLM 端点不可用→502」作为失败路径证据。

## 有效的方案

- 恢复时先核对进行中步骤的真实结果（产物是否已写、任务是否打勾、提交是否存在），再补提交落后的规划产物修订，然后从真实位置继续。
- 已删端点的锁定用两条断言双保险：`test_route_table_has_no_legacy_paths` 断言 OpenAPI 路径表不含该路径（与吸收无关），`test_legacy_endpoint_returns_404` 对会被吸收的 POST 路径断言 405、其余断言 404；规格正文同步写明 405 口径。
- 阶段 3 之后发现 delta 不合式：按用户决定先回 vr-spec-propose 把 4 份补成完整需求块（复制正式规格原块 + 应用声明改动 + 原样保留未提及场景），再同步。
- 数据文件就地清理用 `json.load` → 删 `experiences` → `json.dumps(ensure_ascii=False, indent=2)` 写回，并保留原文件是否以换行结尾；用脚本核对 removed 计数（2/2/2/3/1）与其余字段逐字段相等。
- QA 脚本：`goto` 用 `networkidle`，`fill` 后轮询按钮 `isEnabled`（必要时重填）；错误断言用「等待任一 `[role=alert]` 的 `innerText` 非空」再读取其文本，绕开路由播报器。

## 验证证据

- 后端全量 `pytest -q tests`：1355 passed、1 skipped（基线 1375+1，差值为删除的 `test_point_migration.py` 及若干旧经历/迁移用例）。
- `test_legacy_cleanup.py`：migrate POST 断言 405、experience CRUD 三条断言 404、路由表断言、`point_library.migration`/`data_entry.tagging_service` 导入锁定全绿。
- 隔离浏览器 QA 20/20（Edge headless）：录入页无迁移卡片、总览无旧经历行（空态与有数据态）、点库写入落库、导入抽取失败优雅报错且不写点库/档案、档案响应无 `experiences`。
- 规格同步自检：7 份无变更标题残留、各需求场景数吻合、已删需求消失、无重名。

## 预防

- 删除 REST 端点做 404 锁定时，先确认该路径是否被同前缀的路径参数路由吸收（会 405）；用「路由表不含该路径」的断言做与吸收无关的兜底。（建议作为后端目录规则里「删接口」的一条检查）
- 阶段 3 写 MODIFIED 规格变更必须整块复制正式规格需求含全部保留场景，场景的增/删/改也写在该块内，不自造「MODIFIED/REMOVED Scenarios」小节。
- 中断恢复一律先核对进行中步骤的真实结果再继续，不轻信执行记录的「进行中」。
- 浏览器 QA 断言可见文本用 `innerText`（排除 RSC 脚本负载与隐藏元素），错误断言过滤非空 `[role=alert]`。
