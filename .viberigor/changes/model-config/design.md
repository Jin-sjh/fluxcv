# Design

## Context

提案（`proposal.md`，已确认决定 A–E）要求把模型配置从“仅服务器 `.env` 只读”改为页面可写：保存 Key、Base URL、默认模型、结构化输出模型，测试未保存的当前值，清除 Key（二次确认），并同步修改 `llm-management` 的密钥边界。核对现状：

- 后端 `backend/app/routes/config.py`：`ModelConfigRequest` 只接收 `default_model`/`instructor_model`，`POST /api/config` 保留 `.env` 中 `FLUXCV_API_KEY`/`FLUXCV_BASE_URL` 原样并直接覆盖写文件；`POST /api/test-connection` 没有请求体参数，始终使用 `settings` 且忽略提交字段；没有清除 Key 的接口。写入路径取 `settings.DATA_DIR.parent / ".env"`，而启动加载固定读 `app/config.py` 的 `ENV_PATH`（`backend/.env`）；默认 `DATA_DIR` 时两者相同，改 `DATA_DIR` 时会分叉。
- 运行时：`settings` 是模块级单例；`llm_service` 全局缓存 `AsyncOpenAI`/`OpenAI` 客户端（含 `reset_clients()` 但配置保存路径未调用）；`llm_gateway.check_connection` 只走 `text("connection_test", ...)`，读 `settings` 与 `llm_service.get_async_openai_client()`；`llm_redact.redact()` 只替换 `settings.FLUXCV_API_KEY` 与 Bearer/`sk-` 形态。
- 请求校验：`MODEL_NAME_PATTERN` 由 Pydantic 校验，非法模型名返回 FastAPI 默认 422，响应 `detail` 会回显该字段 `input`；缺失必填字段等请求校验错误会把整个请求体字典作为 `input` 回显（可能含 `api_key`）；畸形 JSON 的默认 422 也走同一错误结构。若把 `api_key` 放进普通 Pydantic 约束且不处理错误响应，会泄露提交的 Key。
- 错误通路：`main.py` 未注册 `RequestValidationError` 处理器；通用 `Exception` 处理器会记录 `Unexpected error: {exc}` 与 traceback，路由保存异常分支当前会返回 `str(e)`，服务层若二次做 Pydantic/带输入校验会有把 Key 写进日志或响应的风险。
- 未配置 Key 的现有表现并不统一为 503：`llm_gateway` 统一分类为 `not_configured`；`modules/resume_selection/llm.py` 映射 503 `LLM_NOT_CONFIGURED`，JD 分析/简历生成等旧路由按既有降级返回 200（特征测试固定），理解回归范围时必须保留这一差异。
- 前端：`model-config-modal.tsx` 的 Key 只读显示“已配置/未配置”、Base URL 只读，无清除入口；弹窗 `useEffect` 依赖 `config`，字段修改后父组件 `onConfigChange` 更新 `config` 会把 `hasChanges` 重置；`useModelConfig.ts` 只提交两个模型名并在保存后沿用旧 `hasApiKey`；`api-client.ts` 的 `testConnection()` 不接受参数且不带请求体；`resume/page.tsx` 也调用无参 `testConnection()`；项目没有前端自动化测试框架。
- 归档经验：`archive/2026-12-15-llm-management/knowledge.md` 要求写入 `.env` 前把所有值当成可能含换行的输入校验，并覆盖独立审查发现的脱敏/失败路径；`archive/2026-12-15-api-access-control/knowledge.md` 要求管理令牌在请求体解析前生效（本次沿用 `AdminTokenGate`，不改 `PUBLIC_REQUESTS`）；`archive/2026-12-16-core-workspace/knowledge.md` 提醒前端无自动化断言、构建/Lint 会改写 `frontend/dist` 必须还原。

## Goals / Non-Goals

**Goals:**

