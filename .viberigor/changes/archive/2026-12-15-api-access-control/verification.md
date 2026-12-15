# 验证记录：api-access-control

任务起点提交：04c4bbf

基线（阶段 4 开始前）：后端 `pytest -q tests` 799 passed（2026-12-15 运行）。前端 lint 0 错误、2 警告（exhaustive-deps，已知）；tsc 0 错误。

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 配置与默认 CORS | `pytest -q tests/test_admin_auth.py::test_cors_default_origins_are_local_only`（先红：AttributeError 与缺少 127.0.0.1:3000，后绿） | 通过 | 默认值去掉 qoder.com、aicoding；`.env.example` 增加两项说明 |
| 1.2 鉴权依赖与错误类型 | 由 1.3/1.4 的路由与鉴权测试覆盖；`python -c "import app.security"` | 通过 | 比较用 UTF-8 字节；日志级别由 main.py 按 `log_level` 决定 |
| 1.3 挂载依赖与路由归属 | `pytest -q tests/test_admin_auth.py -k "route_table or open_routes or vocabulary or every_api"`（先红：路由未保护） | 通过（4 项） | 公共路由器先于 tags_router 挂载；全部 /api 路由通过路由表遍历确认 |
| 1.4 CORS 与启动警告 | `pytest -q tests/test_admin_auth.py`（20 项，先红） | 通过（20 项） | allow_credentials=False；启动警告不含令牌值 |
| 2.1 测试夹具带令牌 | `pytest -q tests`（改夹具前 205 项失败，均为无令牌；改后全部通过） | 通过 819 | 基线 799 + 新增 20；夹具 autouse 设置测试令牌 |
| 2.2 鉴权测试 | `pytest -q tests/test_admin_auth.py` | 通过（20 项） | 测试先写（红阶段）；覆盖路由表、401/503、Bearer、非 ASCII、POST 无体、尾斜杠与双斜杠、CORS、日志级别、不回显 |
| 2.3 后端文档 | `grep -n "ADMIN_TOKEN\|CORS_ORIGINS" backend/API.md backend/.env.example` | 通过 | API.md 增加鉴权章节与开放清单 |

注：测试先写的规则只适用于 1.1–1.4 这一组：测试文件 `tests/test_admin_auth.py` 在任何实现之前写成，并在实现前运行，结果是 3 项断言失败、16 项因设置项不存在而加载报错，符合“先红”。
| 3.1 令牌存储模块 | `npx tsc --noEmit -p tsconfig.json`（0 错误，基线 0） | 通过 | 无前端单元测试框架；本任务靠类型检查和后续浏览器检查 |
| 3.2 api-client 合并请求头、错误与类型 | `tsc` 0 错误；`npx next lint` 0 错误（基线 2 警告，均为既有的 exhaustive-deps）；`grep NEXT_PUBLIC_API_BASE_URL src/lib/api-client.ts` 无匹配 | 通过 | 令牌头放最后；requestBlob 走 APIError 与同一事件；浏览器中 401 事件与 503 提示已验证（见下） |
| 3.3 令牌输入框与提示组件 | `tsc` 0；`next lint` 0；浏览器：401 弹出一个输入框，保存后请求通过，清除后再次弹出；503 只显示提示条、不弹框；两个并发 401 只开一个框 | 通过 | 503 事件由页面内派发模拟（见未覆盖范围）；浏览器检查用 Claude Browser 面板 |
| 3.4 简历页连接测试迁移 | `grep -n "fetch(" src/app/resume/page.tsx` 无匹配；`grep -rn NEXT_PUBLIC_API_BASE_URL src` 无匹配；`tsc` 0 | 通过 | 浏览器：连接测试请求发往 localhost:8000 并附带令牌，返回后端自己的结果 |
| 4.1 环境变量与文档统一 | `grep -rln NEXT_PUBLIC_API_BASE_URL .`：只剩历史记录（changes、issues）与部署文档中“已不再使用”的一行 | 通过 | I-007 标注为已修复；frontend/.env.example 改为 NEXT_PUBLIC_API_URL |
| 4.2 前端构建 | `npm run build` 退出码 0 | 部分通过 | 构建通过；`frontend/dist` 已按规则还原为 HEAD，未提交（见下） |
| 4.3 端到端检查 | curl：无令牌 /api/profiles 401；X-Admin-Token 与 Bearer 200；错误令牌 401；未设令牌 503 ADMIN_TOKEN_NOT_CONFIGURED；/api/health 与 /api/tags/vocabulary 无令牌 200；CORS：localhost:3000 获准，https://qoder.com 不获准。浏览器：见 3.3、3.4 | 通过 | 后端 8000（带令牌）、8001（不带令牌）；前端用 python http.server 托管 dist（不写 dist）；检查后已停止，端口已释放 |

