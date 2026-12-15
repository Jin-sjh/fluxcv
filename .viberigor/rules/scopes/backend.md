# 后端目录规则（`backend/`）

适用于 `backend/` 下的全部文件。依据：`backend/app/` 现有的导入关系、`app/config.py`、`app/database.py`、`backend/.env.example`；前置阶段的 `.viberigor/artifacts/project/architecture/architecture.md` 和 `context/baseline.md`。

## 分层

- `app/routes/`：HTTP 路由，只做参数接收、调用和响应组装。新路由挂到对应子包的 router，再由 `app/routes/__init__.py` 统一加 `/api` 前缀。
- `app/modules/<业务域>/`：业务逻辑（`data_entry`、`resume_gen`）。可以依赖 `models`、`database`、`services`、`utils`，不依赖 `routes`。
- `app/services/`：LLM 调用、缓存等基础服务，不依赖 `routes` 和 `modules`。
- `app/models/`：Pydantic 数据模型，是前后端数据结构的后端侧定义。
- 依赖方向保持 `routes → modules → services / models / database`，不新增反向导入。`routes/optimization.py` 绕过 `modules` 直接调 LLM、并自带一套模型，是现有例外，新代码不照抄这种写法。

## 数据与配置

- 开发期数据以 JSON 文件存在 `settings.DATA_DIR`（默认 `backend/data/`），读写经 `app/database.py`，不在业务代码里直接拼文件路径。
- `backend/data/` 下的用户数据文件会被提交进仓库：只放演示数据，不放真实用户信息。
- 配置经 `app/config.py` 的 `settings` 读取，新环境变量同时补进 `backend/.env.example`。LLM 相关变量用 `FLUXCV_` 前缀。
- 不提交 `.env` 和任何真实密钥。
- LLM 客户端经 `app/services/llm_service.py` 获取，不在业务代码里自行创建 `OpenAI` 客户端。

## 接口

- 改动 `/api` 下已有接口的路径、参数或响应结构，属于公共契约变更，同步核对 `frontend/src/types/`、api-client 和调用方。`backend/API.md` 已过时，以代码为准；改到的接口顺带更新该文件。
- 鉴权（管理令牌）：`/api` 默认需要管理令牌，只有 `app/security.py` 的 `PUBLIC_REQUESTS` 列出的 (方法, 路径) 可以不带令牌。鉴权必须在请求体解析之前完成：`AdminTokenGate` 是 ASGI 外层网关，默认拒绝，路由上的 `require_admin_token` 依赖只作为声明。不要只靠路由依赖做访问控制（依赖在请求体解析之后执行，畸形 JSON 会先得到 422）。新增开放接口时，同时更新 `PUBLIC_REQUESTS`、开放路由器和 `backend/API.md`；新增路由时，测试应覆盖无令牌、畸形请求体和不存在的路径三种情况。

## 测试

- 测试放在 `backend/tests/`，用 pytest + FastAPI `TestClient`，共用 `tests/conftest.py`：它把 `DATA_DIR` 指向临时目录并清空 LLM Key。新测试不得读写 `backend/data/`，不得调用真实 LLM，LLM 一律打桩（参考 `test_resume_generate_maps_llm_json`）。
- `tests/test_characterization.py` 固定的是现有行为。它失败时先判断行为变化是否有意：有意的在变更的 `proposal.md` 里写明后再改测试，无意的是回归。

## 验证

| 改了 | 跑 |
|---|---|
| `backend/` 下的代码 | `cd backend && ./venv/Scripts/python -m pytest -q tests`（PowerShell：`backend\venv\Scripts\python -m pytest -q tests`）。全部通过才算通过 |
| 依赖 | 先 `cd backend && ./venv/Scripts/python -m pip install -r requirements.txt pytest`，再跑上面的测试 |

`backend/venv` 是本地虚拟环境，每个克隆自己创建：`cd backend && python -m venv venv`，然后按上表安装依赖。
