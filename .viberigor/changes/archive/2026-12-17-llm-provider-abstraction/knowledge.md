---
modules: [llm_gateway, llm_profiles, llm_adapter, llm_errors, llm_usage, llm_service, model_config, config, routes/config, workspace-ai]
tags: [provider, local-llm, keyless, config-refresh, error-classification, connection-test, usage-cost, browser-qa]
problem_type: 架构
---

# 经验记录：LLM 统一抽象与多厂商适配

## 现象

原实现只面向单一 OpenAI Key：没有 Key 即 `503 LLM_NOT_CONFIGURED`；网关与业务模块按上游错误文本猜测失败类型并自行决定重试；配置只在启动时读取 `.env`，多进程下保存后另一进程看不到；连接测试只测一个模型且错误文案混入上游文本；用量缺少 token 明细、耗时、provider 与费用。需要在保持业务接口错误契约不变的前提下支持 OpenAI/Moonshot/DeepSeek/本地 Ollama/vLLM/自定义服务。

## 根因

- 上游错误无统一结构：不同 SDK 异常与 `BadRequestError.body` 的 `param`/`code` 形态不一，按字符串匹配易误判（例如消息里含 `temperature` 但 `param="model"`）。
- 配置刷新若把文件全部键重放到运行时，会覆盖运行时有意设置的值；且 `Settings` 字段并非都是 `str`（`DATA_DIR` 为 `Path`、`DEBUG` 为 `bool`），直接赋值留下类型错误。
- 本地服务无需密钥但不等于“已配置密钥”，可用性、占位密钥与密钥展示是三个独立概念。
- 前端切换 provider 时的默认 Base URL 规则遗漏 `auto` 场景，导致默认配置切到本地 provider 仍指向 OpenAI 地址。

## 失败的尝试

- 刷新时对所有 `.env` 键调用 `_apply_env_change`（认为幂等）：会把 `save_config` 省略 `instructor_model` 时的运行时回退值改回文件旧值，并在 `BASE_URL`/`DATA_DIR` 等字段上暴露类型问题。
- `_is_temperature_rejection` 在 `BadRequestError` 已有非温度 `param`/`code` 时仍回退检查错误文本：会把其他 400 误判为温度被拒，多请求一次并改变连接测试文案。
- 前端 `auto` 的建议 Base URL 留空：从默认 `auto` + `https://api.openai.com/v1` 切到 Ollama/vLLM 时不更新 URL，保存后以本地 provider + OpenAI 地址发请求，`llm_available=true` 却不可用。

## 有效的方案

- 错误模型独立为 `llm_errors`（四类 kind + 细分 cause + 可重试表 + 固定文案），适配层 `llm_adapter` 按 SDK 异常类型、`http_status`、`body.error.param/code`、`finish_reason`、`Retry-After` 映射；仅在结构化字段缺失时才对文本做兼容探测；温度被拒由适配层单次去温度回退，不占网关尝试次数。
- `llm_profiles` 纯函数解析 provider/base_url/model 档案与能力（温度策略、token 字段、`json_object`、是否需要密钥），`llm_service` 在不需要密钥时使用占位密钥构造客户端且不落盘、不回显。
- 配置加载优先级为进程环境变量 > `.env` > 默认值；记录进程环境键集合与 `.env` 签名/快照，刷新只处理新增、变更、删除的键，并按 `Settings.model_fields` 用 `TypeAdapter` 转换字段类型，非法值告警并保留上一个合法值。
- 连接测试区分缓存客户端与显式覆盖的一次性客户端，按目标（默认/结构化输出/草稿）并发测试、逐项收集 `results` 与固定中文文案；`GET /api/config` 返回 `provider`、`requires_api_key`、`llm_available`，`llm_available = has_api_key or not requires_api_key`。
- 用量记录保留旧字段并扩展明细，本地价格表按路径与 `(mtime_ns, size)` 缓存，缺失/非法返回空费用不抛错；用量写入失败吞掉并记日志。
- 前端 provider 下拉将 `auto` 的建议 Base URL 设为默认 OpenAI 地址，切换时仅在当前值为空或等于上一建议值时替换，保留用户自定义地址。

## 验证证据

- 后端全量 `pytest -q tests`：1242 passed、1 skipped（阶段 5 修复后与重放分支均通过）。
- 相关 6 个测试文件：189 passed、1 skipped；隔离联调 `ALL E2E CHECKS PASSED`。
- 前端 `npx tsc --noEmit`、`npm run lint`、`npm run build` 通过。
- 真实浏览器 QA（隔离后端 + mock OpenAI 端点）：本地免 Key 双模型测试/保存、部分失败固定文案无上游原文、密钥不回显与清除二次确认、工作区 AI 显示/隐藏、清除管理令牌隐藏均通过。
- 回归测试均先失败后通过：`test_refresh_coerces_env_values_to_setting_types`、`test_external_refresh_does_not_revert_omitted_instructor_runtime_fallback`、`test_structured_bad_request_with_other_param_does_not_fall_back_to_text_probe`。

## 预防

- 新增上游错误映射时先按 SDK 异常类型与结构化字段归类，文本探测只能作为两者缺失时的兼容兜底，并补一条“结构化字段指向其他原因”的负向测试。
- `.env` 刷新遵循“只处理变化键 + 按字段类型转换”；给 `Settings` 增加非字符串字段时补类型转换回归测试。
- 新增 LLM provider 时同步更新后端档案、是否需要密钥、前端建议 Base URL 与本地免 Key 提示，并用隔离 env/data + mock 端点的浏览器 QA 复验，禁止读写真实 `backend/.env` 与 `backend/data/`。
- 连接测试的固定中文文案只由 `cause` 映射，不可拼接上游 `message`；密钥与占位密钥只能存在于服务端内存或 `.env`，不得进入响应、日志、用量。