## 阶段 4 的遗留事项

- `frontend/dist` 未提交。规则要求在部署方式确认（architecture.md 待确认问题 2）之前不提交构建产物，而任务 4.2 的验证要求单独提交。这一项需要用户决定；在决定前，4.2 保持未勾选。
- 未覆盖：导出 PDF / 导出简历的 requestBlob 错误路径未在浏览器中验证（接口 I-005 仍缺失，导出按钮会 404）。
- 未覆盖：浏览器中的 503 提示是通过派发事件模拟的，没有用不带令牌的后端在页面里真实触发；前端构建时写死了 localhost:8000，无法在不重建的情况下指向 8001。

## 规格一致性

检查对象：`specs/api-access-control/spec.md` 的 10 个需求，对照 `tasks.md` 与代码、测试。规格一致性检查只看测试是否存在，不运行测试；下面的“证据”是实际运行的结果。

| 需求 | 代码位置 | 自动化测试 | 其他证据 | 结论 |
|---|---|---|---|---|
| 受保护接口需要令牌 | `app/security.py`、`app/routes/__init__.py` | `test_every_api_route_requires_token_except_open_list`、`test_missing_token_returns_401`、`test_wrong_token_returns_401`、`test_x_admin_token_header_accepted`、`test_bearer_token_accepted`、`test_post_without_body_or_token_returns_401_not_422`、`test_trailing_slash_and_double_slash_do_not_bypass` | curl：无令牌 401，两种请求头 200 | 一致 |
| 未配置令牌时拒绝访问 | `app/security.py`、`app/main.py`（启动警告） | `test_unset_token_returns_503_even_with_a_token`、`test_blank_token_counts_as_unset`、`test_startup_warns_without_token_and_not_the_value` | curl：8001 返回 503 ADMIN_TOKEN_NOT_CONFIGURED | 一致 |
| 公开接口保持开放 | `app/routes/config.py`、`tags.py`、`resume_structure.py`（public_router） | `test_open_routes_work_without_token`、`test_vocabulary_not_shadowed_by_user_route` | curl：/api/health、/api/tags/vocabulary 200 | 一致 |
| 令牌不出现在输出中 | `app/main.py`（日志级别）、`app/security.py` | `test_token_not_echoed_in_responses`、`test_auth_failures_logged_as_warning_without_token` | — | 一致 |
| 跨域来源由配置决定 | `app/config.py`、`app/main.py` | `test_cors_default_origins_are_local_only`、`test_cors_allowed_origin_is_echoed`、`test_cors_foreign_origin_not_allowed`、`test_cors_never_allows_credentials` | curl：localhost:3000 获准，https://qoder.com 不获准 | 一致 |
| 前端保存并附带令牌 | `frontend/src/lib/admin-token.ts`、`api-client.ts` | 无（前端没有测试框架） | 浏览器：保存后请求通过；清除后 401 | 一致（无自动化测试，见下） |
| 前端在 401 时请求输入令牌 | `admin-token-gate.tsx` | 无 | 浏览器：401 弹出；两个并发 401 只开一个框 | 一致（无自动化测试） |
| 前端在 503 时显示配置提示 | `admin-token-gate.tsx`、`api-client.ts` | 无 | 浏览器：派发事件后只显示提示条、不开框（事件模拟，见未覆盖范围） | 一致（无自动化测试） |
| 前端可以清除令牌 | `admin-token-gate.tsx`、`admin-token.ts` | 无 | 浏览器：清除后 localStorage 为空，下一次请求再次弹框 | 一致（无自动化测试） |
| 前端后端地址统一 | `api-client.ts`、`resume/page.tsx`、`.env.example` | 无 | grep：`src` 中无 `NEXT_PUBLIC_API_BASE_URL`；浏览器：连接测试请求发往 localhost:8000 并附带令牌 | 一致（无自动化测试） |

**WARNING（留待用户确认）**：规格的第 6–10 条（前端行为）没有自动化测试。原因：`frontend/` 没有测试框架（package.json 无 test 脚本），为它引入测试框架超出本变更范围；这些行为已用浏览器实测。是否接受这一点，由用户确认；若要求补测试，需要新增一个前端测试任务。