- 在受 `FLUXCV_ADMIN_TOKEN` 保护的配置接口内完成保存、临时连接测试、清除 Key，全部即时生效且不泄露密钥。
- 配置校验失败、写盘失败、连接失败时，`.env` 与运行时配置要么全部保持旧值、要么全部更新到新值，不出现半更新。
- 前端弹窗可编辑四项配置，Key 不回显；测试连接针对弹窗草稿；清除 Key 有明确二次确认；不改动无参连接测试的旧调用方。

**Non-Goals:**

- 不实现按用途选择模型、多用户自带 Key、配置迁移到 `/workspace`、删除旧页面或旧接口。
- 不做真实 LLM 自动化测试；不修改 `backend/data/`；不提交 `.env` 或真实密钥。
- 不解决前端已有的全局类型错误/Lint 存量问题（I-009），只保证本次改动文件不新增错误。

## Impact Analysis

- **Direct changes**:
  - 后端新增 `backend/app/models/model_config.py`（保存/测试请求模型与全部字段校验）、`backend/app/services/model_config.py`（`.env` 读取、原子写入、运行时应用、客户端缓存失效；不重复做带输入回显的校验）。
  - 后端修改 `backend/app/config.py`（对齐启动加载与配置写入的 `.env` 路径，支持可选进程级 `FLUXCV_ENV_FILE` 供隔离测试/QA，默认仍为 `backend/.env`）、`backend/app/routes/config.py`（路由级校验错误处理、保存/测试/清除接口、响应组装，不把异常原文返回或记日志）、`backend/app/services/llm_service.py`（可复用的临时异步客户端构造）、`backend/app/services/llm_gateway.py`（连接测试的临时参数、模型覆盖、额外脱敏秘密、关闭临时客户端）、`backend/app/services/llm_redact.py`（支持额外秘密列表）。
  - 测试：更新 `backend/tests/test_llm_config_routes.py` 与相关测试夹具（monkeypatch `app.config.ENV_PATH`/`settings`/`os.environ` 并恢复），补充服务/网关/脱敏/鉴权/畸形请求/保存与测试两条路径不泄露 Key 的测试（可新增 `backend/tests/test_model_config_service.py` 等）。
  - 文档：`backend/API.md` 第 13 节、`backend/.env.example` 注释（`FLUXCV_ENV_FILE` 可选说明与页面可写/可清除说明）。
  - 前端修改 `frontend/src/components/model-config-modal.tsx`、`frontend/src/hooks/useModelConfig.ts`、`frontend/src/lib/api-client.ts`、`frontend/src/types/index.ts`、`frontend/src/app/page.tsx`。
- **Upstream / downstream and interfaces**:
  - `GET /api/config` 响应结构保持不变（`base_url`、`default_model`、`instructor_model`、`has_api_key`，无 Key）。
  - `POST /api/config` 新增可选的 `api_key`、`base_url`；原先忽略这两个字段的旧调用方与测试按提案的 **BREAKING** 条款更新。保存成功响应在原有 `config` 上增加 `has_api_key` 布尔值；保存失败仍返回 200 `{success:false, message}`（固定文案，不含输入值）。
  - `POST /api/test-connection` 请求体改为可选；无请求体仍测服务器配置，兼容 `resume/page.tsx` 与旧调用；提供字段时只用于本次测试，不写 `.env`、不改 `settings`、不写缓存。
  - 新增 `DELETE /api/config/api-key`（受管理令牌保护，无请求体）用于清除 Key。
  - 配置接口的请求校验错误统一为 422 + `{status:"error", code:"HTTP_ERROR", message:"<固定中文提示>"}`，不回显任何提交值（替代默认带 `input` 的 422；见 Decisions 2）。
