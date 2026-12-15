---
modules: [backend/security, backend/routes, backend/app.main, backend/tests, frontend/api-client, frontend/admin-token-gate, frontend/resume-page]
tags: [鉴权, 管理令牌, 网关, 默认拒绝, 请求体解析, 依赖顺序, CORS, 路由表, compare_digest, 请求头合并, 审查, 浏览器验证]
problem_type: 缺陷
---

# 经验记录：API 访问控制（管理令牌）

## 现象

1. 路由依赖在请求体解析之后才执行：无令牌的 POST 带畸形 JSON 时返回 422 校验错误，而不是 401。规格要求“未鉴权先返回 401”，只覆盖空请求体的测试没有暴露这一点，是独立审查中发现的。
2. 审查发现：空的 `X-Admin-Token` 请求头会让正确的 Bearer 令牌被忽略；`api-client` 的请求头展开顺序导致调用方传入 `headers` 时覆盖默认的 `Content-Type` 和令牌头；导出接口的错误路径（`requestBlob`）抛出普通 `Error`，401 不会弹出令牌输入框。
3. 第一次全量测试在 120 秒限制处超时，之后逐文件运行全部通过，随后的完整运行 19 秒完成。原因未能确定，没有再次出现。

## 根因

- FastAPI 的路由依赖在请求体解析之后执行，所以依赖无法保证先于 422 校验返回 401。已用测试确认：只挂依赖时，畸形 JSON 得到 422。
- 空字符串请求头的判断写成了 `is None`，而不是判断去空白后是否为空。
- `api-client` 的 `request` 把 `...options` 放在默认 `headers` 之后，`options.headers` 会整体替换默认值；`requestBlob` 单独写了一套错误处理，没有复用 `APIError` 与事件派发。

## 失败的尝试

- 只用路由依赖（设计阶段的方案）：正常路径正确，但不满足畸形 JSON 的 401 要求。
- 用 `app.openapi()` 检查所有路由是否受保护：会漏掉 `include_in_schema=False` 的路由和 HEAD、OPTIONS 方法。改用 `app.router.routes` 下 `_IncludedRouter.effective_route_contexts()` 逐个取得完整路径与方法后，覆盖检查才完整。
- 在测试中用 httpx 发送非 ASCII 字符串请求头：httpx 直接报错。改为发送原始 UTF-8 字节，才能模拟真实的线上请求。
- 测试中修改 `CORS_ORIGINS` 设置：无效，因为 CORS 中间件在导入时就已读取。改为依赖默认值并在注释中说明。

## 有效的方案

- 新增 ASGI 外层网关 `AdminTokenGate`，在路由与请求体解析之前检查令牌，默认拒绝；只有明确列出的 (方法, 路径) 和 OPTIONS 预检放行。网关注册在 CORS 之前，使 CORS 处于最外层，401 响应也带允许来源的 CORS 头。路由依赖保留，作为每个路由器的显式声明。
- 令牌比较先把两边转为 UTF-8 字节，再用 `hmac.compare_digest`，避免非 ASCII 输入抛出 TypeError（Starlette 按 latin-1 解码请求头，直接比较会得到 500）。
- 空白的 `X-Admin-Token` 也回退到 Bearer 头。
- `api-client` 的请求头统一经 `Headers` 合并：默认值 → 调用方 → 令牌头（最后），三者都不会互相覆盖。`requestBlob` 与 `request` 共用同一个 `send` 和错误处理。

## 验证证据

- 后端：`pytest -q tests` 825 passed，基线 799 加新增的 26 项鉴权测试；路由覆盖测试遍历真实路由表，所有非开放路由无令牌返回 401。
- 畸形 JSON 测试 `test_malformed_json_without_token_returns_401_not_422` 在网关加入前失败（得到 422），加入后通过。
- 前端：`tsc` 与 `next lint` 0 错误；浏览器实测：401 弹框、保存、清除、503 提示、两个并发 401 只开一个框。
- 独立审查的 6 条意见逐条核实后处理，结论记录在 `verification.md` 的“审查”表中。

## 预防

- **项目级（建议写入规则，待用户审核）**：凡是需要“先鉴权、后处理请求体”的接口保护，不要只依赖 FastAPI 路由依赖；在请求体解析之前放一个 ASGI 外层网关，并采用默认拒绝。路由依赖只作为声明。
- 为鉴权类改动写测试时，必须包含“畸形请求体”和“不存在的路径”两种无令牌请求，否则只覆盖空请求体，会漏掉 422 先于 401 的问题。
- 测试 FastAPI 的路由表时，使用 `app.router.routes` 及 `effective_route_contexts()`，不要依赖 `app.openapi()`。
- 中间件的注册顺序决定外层：后加的先执行。需要 CORS 包住其他响应时，CORS 必须最后注册。
- 前端请求头合并要用 `Headers` 或显式展开，并且认证头放在最后。
- 所有请求路径（包括导出的 blob 请求）都应走同一个错误处理函数，否则认证事件派发会遗漏。
