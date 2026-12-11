# 后端目录规则（`backend/`）

适用于 `backend/` 下的全部文件。依据：`backend/app/` 现有的导入关系、`app/config.py`、`app/database.py`、`backend/.env.example`。

## 分层

- `app/routes/`：HTTP 路由，只做参数接收、调用和响应组装。新路由挂到对应子包的 router，再由 `app/routes/__init__.py` 统一加 `/api` 前缀。
- `app/modules/<业务域>/`：业务逻辑（`data_entry`、`resume_gen`）。可以依赖 `models`、`database`、`services`、`utils`，不依赖 `routes`。
- `app/services/`：LLM 调用、缓存等基础服务，不依赖 `routes` 和 `modules`。
- `app/models/`：Pydantic 数据模型，是前后端数据结构的后端侧定义。
- 依赖方向保持 `routes → modules → services / models / database`，不新增反向导入。

## 数据与配置

- 开发期数据以 JSON 文件存在 `settings.DATA_DIR`（默认 `backend/data/`），读写经 `app/database.py`，不在业务代码里直接拼文件路径。
- `backend/data/` 下的用户数据文件会被提交进仓库：只放演示数据，不放真实用户信息。
- 配置经 `app/config.py` 的 `settings` 读取，新环境变量同时补进 `backend/.env.example`。LLM 相关变量用 `FLUXCV_` 前缀。
- 不提交 `.env` 和任何真实密钥。

## 接口

- 改动 `/api` 下已有接口的路径、参数或响应结构，属于公共契约变更，同步核对 `frontend/src/types/` 和调用方，并更新 `backend/API.md`。

## 验证

后端暂无测试和 Lint 配置，验证命令待前置阶段的测试基线确定。在此之前，改动后至少启动服务（`cd backend && python -m app.main`）并用实际请求走一遍受影响的接口，在小结里写明做了什么。