- **Existing data and state**:
  - 后端 `.env` 是本地运行时配置、不入库。启动加载与配置写入统一使用 `app.config.ENV_PATH`（默认 `backend/.env`，可由进程环境变量 `FLUXCV_ENV_FILE` 指向临时文件用于测试/浏览器 QA，生产无需设置）。更新只改本次涉及的变量行，保留其他无关行、注释与顺序；匹配变量名时先对左侧键名 `strip()`（与启动加载一致），注释掉的 `FLUXCV_API_KEY=` 行也一并不再保留旧密钥值（保留 `#` 注释标记、值清空）；写入先到同目录权限受限的临时文件（POSIX 0600 或沿用原文件权限）、失败清理临时文件，再 `os.replace` 原子替换。
  - 保存/清除后更新 `os.environ` 与 `settings`，并调用 `llm_service.reset_clients()`；清除 Key 时同时把 `settings.FLUXCV_API_KEY = None` 并清空（或移除）`os.environ["FLUXCV_API_KEY"]`，不残留旧密钥，与重启后加载空值语义一致；网关后续调用分类为 `not_configured`，各业务接口保持既有表现（`resume_selection` 等映射 503 `LLM_NOT_CONFIGURED`，JD 分析/简历生成等仍按既有特征测试降级为 200）。
  - `llm_usage.jsonl` 增加本次测试/调用记录；连接测试记录实际使用的模型名，不记录 Key 或 Base URL 作为字段。
  - 前端不新增 localStorage 项，继续删除遗留 `fluxcv_model_config`；Key 只存在于弹窗组件内存草稿中。

## Decisions

1. **保存与清除接口**
   - `POST /api/config` 接收 `default_model`（必填）、`instructor_model`（可选）、`api_key`（可选）、`base_url`（可选）。Key 省略、`null` 或仅空格视为“不修改”；提供有效新 Key 时替换。Base URL 省略或 `null` 视为“不修改”，显式提供时必须是合法 `http`/`https` 地址，不能为空。模型名沿用 `MODEL_NAME_PATTERN`。`instructor_model` 保持现有语义：提供时更新运行时与 `.env` 的 `INSTRUCTOR_MODEL`；省略时运行时有效值回退 `default_model`，但 `.env` 中既有 `INSTRUCTOR_MODEL` 行不改写（前端总会发送实际要用的值，页面保存时两者一致）。不在本变更擅自修正直接调用 API 省略该字段的旧行为。
   - 清除 Key 用独立 `DELETE /api/config/api-key`，不放在保存请求的布尔开关里，避免普通保存误删。清除时把匹配到的有效 `FLUXCV_API_KEY` 行（键名允许两侧空格、重复行全部处理）以及被注释的 `FLUXCV_API_KEY=...` 行统一改写为空值（注释行保留 `#` 标记），没有则追加 `FLUXCV_API_KEY=`；不保留旧值。留空变量行可覆盖继承自父进程的环境变量，使“已清除”在默认路径重启后仍成立。Base URL 与模型名保持原样。重复清除幂等成功。
   - 保存/清除成功响应统一返回与 `GET /api/config` 同形的 `{success, message, config:{base_url, default_model, instructor_model, has_api_key}}`，前端保存后以该结果或重新 `GET /api/config` 同步，不自行猜测 `hasApiKey`。
   - 放弃方案：把清除做成 `api_key: null` 或空字符串。它与“保存时 Key 留空表示保持”冲突，容易误操作。

2. **输入校验与错误不回显**
   - 所有请求字段校验只在 Pydantic 请求模型（`app/models/model_config.py`）完成；服务层只接收已校验、已规范化的值，不再调用 Pydantic 或做可能把输入放进异常的校验。保存/清除服务的写盘等失败只返回固定文案，路由不返回 `str(e)`、不记录异常原文/请求体，避免 `pydantic.ValidationError` 或 `str(e)` 把 Key 带进日志/响应。
   - Key：先拒绝含 `\r`、`\n`、其他控制字符或内部空白、超过 4096 字符的输入；再去除首尾空格，空串/仅空格视为未提供；最终保存去除首尾空格后的原值。换行 Key 一律 422，不会被当作空白忽略。
   - Base URL：先拒绝控制字符/换行/空白，长度不超过 2048；使用 `urllib.parse.urlsplit` 要求 scheme 为 `http`/`https`、host 非空，并拒绝 URL 内的用户名/密码（避免把第二个秘密写入 `.env` 并经 `GET /api/config` 回显）。显式空串 422；不自动补 `/`。
   - 模型名：保持 `^[A-Za-z0-9._:/\-]{1,100}$` 规则，非法值 422。
   - 为防止 FastAPI 默认 422 回显字段或整段请求体（可能带 Key），配置路由使用路由级 `APIRoute` 子类捕获 `RequestValidationError`，按出错字段返回固定中文提示（例如“API 密钥格式无效”“API 端点格式无效”“模型名称格式无效”），不返回原始输入、不改全局其他路由的错误格式。这样也避开已知 I-016 中 `detail` 数组在页面显示为 `[object Object]` 的问题。
   - 放弃方案：仅把 `api_key` 留成普通字符串后手工校验，但仍让其他字段走默认 422。缺失字段等默认错误会回显整个请求体，仍可能泄露 Key；服务层保留 Pydantic 二次校验则可能经通用 `Exception` 日志泄漏 Key。

