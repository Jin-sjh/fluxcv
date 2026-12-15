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
