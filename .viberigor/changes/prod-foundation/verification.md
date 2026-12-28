# 验证记录：prod-foundation

任务起点提交：`7b3d56e`（执行段 64 归档后）

## 任务验证

每项任务完成时追加一行。只有实际通过的检查写入；失败或未验证项在备注说明。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `git rm -r --cached frontend/dist`；`git check-ignore -v` 对 accounts/resumes/point_library/uploads/随机 user JSON/`frontend/dist`/日志/llm_usage.jsonl/deploy config `.env` 全部命中；`git ls-files backend/data` 保留演示数据 | 通过 | `git ls-files frontend/dist` 为空；`.env.example` 未被忽略 |
| 2.1 | `python -m pytest -q tests/test_rate_limit.py` | 通过 | 5 passed；`LoginLockoutLimiter` 与 `SlidingWindowLimiter` 可注入时钟、线程安全、reset/clear |
| 2.2 | `python -m pytest -q tests/test_rate_limit.py tests/test_auth_rate_limit.py tests/test_auth_api.py tests/test_accounts.py tests/test_demo_account.py` | 通过 | 59 passed；达到阈值的那次失败仍返回 401，下一次返回 429 `RATE_LIMITED` + `Retry-After`；成功登录重置；conftest 每测试清空限流器；日志不含凭据/用户名 |
| 2.3 | `python -m pytest -q tests/test_security_headers.py tests/test_session_gate.py tests/test_admin_auth.py`；全量 `python -m pytest -q tests` | 通过 | 51 passed；全量 1541 passed, 1 skipped；`SecurityHeadersMiddleware` 为最外层，覆盖 401/503/422/CORS 预检，HSTS 仅在 HTTPS/X-Forwarded-Proto=https；`__main__` reload 仅 `settings.DEBUG` |