3. **`.env` 写入与运行时生效顺序**
   - `backend/app/config.py` 的 `ENV_PATH` 默认仍为 `backend/.env`，并在导入时允许进程级 `FLUXCV_ENV_FILE` 覆盖它；启动加载（手动读取与 `load_dotenv`）与 `services/model_config.py` 的写入统一使用该路径（服务每次调用时读取 `app.config.ENV_PATH`），解决原先写 `DATA_DIR.parent/.env`、启动读 `backend/.env` 在改 `DATA_DIR` 后分叉的问题。测试通过 monkeypatch `app.config.ENV_PATH` 指向临时文件；浏览器 QA 以 `FLUXCV_ENV_FILE` 指向临时副本，不触碰真实 `backend/.env`。
   - 新服务先接收已校验的值并计算新文件内容；写临时文件（与 `.env` 同目录、权限受限）成功且 `os.replace` 完成后，才修改 `os.environ`、`settings` 并调用 `llm_service.reset_clients()`。任何写盘异常都在替换前发生、清理临时文件并保持 `.env` 与运行时旧值，返回固定失败信息，不把请求值放进 message/日志。
   - 保存 Key/Base URL 后必须重置客户端缓存，否则已缓存的 `AsyncOpenAI`/`OpenAI` 仍带旧 Key/Base URL；保存/清除成功都统一重置一次。写入期间不 `await`，单进程内不会与其他配置请求交错；多 worker 进程运行时各有 `settings`，不在本变更支持范围。
   - 放弃方案：每次调用网关都新建客户端。会丢失缓存语义并改变所有 LLM 调用路径；继续在路由中裸写 `.env` 也不便测试失败回滚、路径对齐与原子性。

4. **临时连接测试走网关独立客户端，不改全局状态**
   - `POST /api/test-connection` 请求体可选，字段为 `api_key`、`base_url`、`model`（前端 `defaultModel` 必须映射到后端键 `model`，不能发 `default_model`）。`model` 沿用 `MODEL_NAME_PATTERN`；`base_url`、`model` 显式提供时与保存接口同样校验，空串/非法值 422（前端不清空成空值提交，清空后点测试会得到“模型名称/API 端点格式无效”的可读错误）；键省略或为 `null` 分别回退服务器值。Key 为空串/仅空格/省略/`null` 回退服务器已保存 Key；两者都没有 Key 时沿用现有 200 `{success:false, error:"未提供 API 密钥"}`，不创建客户端、不调用网关。
   - 请求不带任何字段（含无请求体）时保留原路径：走 `llm_gateway.check_connection(messages)` → `text("connection_test", ...)`，继续使用已缓存的服务器客户端，兼容现有打桩测试与旧调用方。提供任一有效临时字段时，网关用 `llm_service.create_async_client(api_key, base_url)` 创建一次性 `AsyncOpenAI(max_retries=0)`，仍经 `connection_test` 用途的超时/单次尝试/温度/max_tokens/用量记录路径；不修改 `settings`、不调用 `reset_clients()`、不写 `.env`，测试结束在 `finally` 关闭临时客户端。
   - 连接测试响应保留原字段，`config.base_url`/`config.model` 与成功时的 `model_used` 使用本次实际测试值；错误分支里的模型名提示也使用实际测试模型。响应和错误文案仍为固定中文，不回显上游原文。
   - 放弃方案：测试时临时改写 `settings` 再恢复。异步服务并发时其他请求可能读到未保存的 Key/Base URL，客户端缓存也会被污染。

