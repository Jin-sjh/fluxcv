# Spec Delta

## MODIFIED Requirements

### Requirement: 密钥边界
API 密钥 MUST 只保存在服务端 `.env`（或仅用于单次测试的临时内存参数），MUST NOT 持久化到浏览器存储。接口响应、错误详情、日志和用量记录 MUST NOT 包含密钥值，也 MUST NOT 包含形如 `Bearer xxx` 或 `sk-...` 的令牌；网关日志 SHALL 把这些内容及本次临时传入的任意形态密钥替换为 `***`。`POST /api/config` SHALL 接受可选的 `api_key`、`base_url` 并写入 `.env`；`DELETE /api/config/api-key` SHALL 清除密钥；`POST /api/test-connection` SHALL 接受可选的 `api_key`、`base_url`、`model` 作为本次临时测试参数。

#### Scenario: 日志中不出现密钥
- **WHEN** 上游错误信息里含有已保存密钥或本次连接测试临时传入的密钥（包括非 `sk-` 形态）
- **THEN** 日志里该密钥被替换为 `***`，原始错误不出现在任何接口响应中

#### Scenario: 保存配置写入密钥与地址
- **WHEN** 受管理令牌保护的 `POST /api/config` 带有合法 `api_key`、`base_url`、`default_model` 和 `instructor_model`
- **THEN** 后端 `.env` 与运行时配置更新，响应中的 `has_api_key` 为 `true`，响应不包含密钥；后续连接测试和 LLM 调用无需重启即使用新值

#### Scenario: 保存时密钥留空不覆盖
- **WHEN** 已配置密钥后 `POST /api/config` 的 `api_key` 省略、为 `null` 或仅含空白
- **THEN** `.env` 与运行时中的原密钥保持不变

#### Scenario: 配置保存校验失败不落盘
- **WHEN** `POST /api/config` 提交含换行的 `api_key`、非法 `base_url` 或不符合模型名规则的模型
- **THEN** 返回 422 和固定中文错误消息，消息与日志不包含提交的密钥，`.env` 与运行时配置保持不变

#### Scenario: 清除密钥
- **WHEN** 受管理令牌保护的 `DELETE /api/config/api-key` 被调用
- **THEN** `.env` 中不再保留旧密钥值，`has_api_key` 变为 `false`，Base URL 与模型名保留；后续 LLM 调用按未配置密钥分类为 `not_configured`，重复调用仍成功

#### Scenario: 弹窗清除密钥需要二次确认
- **WHEN** 用户在模型配置弹窗点击清除密钥并取消，或确认清除
- **THEN** 取消时不发送清除请求且配置不变；确认后调用清除接口，密钥输入框清空并显示“未配置”，Base URL 与模型名保留

#### Scenario: 弹窗不回显已有密钥
- **WHEN** 后端已配置密钥时打开模型配置弹窗
- **THEN** 密钥输入框为空并显示“服务器已配置”；不修改密钥直接保存不会覆盖或清除已有密钥

#### Scenario: 连接测试使用未保存的表单值
- **WHEN** `POST /api/test-connection` 带有 `api_key`、`base_url`、`model` 或省略请求体
- **THEN** 带有字段时只使用这些临时值测试且不修改 `.env`、运行时配置或客户端缓存；字段省略时回退服务器已保存的值；`api_key` 为空或仅空白时回退已保存密钥；都没有密钥时返回 200 和“未提供 API 密钥”

#### Scenario: 连接测试错误不回显密钥
- **WHEN** 使用临时密钥或已保存密钥进行连接测试且上游失败
- **THEN** 接口返回固定中文错误消息，响应、错误详情、日志和用量记录中都不出现该密钥

#### Scenario: 配置读取接口不回显密钥
- **WHEN** 调用 `GET /api/config`
- **THEN** 响应只包含 `has_api_key` 布尔值，不包含密钥