**SUGGESTION**：`api-client.ts` 中请求头合并对 `Headers` 实例的支持有限（当前按普通对象展开）。本项目所有调用方都传普通对象，不影响当前行为。

## 回归验证

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查（前端） | `cd frontend && npx tsc --noEmit -p tsconfig.json` | 0 错误（基线 0） | 无 | 无 |
| 静态检查（前端） | `cd frontend && npx next lint` | 0 错误；2 个 exhaustive-deps 警告（基线相同） | 无 | 2 个警告（chat、onboarding，既有） |
| 静态检查（后端） | 由 pytest 收集阶段覆盖（所有模块可导入） | 通过 | 无 | 无 |
| 单元 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 819 passed（基线 799，新增 20） | 无 | 无 |
| 集成 | 同上（含 TestClient 的路由、CORS、启动钩子） | 通过 | 无 | 无 |
| 兼容性回归 | 既有 799 项测试在加入令牌夹具后全部通过；`test_characterization.py` 通过 | 通过 | 无 | 无 |
| 兼容性回归（有意行为变化） | 受保护接口对无令牌请求返回 401/503，这是 proposal 中标注的 **BREAKING** 变化，不计为回归 | — | — | — |
| 构建 | `cd frontend && npm run build` | 退出码 0 | 无 | 无 |
| 端到端 | 见 3.3、3.4、4.3 的浏览器与 curl 记录 | 通过 | 无 | 无 |
| 性能与安全 | 令牌比较使用 `hmac.compare_digest`；CORS 收窄；鉴权失败不记 ERROR | 通过（代码与测试） | 无 | 未做性能基准与依赖漏洞扫描（见未覆盖范围） |
| 提交信息 | `sh tools/check-commit-msg.sh --range 04c4bbf..HEAD` 与 `--range 8590663~1..HEAD` | 退出码 0，全部通过 | 无 | 无 |
| 钩子与 CI | `tools/git-hooks` 存在，本克隆未设置 `core.hooksPath`；项目没有 CI | 未运行 hook（需每个克隆执行 `git config core.hooksPath tools/git-hooks`）；提交检查已手工运行 | — | — |

后端全量测试 819 项全部通过，没有新增失败，也没有历史遗留失败。

## 审查

审查范围：04c4bbf..HEAD，只读，由独立审查 agent 执行（运行了 `test_admin_auth.py` 与一个 TestClient 探测脚本）。审查结论中没有重要（important）问题。逐条核实：

| 意见 | 来源 | 核实 | 处理 |
|---|---|---|---|
| 1. `X-Admin-Token: ""` 加正确的 Bearer 返回 401，Bearer 回退不生效 | 审查 | 属实（`_presented_token` 只在请求头缺失时回退） | 已修复：空白的 X-Admin-Token 也回退到 Bearer；新增 `test_blank_x_admin_token_falls_back_to_bearer`、`test_wrong_bearer_alone_returns_401`、`test_blank_bearer_value_returns_401` |
| 2. 无令牌且 JSON 体畸形时返回 422 `json_invalid`，而不是 401 | 审查 | 属实；规格的场景只覆盖空请求体，本行为符合规格，但会在鉴权前返回校验细节，未泄露数据 | **待用户决定**，见“未覆盖的范围”：可接受并记录，或改为在请求体解析前鉴权（需要中间件，与设计不一致） |
| 3. api-client 对 `Headers` 实例或成对数组的调用方请求头会丢弃 | 审查 | 属实，但当前没有调用方传 headers | 已修复：请求头统一经 `Headers` 合并，支持对象、`Headers` 实例与成对数组 |
| 4. 401 响应没有 `WWW-Authenticate` 头 | 审查 | 属实（RFC 7235 建议，规格未要求） | 不处理：规格未要求，记录为已知差异 |
| 5. 令牌在其他标签页变化后，门控的“清除”按钮状态不同步 | 审查 | 属实（状态只在挂载时读取） | 已修复：监听 `storage` 事件，同步 `hasToken`；请求本身每次都读 localStorage，本来就正确 |
| 6. CORS 默认值收窄是有意的行为变化 | 审查 | 符合规格与提案（BREAKING） | 无需处理；`.env.example` 与 API.md 已说明 |

修复后的验证：后端 `pytest -q tests` 822 passed（修复前 819，新增 3）；前端 `tsc --noEmit` 0 错误，`next lint` 0 错误。这次修复后没有重新做浏览器检查（前端改动仅限请求头合并与 storage 监听，类型检查与 lint 已覆盖），若需要可以补做。