5. **临时 Key 同样脱敏**
   - `llm_redact.redact(text, extra_secrets=())` 在原有 `settings` Key 与 Bearer/`sk-` 规则之外替换本次传入的秘密；网关把本次解析出的 Key 作为额外秘密用于所有失败日志、`GatewayError.detail` 与摘要。即使临时 Key 不是 `sk-` 形态，也不能出现在日志、响应或用量记录中。保存路径请求校验失败、写盘失败、连接测试失败三条路径都按“不含 Key”测试。
   - 路由不主动打印请求体或配置值，连接测试路由记录失败类型与固定界面文案，不把上游 detail 当用户错误返回；网关自身失败日志继续走脱敏文本（不承诺从上游异常文本中移除 Base URL；用量记录只写模型名、尝试次数、结果与 token 数，不写 Key/Base URL）。

6. **前端弹窗草稿与清除确认**
   - 弹窗本地草稿包含 `baseUrl`、`defaultModel`、`instructorModel` 和单独的 `apiKey` 内存输入（初始为空，永不回填、不传给 `updateConfig`、不写 localStorage）。Key 用基础 `Input type="password"`，`autoComplete="new-password"`；状态文案仍显示服务器已配置/未配置。父组件 `config` 只代表服务器已保存配置；移除逐字段 `onConfigChange` 回写，修复输入触发父状态更新导致 `hasChanges` 被重置的问题。
   - 草稿状态机：每次打开弹窗时从当前 `config` 初始化四项草稿并清空 Key、测试结果、错误与清除确认状态；`page.tsx` 把 hook 已有的 `isLoaded` 传给弹窗，若打开时 `isLoaded` 为 false 且用户尚未编辑，则在服务端配置到达后同步一次草稿；一旦用户编辑就不再覆盖，配置加载失败时保持默认值并允许手工编辑。打开期间任何字段（含 Key、Base URL）发生变化都置 `hasChanges` 并清空旧测试结果；只填 Key 也必须能触发保存。取消或关闭弹窗时清空 Key 草稿、测试结果、错误与清除确认状态，重新打开不保留上次输入。
   - 保存：仅当 Key 输入非空时在请求体附带 `api_key`；始终附带草稿 `base_url`、`default_model`、`instructor_model`（`instructor_model` 草稿留空时发送 `defaultModel` 的值，保持弹窗“留空则使用默认模型”与现有 `useModelConfig` 行为；`base_url`/`default_model` 为空时保存请求会收到固定 422 提示）。成功后关闭弹窗、清空 Key 草稿，并用服务端响应的配置更新 hook；失败在弹窗显示可读错误并保留草稿。
   - 测试连接：以草稿 `base_url`、`default_model` 和非空 `api_key` 调用 `apiClient.testConnection({ api_key?, base_url, model: defaultModel })`，不保存、不关闭弹窗、不改变服务器状态。
   - 清除 Key：弹窗内联二次确认（点击“清除 API 密钥”后显示确认说明与“确认清除/取消”）；取消只收起确认、不发请求；确认后调用 `DELETE /api/config/api-key`，成功把 `hasApiKey` 置为 false、清空 Key 草稿并同步父配置，保留 Base URL、模型草稿和已填写的其他未保存内容。清除失败显示固定错误并保留确认或草稿。
   - `apiClient.testConnection(params?)` 保持无参调用不发请求体，只有传入参数时才发 JSON，键名按后端 snake_case；`resume/page.tsx` 无需改动。新增 `apiClient.clearApiKey()`，扩展 `updateModelConfig` 和前端类型的可选字段。

