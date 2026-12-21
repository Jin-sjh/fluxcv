# 验证记录：用户管理与登录体系

任务起点提交：`df48503`

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | Verify：`./venv/Scripts/python -c "from app.config import settings; print(settings.fluxcv_jwt_secret)"`（输出 None）＋`./venv/Scripts/python -c "import jwt, bcrypt"`（无错）；项目规则检查：`./venv/Scripts/python -m pytest -q tests` | 通过；全量 1296 passed, 1 skipped，与基线一致 | 实现前已见预期失败：`No module named 'bcrypt'`、`Settings` 无 `fluxcv_jwt_secret`。PyJWT 2.15.1 原已是 supabase 传递依赖，本次在 requirements.txt 显式声明（>=2.8.0）；新装 bcrypt 5.1.0。四个配置项的行为断言由 1.2/1.3/1.7 的测试承接；`.env.example` 管理令牌注释保持原文（运维面语义收窄的描述属 3.2 文档同步）。提交 `2e4201a` |
| 1.2 | `./venv/Scripts/python -m pytest -q tests/test_accounts.py`（20 passed）；项目规则检查：`./venv/Scripts/python -m pytest -q tests` | 通过；全量 1316 passed, 1 skipped（基线 1296 + 新增 20） | 实现前已见失败：`ImportError: cannot import name 'UsernameTaken'`。`exceptions.py` 增加 `UsernameTaken`(409)——tasks.md 1.2 Files 漏列该文件，服务契约需要类型化领域异常（沿 `PointLibraryException` 模式），1.4 再补其余三个异常。`find_account_by_user_id`、`record_session`/`remove_session` 是 1.3 会话服务必需的存储原语，一并实现并测试。首跑 7 个失败源于测试间 `accounts.json` 未隔离（conftest 的会话级 DATA_DIR），加 `_clean_accounts` 夹具修复（测试自身问题，非实现缺陷）。提交 `69e8935` |
| 1.3 | `./venv/Scripts/python -m pytest -q tests/test_token_service.py`（14 passed）；项目规则检查：`./venv/Scripts/python -m pytest -q tests` | 通过；全量 1330 passed, 1 skipped（1316 + 新增 14） | 实现前已见失败：collection 报 `AuthNotConfigured` 不存在。`tokens.py` 提供 `issue_token`/`verify_token`/`revoke_session`（payload 恰为 `{sub, ver, sid, exp}`；401 走模块内 `InvalidSession`，沿 security.py 的 `AdminTokenInvalid` 模式带 `log_level="warning"`）；`exceptions.py` 漏列增补 `AuthNotConfigured`(503)，`InvalidCredentials`/`AccessDenied` 仍留给 1.4。tasks.md 所列"改密服务函数"即 1.2 已交付的 `accounts.set_password`（password_version+1 并清空 active_sessions），未在 tokens.py 重复封装，旧密码校验与 400 语义由 1.4 路由组装。首跑 19 条 InsecureKeyLengthWarning 为测试密钥短于 32 字节，加长测试密钥后消除（实现无警告）。提交 `7e5c810` |
| 1.4 | `./venv/Scripts/python -m pytest -q tests/test_auth_api.py`（20 passed）；项目规则检查：`./venv/Scripts/python -m pytest -q tests` | 通过；全量 1350 passed, 1 skipped（1330 + 新增 20） | 实现前已见失败：auth 端点 404（18 failed）。新增 `models/auth.py`（纯 str 请求模型，格式校验留在账号服务）、`routes/auth.py`（register 201/login 公开、logout/change-password 挂自带 Bearer 会话依赖 `require_session`；演示账号停用时登录 401）、挂载进 `routes/__init__.py`；`exceptions.py` 补 `InvalidCredentials`(401，可传 status_code=400 供改密旧密码错)与 `AccessDenied`(403)。规划产物冲突裁决：spec.md 注册场景写「返回 200」而 tasks.md 写「201」，按执行卡 201 实现并同步修正 spec.md 场景文字。范围备注：tasks.md 1.7 Files 未列 `routes/auth.py`，但「is_demo 登录再查开关」属登录路由逻辑，已随 1.4 实现（含停用登录 401 用例），1.7 只补启动 ensure 测试；tasks.md 所列 exceptions 四项中 `UsernameTaken`/`AuthNotConfigured` 已在 1.2/1.3 提前补齐。登出后旧令牌 401 的业务接口全路径验证留待 1.5 网关测试（本任务经令牌服务直接断言）。提交待本轮 |

## 规格一致性

<`vr-spec-verify` 的汇总表、问题清单和结论。CRITICAL 写明如何修复；WARNING 写明已修复或留待用户确认的理由。检查不可用而改为手工检查时在这里注明。>

## 回归验证

失败项逐个对照测试基线，标明是新增还是历史遗留。

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | | | | |
| 单元 | | | | |
| 集成 | | | | |
| 兼容性回归 | | | | |
| 端到端 | | | | |
| 性能与安全 | | | | |
| 提交信息 | | | | |

没有运行的类别写明原因。

## 审查

| 意见 | 来源 | 处理 |
|---|---|---|

## QA

<实测的路径和结果。没有浏览器工具时写“未做真实浏览器验证”，并写明用什么代替。做了无障碍专项时，结果放在本节末尾的三级标题“### 无障碍”下。>

## 验收条件

对应 `proposal.md` 的验收条件，逐条给出证据。

| 验收条件 | 证据（测试名、命令输出或可观察结果） | 结论 |
|---|---|---|

## 未覆盖的范围

<没有验证到的行为、环境或数据，以及原因。>

## 交付

变更说明：<项目没有 CHANGELOG 时写在这里；有的话写“见 CHANGELOG”。>

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | | |
| PR | | |
| 合并 | | |
| 发布 | | |
| 发布后验证 | | |

本任务记下的范围外问题：<问题清单里的编号和当前状态；没有时写“无”。>
