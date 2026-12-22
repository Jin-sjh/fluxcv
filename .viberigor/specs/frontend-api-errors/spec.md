# frontend-api-errors Specification

## Purpose
前端统一解析后端错误响应并生成可读的错误消息供各页面展示，让 FastAPI 422 的字段校验错误显示为可读文本而不是 `[object Object]`，同时保留既有错误优先级与 401/503 令牌事件。

## Requirements

### Requirement: 前端解析后端错误消息
前端收到非 2xx 响应时 SHALL 按下列顺序生成 `APIError.message`：响应体是对象且 `message` 是长度大于 0 的字符串时使用它；否则 `detail` 是长度大于 0 的字符串时使用它；否则 `detail` 是数组时逐项处理——丢弃不是对象的项以及 `msg` 不是非空字符串的项，`msg` 取去首尾空白后的文本，`loc` 是数组时把其中字符串和数字项转成字符串用 `.` 连接、拼接结果非空时输出 `loc: msg` 否则只输出 `msg`，剩余项用 `；` 连接，结果非空时使用它，否则使用“请求参数不合法”；否则回退到 `statusText`（非空时），再回退到 `HTTP <状态码>`。任何情况下 MUST NOT 把对象或数组直接作为错误消息输出（例如 `[object Object]`）；MUST NOT 把 `detail` 数组项里的 `input` 等内容拼进消息。`APIError` 的 `status`、`code`、`details` MUST 保持不变；401 与 503 的事件行为按请求面分流：业务接口的 401 触发会话失效事件（跳转登录页），运维面接口的 401 与 503 `ADMIN_TOKEN_NOT_CONFIGURED` 保留既有令牌事件；业务接口的 503 `AUTH_NOT_CONFIGURED` 作为普通错误交由调用方展示，不触发令牌事件。

#### Scenario: 422 校验数组带字段位置
- **WHEN** 后端返回 422 与 `{"detail":[{"type":"missing","loc":["body","content"],"msg":"Field required","input":{}}]}`
- **THEN** 生成的 `APIError.message` 为 `body.content: Field required`，不含 `[object Object]` 与 `input` 内容

#### Scenario: 多项校验错误与缺少位置
- **WHEN** 后端返回 422，`detail` 数组包含带 `loc` 的项、没有 `loc` 的项、不是对象的项，以及 `msg` 不是字符串的项
- **THEN** 只保留有效项并用 `；` 连接；没有 `loc` 的有效项只输出 `msg`；`loc` 为空数组或没有可用部分时同样只输出 `msg`

#### Scenario: 数字位置段
- **WHEN** `detail` 项为 `{"loc":["body","selection",0,"point_ids"],"msg":"Field required"}`
- **THEN** 消息为 `body.selection.0.point_ids: Field required`

#### Scenario: message 与字符串 detail 的优先级
- **WHEN** 响应体含非空 `message` 和 `detail`，或只含字符串 `detail`
- **THEN** 有 `message` 时使用 `message`；否则使用字符串 `detail`

#### Scenario: 空数组或无可用项回退
- **WHEN** 响应体 `detail` 为空数组，或数组中没有可用的 `msg`
- **THEN** 消息为“请求参数不合法”

#### Scenario: 非数组 detail 或非对象响应体回退
- **WHEN** 响应体为 null、数组，或 `detail` 是对象/数字等非字符串非数组值
- **THEN** 不抛出异常、不输出 `[object Object]`，使用非空的 `statusText`，否则使用 `HTTP <状态码>`