7. **验证与文档**
   - 后端用临时 `.env`（monkeypatch `app.config.ENV_PATH`，不触碰真实 `backend/.env`）覆盖：保存四项更新文件与运行时、客户端缓存失效后下一次调用使用新值、Key 留空保持、省略 `instructor_model` 的旧行为保持、无效输入 422 且文件/运行时不变、原子写失败不变并清理临时文件、带空格/注释的旧 Key 行被清除且文件无旧值、新格式 `.env` 按启动加载逻辑读回（模拟重启）、清除后后续 LLM 走 `not_configured` 且各接口保持原有 503/降级行为、测试连接临时值不改文件与设置、临时 Key 在响应/日志/用量/错误详情中均不出现、无 Key/无请求体旧行为不变、新路由无令牌 401 与畸形 JSON/缺字段不回显。测试夹具用 monkeypatch 恢复 `settings`、`os.environ`、`ENV_PATH` 并重置客户端缓存，避免用例间污染；保存与测试两条路径都包含 Key 泄露断言。
   - 前端无单元测试框架（已知缺口）：阶段 4/5 以 `npx tsc --noEmit`（当前因残留文件语法错误不做语义检查）、临时 tsconfig 排除三个 `profile-panel-*` 的 `tsc --noEmit` 语义基线（对照 243 个已知错误，改动文件不得新增）、`npm run lint`（对比基线，改动文件无新增）、`npm run build`（之后还原 `frontend/dist`）加 `FLUXCV_ENV_FILE` 指向临时 `.env` 副本且 `DATA_DIR` 指向临时数据副本（避免连接测试追加真实 `backend/data/llm_usage.jsonl`）下的浏览器路径验证（编辑、测试未保存值、保存、取消/确认清除）覆盖验收 6；不修改真实 `backend/.env` 与 `backend/data/`。
   - 同步更新 `backend/API.md` 第 13 节与 `backend/.env.example` 注释；规格变更在阶段 3 修改 `llm-management` 密钥边界。

## Compatibility

- 旧 `.env` 中的 `FLUXCV_API_KEY`、`FLUXCV_BASE_URL` 无需迁移，继续生效；保存只更新对应变量行，清除只把有效及被注释的 `FLUXCV_API_KEY=` 行改为空值，其他行/注释保留。
- 启动与写入统一使用 `app.config.ENV_PATH`（默认 `backend/.env`，可被进程环境变量 `FLUXCV_ENV_FILE` 覆盖）；仅当有人显式通过 `FLUXCV_ENV_FILE` 或 `DATA_DIR` 改变路径时，原本写到 `DATA_DIR.parent/.env` 的旧行为会改为写 `ENV_PATH`，这是修正路径分叉，文档需写明。
- `GET /api/config` 字段与语义不变；`POST /api/config` 成功响应保留 `base_url`、`default_model`、`instructor_model` 并增加 `has_api_key`，旧前端读取已有字段不受影响；保存异常仍为 200 `success:false`（文案固定，不含输入）。
- `POST /api/config` 省略 `instructor_model` 时保留现有行为：运行时回退默认模型、不主动改写 `.env` 中既有 `INSTRUCTOR_MODEL` 行；提供时更新文件与运行时。生产弹窗保存总会发送该字段，用户可感知行为不变。
- 新增 `DELETE /api/config/api-key`：无请求体，受 `FLUXCV_ADMIN_TOKEN` 与管理令牌保护（无令牌 503、缺失/错误令牌 401）、CORS 规则与配置路由一致；成功返回与 `GET /api/config` 同形的配置，重复调用幂等；Base URL 与模型名不变。
- `POST /api/test-connection` 无参调用（含 `apiClient.testConnection()` 与 `resume/page.tsx`）行为不变；传入 `api_key`/`base_url`/`model` 从“被忽略”变为“临时测试使用”（提案 BREAKING），字段名固定为 `api_key`、`base_url`、`model`，显式空串/非法值 422，省略或 `null` 回退服务器值；Key 为空串/仅空格回退已保存 Key。
- 配置接口 422 的错误体从 FastAPI 默认 `detail` 数组改为统一错误消息，属于为避免密钥回显的有意调整；同步记录到 `API.md` 与阶段 3 规格场景，其他路由错误格式不变。
- 前端类型与调用兼容：`ModelConfigRequest` 增加可选 `api_key`/`base_url` 且 `instructor_model` 保持可选，`ModelConfigResponse.config` 增加 `has_api_key`，新增清除 Key 的请求/响应类型与 `apiClient.clearApiKey()`；`testConnection(params?)` 无参不发请求体，传入时发 `api_key`/`base_url`/`model`，旧的无参调用不需要修改。
- 管理令牌与 CORS 行为不变：`/api/config`、`/api/test-connection`、`/api/config/api-key` 均受 `AdminTokenGate` 保护，未设置令牌 503、缺失/错误令牌 401；鉴权仍先于请求体解析。
- 旧页面与入口保留：模型配置弹窗仍在首页，`/resume` 等页面不改；旧接口不删除。

