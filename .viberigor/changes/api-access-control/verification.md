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
