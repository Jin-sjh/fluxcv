---
modules: [backend/config, backend/services, backend/routes/config, frontend/model-config, workflow/spec-sync]
tags: [模型配置, 密钥边界, env原子写入, 临时连接测试, 脱敏, 草稿状态机, 缓存失效, 正式规格同步, 审查测试缺口]
problem_type: 功能
---

# 经验记录：模型配置（model-config）

## 现象

1. 阶段 1 发现正式规格与本次需求冲突：原 `llm-management` 的“密钥边界”明确 `POST /api/config` 不得接收 `api_key`/`base_url`、`POST /api/test-connection` 不得接收 `api_key`/`base_url`/`model`，而提案要改为受 `FLUXCV_ADMIN_TOKEN` 保护的可写接口。经用户裁决后，规格与实现一起从“只读”改为“可写、可清除、临时测试”。
2. 阶段 4 测试全绿后，阶段 5 独立只读审查仍找出 2 条 WARNING：路由级保存测试只验证了 `.env`/`settings` 更新和 spy 记录到 `reset_clients`，没有在保存后真实发起下一次连接测试证明缓存失效、新值生效；临时连接测试把 `create_async_client` 整体替换成桩，没有直接断言临时客户端的 `max_retries == 0`。两条实现本来正确，缺的是自动化证明，补两条回归测试（`9fdc692`）后复查关闭。
3. 规格一致性检查发现 `design.md` 与 `baseline.md` 仍写“前端有 3 个 `profile-panel-*` 残留文件、`npx tsc --noEmit` 90/243 个错误需临时 tsconfig 对照”，但历史提交 `4a5504d` 已删除残留并修复类型，本次 `npx tsc --noEmit` 直接 0 错误；过期的基线/设计前提若照抄会让验证口径出错。
4. 任务 1.5 为证明清除后的集成用例能失败，临时把 1.1–1.4 实现还原到任务起点 `8e05cd8`，用例按预期得到 DELETE 路由 404；恢复实现后 8 个目标用例通过。

## 根因

1. 旧规格和旧测试把“忽略请求字段”当成契约。需求要改变密钥边界时，若不先走阶段 1 裁决并在阶段 3 改写需求块，实现、测试和正式规格会各自停在旧承诺上。
2. “功能测试通过”不等于安全/运行时副作用有回归保护：保存路径的关键副作用（重置客户端缓存、下一次真实调用使用新配置）和临时客户端的底层参数（SDK 重试关闭）在测试里被替身绕过，只有实现正确、没有测试能区分对错。
3. 测试基线文档是历史快照；后续提交修了既有类型/Lint 错误但没回写 `baseline.md`/`design.md`，阶段 5 必须用本次实际命令结果校正。
4. 密钥是特殊输入：FastAPI 默认 422 会在 `detail.input` 回显字段或整个请求体，通用异常处理还会记录异常原文和 traceback；只在服务层校验或在路由返回 `str(e)` 都可能把 Key 写进响应或日志。

## 失败的尝试

- 任务 1.2 最初直接抛普通校验错误时，422 消息会带 `Value error, ` 前缀；固定中文错误改用 `PydanticCustomError` 才不夹杂英文前缀，也不回显输入。
- 设计阶段放弃“临时连接测试先改写 `settings` 再恢复”：异步并发时其他请求可能读到未保存的 Key/Base URL，客户端缓存也会被污染。改为一次性客户端、测试结束在 `finally` 关闭，不改全局状态。
- 设计阶段放弃“在保存接口里用 `api_key: null`/空串表示清除”：它与“保存时 Key 留空表示保持原值”冲突，容易误操作；改用幂等 `DELETE /api/config/api-key`。
- 保存后立即生效最初主要靠 service spy 和浏览器人工走查证明，路由级没有真实下一次调用断言；审查指出后才知道这个缺口。

## 有效的方案