## Regression Scope

- 后端现有模型配置测试中明确旧的“忽略 Key/Base URL/请求体”假设需按提案更新；`test_characterization.py` 的 `test_test_connection_without_key_reports_error`、`test_get_config_does_not_expose_key`、`test_jd_analyze_without_llm_key_returns_empty_analysis`、`test_resume_generate_falls_back_when_llm_unavailable` 必须继续通过。
- 网关全部超时、重试、失败分类、用量记录、脱敏测试；`llm_service` 客户端缓存与 `max_retries=0`。未配置 Key 时保持各接口现有行为：`resume_selection` 的 LLM 调用返回 503 `LLM_NOT_CONFIGURED`，JD 分析/简历生成等继续按既有降级返回 200（提案中“业务接口仍返回 503”为概括，实际以这些特征测试为准）。
- 保存与测试两条路径的 Key 泄露回归：响应、错误详情、日志、用量记录中均不能出现测试 Key（含非 `sk-` 形态临时 Key）；保存/测试失败路径也要检查。
- 管理令牌对所有路由的自动发现保护测试、401 先于 422、CORS 响应头；新增 `DELETE /api/config/api-key` 的鉴权、幂等与 CORS 覆盖。
- 前端首页弹窗打开/编辑/保存/测试/清除、`resume/page.tsx` 无参连接测试、父组件配置同步；`npx tsc --noEmit` 现状不变，临时 tsconfig 语义检查（排除 `profile-panel-*`）对照基线 243 个已知错误、改动文件不新增；`npm run lint` 对照基线、改动文件无新增；`npm run build` 后还原 `frontend/dist`；`backend/data/` 与其他既有工作区文件不被本变更改动。
- 文档：`backend/API.md`、`backend/.env.example` 与实际契约一致。

## Rollback

- 代码按提交回退本次后端与前端改动即可恢复“服务器 `.env` 只读”的旧行为；`frontend/dist` 不在本次提交，无需回退产物。
- `.env` 是本地未入库配置，保存/清除没有自动备份，造成的值变化不随代码回退自动恢复；已清除的 Key 无法从文件找回，需由用户重新输入。重装旧代码后旧加载器能直接读取新格式文件（`FLUXCV_API_KEY=` 空值使 `has_api_key` 为 false，`INSTRUCTOR_MODEL` 等仍按既有格式），但 Base URL/模型已被新值覆盖，Key 需手工填回或由新代码再次保存。原子写入保证不会留下半截 `.env`，不存在其他数据迁移或数据库回退；`llm_usage.jsonl` 仅追加、无 Key/Base URL 字段，无需回退。
- 运行时改动在进程重启后自然回到磁盘 `.env` 的值；未重启前回退代码需同时重启后端。验证方式：在临时 `.env` 副本上执行保存与清除，并用 `app.config` 的加载逻辑读回确认旧代码可解析、原文件可用；生产/本地真实 `.env` 在开发测试中不做任何修改。

## Checkpoints