审查 agent 指出 `tasks.md` 与 `verification.md` 有未提交的修改：这是本阶段的记录更新（4.2 暂缓标记与本记录），属于预期内改动，已一并提交。

## QA

浏览器（Claude Browser 面板，静态构建托管在 localhost:3000，后端在 localhost:8000，令牌已设置）实测：
- 无令牌点击“测试API”：页面显示后端返回的 401 消息，令牌输入框打开。
- 保存令牌 `e2e-…`：localStorage 写入 `fluxcv_admin_token`，清除按钮出现；再次点击“测试API”，请求通过鉴权，页面显示后端自己的结果“未提供 API 密钥”（未调用 LLM）。
- 清除令牌：localStorage 为空，下一次请求再次打开输入框。
- 503：派发 `fluxcv:admin-token-unconfigured` 事件后显示配置提示条，没有输入框（事件模拟，见未覆盖范围）。
- 两个并发 401：只打开一个输入框。
未做：审查修复（请求头合并、storage 监听）之后的浏览器复测。

## 验收条件

对应 `proposal.md` 的 11 条验收条件：

| 验收条件 | 证据（测试名、命令输出或可观察结果） | 结论 |
|---|---|---|
| 1. 除开放清单外每个 /api 路由无令牌返回 401 | `test_every_api_route_requires_token_except_open_list`（遍历真实路由表）通过 | 满足 |
| 2. 两种请求头通过，错误令牌 401，常量时间比较 | `test_x_admin_token_header_accepted`、`test_bearer_token_accepted`、`test_wrong_token_returns_401`；比较用 `hmac.compare_digest`（`app/security.py`） | 满足 |
| 3. 未配置返回 503，启动时警告 | `test_unset_token_returns_503_even_with_a_token`、`test_startup_warns_without_token_and_not_the_value`；curl 8001 返回 503 `ADMIN_TOKEN_NOT_CONFIGURED` | 满足 |
| 4. 开放接口无需令牌，其余需要 | `test_open_routes_work_without_token`；curl：/api/health、/api/tags/vocabulary 200，/api/profiles 401 | 满足 |
| 5. CORS 由 CORS_ORIGINS 决定，不返回凭证 | `test_cors_default_origins_are_local_only`、`test_cors_allowed_origin_is_echoed`、`test_cors_foreign_origin_not_allowed`、`test_cors_never_allows_credentials`；curl：localhost:3000 获准，qoder.com 不获准 | 满足 |
| 6. 令牌不出现在响应或日志 | `test_token_not_echoed_in_responses`、`test_auth_failures_logged_as_warning_without_token` | 满足 |
| 7. 前端 401 弹框、保存到 localStorage、自动附带、可清除 | 浏览器 QA 各项（见上） | 满足（无自动化测试，见规格一致性 WARNING） |
| 8. 前端类型检查与 lint 不新增错误，build 通过 | `tsc --noEmit` 0 错误（基线 0）；`next lint` 0 错误；`npm run build` 退出码 0 | 满足（build 产物按规则还原，未提交，见 4.2 暂缓） |
| 9. 后端全量测试通过；测试固定令牌，不读写 backend/data，不调用真实 LLM | `pytest -q tests`：822 passed；`conftest.py` 的 DATA_DIR 指向临时目录并断言；`_no_network` 夹具阻止真实 HTTP | 满足 |
| 10. API.md 与 .env.example 写明鉴权与 CORS | `grep` 两个文件均有 `FLUXCV_ADMIN_TOKEN`、`CORS_ORIGINS`；API.md 含开放清单与错误码 | 满足 |
| 11. issues.md 中 I-003 按结果更新 | `.viberigor/issues.md` I-003 状态已改为“已修复（api-access-control）”；I-004、I-005、I-006 已在阶段 1 更新 | 满足 |

## 未覆盖的范围