1. **配置写入与运行时更新保持原子顺序**：`services/model_config.py` 先计算新文件内容，写同目录临时文件（fsync、权限受限）后 `os.replace`；写盘成功后才更新 `os.environ`、`settings` 并调用 `llm_service.reset_clients()`；失败清理临时文件并保持原 `.env` 与运行时旧值。清除 Key 把有效与注释的 `FLUXCV_API_KEY=` 行值清空（保留 `#`），同步清空进程环境变量与 `settings` 并重置缓存，重复清除幂等。`ENV_PATH` 支持进程级 `FLUXCV_ENV_FILE` 覆盖，测试与浏览器 QA 全部隔离到临时 `.env`。
2. **密钥从输入到输出全链路封口**：请求模型统一校验（Key 拒绝换行/控制字符/内部空白/超长并 strip，空白视为未提供；Base URL 拒绝控制字符/空白/内嵌凭据/非法 scheme；模型名沿用既有规则）；路由级 `APIRoute` 捕获 `RequestValidationError` 返回固定中文 422，不含 `input`；保存/清除失败返回固定文案，不返回 `str(e)`、不记录请求体或异常原文；网关 `redact(text, extra_secrets)` 同时脱敏已保存密钥和本次临时传入的任意形态密钥，响应、错误详情、日志、用量记录都有无 Key 断言；管理令牌门禁继续在请求体解析前返回 401。
3. **临时连接测试走一次性客户端**：带任一临时 `api_key`/`base_url`/`model` 时，经 `llm_service.create_async_client` 创建 `AsyncOpenAI(max_retries=0)`，`check_connection` 使用临时参数和 `extra_secrets` 并在 `finally` 关闭客户端；不修改 `settings`、缓存和 `.env`。无请求体或无参数时保留旧路径，继续使用缓存客户端，兼容 `/resume` 现有调用。
4. **前端弹窗用本地草稿状态机**：Key 只在弹窗内存草稿中（`type="password"`、`autoComplete="new-password"`，不回显、不写浏览器存储）；移除父组件逐字段回写，避免输入导致 `hasChanges` 被重置；`isLoaded` 晚到且用户未编辑时只同步一次草稿；任何字段变化清空旧测试结果；测试连接发送未保存草稿的 snake_case 字段且不保存；清除 Key 用内联二次确认，取消不发请求，确认后清空 Key 草稿并保留 Base URL/模型草稿；保存成功以服务端响应同步状态。
5. **用独立审查和真实副本验证兜底**：阶段 5 独立只读子 agent 审查两轮，WARNING 补约束型回归测试，SUGGESTION 逐条核实并写明处理/不处理理由；浏览器 QA 用 `FLUXCV_ENV_FILE` 与 `DATA_DIR` 临时副本加本地 mock LLM，覆盖 Key 不回显、未保存表单测试、保存即时生效、清除取消/确认和无参连接测试；构建后还原 `frontend/dist`。

## 验证证据

- 后端 `cd backend && ./venv/Scripts/python -m pytest -q tests`：阶段 5 最终 898 passed、1 skipped（Windows 跳过 POSIX 权限位用例；任务 3.2 时 896，审查修复新增 2 条回归测试）。
- 前端 `npx tsc --noEmit` 退出码 0、0 错误；`npm run lint` 0 错误、2 个既有警告；`npm run build` 通过（7 个静态路由），构建后已还原 `frontend/dist`。
- 浏览器 QA：临时 `.env` 与 `DATA_DIR` 副本下走通 Key 不回显、未保存草稿测试连接、保存无需重启生效、清除取消不发请求、确认清除保留 Base URL/模型、`/resume` 无参测试返回 200“未提供 API 密钥”；真实 `backend/.env` 不存在，`backend/data/` 与 `frontend/dist` 无改动。
- 验收条件 1–8 逐条有证据；独立审查首轮 CRITICAL 0 / WARNING 2 / SUGGESTION 5（2 条 WARNING 修复于 `9fdc692`，4 条 SUGGESTION 不处理），第 2 轮 0/0/0；规格一致性无 CRITICAL、无 WARNING，1 条 SUGGESTION（基线过期）。
- PR #20 以 Merge commit `3deac91` 合并；正式规格 `llm-management`“密钥边界”10 个场景与规格变更一致；提交信息检查通过。

## 预防

- **改密钥/权限边界前先搜正式规格和旧测试里的“忽略/不接收”假设**；发现需求与规格冲突先回阶段 1 由用户裁决，再在阶段 3 整块替换需求块并更新旧测试，不要只改实现。
- **“保存后立即生效”要有路由级真实调用断言**：只验证 `.env`、`settings` 和 spy 的 `reset_clients` 不够，还要保存前取一次缓存客户端、保存后走真实接口，断言新 Key/Base URL/模型生效且没有复用旧客户端。
- **测试替身要辨明替掉哪一层**：如果测试把客户端工厂整体 stub 掉，仍需有测试直接构造真实客户端（或最低层）断言 `max_retries == 0` 并在 `finally` 关闭；安全参数不能只靠别的用例间接覆盖。
- **密钥类接口把成功、校验失败、写盘失败、上游失败、畸形 JSON 都纳入不泄露断言**，检查完整响应、日志与用量 JSON 均不含 Key 原文；422 使用固定消息与自定义错误，避免默认 `detail.input` 回显，路由不返回 `str(e)`、不打印请求体。
- **临时外部调用不改全局单例**：优先一次性客户端 + `finally` 关闭；测试/QA 用 `FLUXCV_ENV_FILE` 与临时 `DATA_DIR` 副本隔离，构建后还原 `frontend/dist`。
- **阶段 5 以本次实际命令结果校正基线**：`baseline.md`/`design.md` 的已知错误可能已被历史提交修复，验证记录中注明基线过期，不要误报为新增或历史遗留。
- **独立审查安排在测试全绿之后**：重点看是否存在“实现正确但没有自动化证明”的 WARNING；审查意见先对照代码和测试核实，再定修复或写明不处理理由。