- **CP1（后端接口与安全边界）**：保存、清除、临时测试接口及 `.env`/运行时/缓存/脱敏完成，新增与既有后端测试全绿；验证 `cd backend && ./venv/Scripts/python -m pytest -q tests`，覆盖保存/测试两条路径响应、日志、用量不含 Key，失败时临时 `.env` 未变，临时文件权限/失败清理，模拟重启加载，测试夹具恢复 `settings`/`os.environ`/`ENV_PATH` 并重置客户端。确认后进入前端。
- **CP2（前端弹窗与接口联调）**：弹窗字段可编辑、Key 不回显、测试用草稿值、清除二次确认取消/确认分流、无参旧调用保持；验证 `npx tsc --noEmit`、临时 tsconfig 语义检查对照基线 243、`npm run lint`（对照基线）、`npm run build`，构建后还原 `frontend/dist`；以 `FLUXCV_ENV_FILE` 指向临时 `.env` 副本并将 `DATA_DIR` 指向临时数据副本，用浏览器走通保存→测试→清除（含取消与确认），确认不改真实 `backend/.env` 与 `backend/data/`。确认后进入集成与文档收尾。
- **CP3（集成与文档）**：`backend/API.md`、`backend/.env.example` 更新（含 `FLUXCV_ENV_FILE` 注释），全量后端测试、前端各项检查与临时环境端到端记录齐全，`git status` 确认无 `.env`、`backend/data/`、`frontend/dist` 误改；确认后进入阶段 5。

## Risks / Trade-offs

- 临时 Key 或保存请求被错误响应/日志回显 → 校验只在 Pydantic 请求模型完成，路由级 `APIRoute` 自定义 422 不返回输入、不走默认 422 输出，网关额外秘密脱敏，保存/测试失败文案固定、不记录异常原文或请求体；测试专门搜索保存与测试两条路径的响应/日志/用量/错误详情中的 Key。
- `.env` 注入或半写入 → 所有值在写盘前校验换行/控制字符与长度（Base URL 拒绝内嵌凭据），保留无关行；临时文件与 `.env` 同目录、复用现有权限或 POSIX 0600，写失败清理临时文件，`os.replace` 成功后才更新运行时；模拟写失败测试。
- 启动读取与写入路径分叉（原 `DATA_DIR.parent/.env`）→ 两处统一读取 `app.config.ENV_PATH`，默认 `backend/.env`，提供 `FLUXCV_ENV_FILE` 覆盖用于隔离测试与 QA；测试只 monkeypatch `ENV_PATH`，浏览器 QA 同时将 `DATA_DIR` 指向临时数据副本（连接测试会追加 `llm_usage.jsonl`），不读写真实 `.env` 与 `backend/data/`。
- 清除 Key 后 `os.environ` 残留旧值可能被后续重载读取 → 清除时同时清空/移除进程环境变量中的 `FLUXCV_API_KEY`，`.env` 写空值，测试覆盖清除后重新加载仍为未配置。
- 上游异常文本中可能出现 Base URL（网关既有日志行为）→ 本变更不承诺日志中移除 Base URL，验收只要求 Key 不出现；路由自身只记录固定文案/失败类型，用量记录无 Key/Base URL 字段。
- 清除 Key 后无法找回，且文件里只留空变量 → 仅独立接口 + 前端内联二次确认（取消不发请求）；文档和 UI 明确确认文案，回退需重新填写。
- 单进程内通过同步临界区保证配置更新不交错；多 worker 进程无法同步 `settings` 与 `.env` → 与现有单进程运行方式一致，作为已知限制不建议多 worker 运行时使用页面配置。
- 临时连接测试创建新客户端可能增加连接开销/资源 → 每次仅 `connection_test` 一次尝试、结束即关闭，不进入全局缓存。
- 省略 `instructor_model` 时 `.env` 不更新、运行时回退默认模型的既有不一致行为保留 → 不扩大本变更兼容性范围；生产弹窗总会发送该字段并经过测试，规格/文档注明直接 API 调用语义。
- 前端缺少自动化测试，清除确认和 Key 不回显可能回归 → 弹窗状态机按打开/编辑/迟到配置/关闭逐项实现并在 CP2/阶段 5 用临时环境浏览器走查记录证据；已知测试缺口写入验证记录。
- Base URL 由管理员通过受保护接口写入，存在指向任意 HTTP(S) 端点的能力 → 保持管理令牌保护与输入格式校验，不开放匿名配置；不接受 URL 内嵌凭据，避免在 `GET /api/config` 回显额外秘密。

## Open Questions

None