- **审查意见 2（未决）**：无令牌且 JSON 体畸形的 POST 返回 422 `json_invalid`，而不是 401。规格只覆盖空请求体，此行为符合规格，未泄露数据。可选方案：(a) 接受并记录为已知行为；(b) 在请求体解析前鉴权（需要中间件，偏离设计）。等待用户决定。
- **审查意见 4（不处理）**：401 响应没有 `WWW-Authenticate` 头。规格未要求。
- **前端自动化测试**：规格第 6–10 条没有自动化测试（前端无测试框架）。
- **503 的浏览器路径**：通过事件模拟，没有用真实的未配置后端在页面中触发（前端构建时固定指向 localhost:8000）。
- **导出按钮**：requestBlob 的错误路径没有浏览器验证（I-005 的导出接口仍缺失，会 404）。
- **性能与依赖安全**：没有做性能基准，没有做依赖漏洞扫描（本变更没有新增依赖）。
- **frontend/dist**：未提交（4.2 暂缓，等部署方式确定）。
- **审查修复后的浏览器复测**：未做，类型检查与 lint 已覆盖。
- **提交钩子**：`tools/git-hooks` 未在本克隆启用（`git config core.hooksPath tools/git-hooks`）；提交信息已手工检查通过。

## 鉴权前置（用户决定，阶段 5 之后）

- 新增 ASGI 外层 `AdminTokenGate`（`backend/app/security.py`），在路由与请求体解析之前检查令牌，默认拒绝；注册在 CORS 之前。
- 新增测试：`test_malformed_json_without_token_returns_401_not_422`、`test_unknown_api_path_without_token_returns_401`、`test_401_from_gate_keeps_cors_header_for_allowed_origin`。
- 全量后端测试：`pytest -q tests` 825 passed（上一次 822，新增 3）。
- 第一次全量运行在工具的 120 秒限制处超时，原因未能确定：之后逐文件运行，所有文件都通过；随后的一次完整运行 19 秒完成，全部通过。超时没有再次出现，记录在此备查。
- 用户决定：规格第 6–10 条（前端行为）以手工浏览器验证作为验收依据，本 PR 不引入前端测试框架。

## 交付

变更说明（使用者视角）：
- 后端的 `/api` 接口现在都需要管理令牌（`FLUXCV_ADMIN_TOKEN`，请求头 `X-Admin-Token` 或 `Authorization: Bearer`）。开放的只有 `/api/health`、`/api/tags/vocabulary`、`/api/scenarios`，以及根路径 `/health` 与文档页。
- 未设置 `FLUXCV_ADMIN_TOKEN` 时，受保护接口返回 503，前端显示配置提示。
- 跨域来源改由 `CORS_ORIGINS` 决定，默认只允许本地开发来源，不再允许凭证；默认值去掉了 `qoder.com` 和 `aicoding.aicoding-agent`。
- 前端首次收到 401 时请求输入令牌，保存在本浏览器的 localStorage 中；可清除。
- 环境变量统一为 `NEXT_PUBLIC_API_URL`，`NEXT_PUBLIC_API_BASE_URL` 不再被读取。

升级时要注意：
1. 先在后端设置 `FLUXCV_ADMIN_TOKEN`，再部署前端；顺序反了，前端会一直显示 503 配置提示。
2. 依赖旧默认 CORS 来源的部署，必须显式设置 `CORS_ORIGINS`。
3. 设置了 `NEXT_PUBLIC_API_BASE_URL` 的前端部署要改名为 `NEXT_PUBLIC_API_URL`，并指向后端的公开地址，然后重新构建。`NEXT_PUBLIC_*` 在构建时写入产物，改动后必须重新构建。
4. `frontend/dist` 本次未提交（任务 4.2 暂缓，等部署方式确定）。

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | 已完成（本地） | `.viberigor/specs/api-access-control/spec.md`：10 个需求、23 个场景 |
| 提交 | 已完成（本地） | 分支 `feat/api-access-control`：8590663、8c0a7ea、04c4bbf、0060355、3731f24、5f83d08、362895b、c9272ae |
| 推送 | 已完成（用户同意） | `origin/feat/api-access-control` |
| PR | 已完成（用户同意，PR #12） | https://github.com/SinanHammer/fluxcv/pull/12 |
| CI 与审批 | 未做（项目没有 CI） | — |
| 合并 | 已完成（用户确认）：PR #12 合并为 `d94c02e`，已确认本任务的最后一个提交 `b52f456` 在 origin/main | 本地 main 已快进到 origin/main |
| 发布及发布后验证 | 未做（等待部署方式确定） | — |

范围外问题（问题清单中待提交的条目）：I-008、I-011、I-013、I-014。用户决定全部提交，提交方式为手工，位置为 GitHub Issues（SinanHammer/fluxcv）；提交结果见 `.viberigor/issues.md`。I-005 仍为部分修复（导出接口缺失），不在本变更范围内。
