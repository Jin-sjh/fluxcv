# 验证记录：prod-foundation

任务起点提交：`7b3d56e`（执行段 64 归档后）

## 任务验证

每项任务完成时追加一行。只有实际通过的检查写入；失败或未验证项在备注说明。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `git rm -r --cached frontend/dist`；`git check-ignore -v` 对 accounts/resumes/point_library/uploads/随机 user JSON/`frontend/dist`/日志/llm_usage.jsonl/deploy config `.env` 全部命中；`git ls-files backend/data` 保留演示数据 | 通过 | `git ls-files frontend/dist` 为空；`.env.example` 未被忽略 |
| 1.2 | `npm install`（next 16.5.3 / react 19.3.1 / eslint 9.39.5 / eslint-config-next 16.5.3 / postcss 8.5.23）；`npm audit fix`；`npx tsc --noEmit`；`npm run lint`；`npm run build`；`npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org` | 通过 | 审计 0 vulnerabilities；lint 0 error 0 warning；静态导出成功；关闭 eslint-config-next 16 新增的 3 条 React Compiler 规则（现有页面旧写法，注释说明），tailwind config 改 ESM import；移除 Next 16 不支持的 `next.config.mjs` `eslint` 键；Next 自动更新 tsconfig（jsx react-jsx、target ES2017、`.next/dev/types`）；本机无 Docker，容器内构建未验证。已知历史失败：`plain-text-to-source.test.ts` 引用已按授权清理的运行数据 `backend/data/resumes/user_1798036151206_c5n1pm.json`（不在 npm scripts/CI 中，与本变更无关） |
| 1.3 | `node --experimental-strip-types src/lib/api-base.test.ts`；`node --experimental-strip-types src/lib/api-error.test.ts`；未设置变量构建与 `.env.production.local` 显式空值构建产物检查 | 通过 | 5 + 3 tests passed；默认构建产物保留 `http://localhost:8000`；显式空值构建产物内联为 `let n=""`（同源相对路径，不再有 API 默认地址）；旧变量不读取 |
| 2.1 | `python -m pytest -q tests/test_rate_limit.py` | 通过 | 5 passed；`LoginLockoutLimiter` 与 `SlidingWindowLimiter` 可注入时钟、线程安全、reset/clear |
| 2.2 | `python -m pytest -q tests/test_rate_limit.py tests/test_auth_rate_limit.py tests/test_auth_api.py tests/test_accounts.py tests/test_demo_account.py` | 通过 | 59 passed；达到阈值的那次失败仍返回 401，下一次返回 429 `RATE_LIMITED` + `Retry-After`；成功登录重置；conftest 每测试清空限流器；日志不含凭据/用户名 |
| 2.3 | `python -m pytest -q tests/test_security_headers.py tests/test_session_gate.py tests/test_admin_auth.py`；全量 `python -m pytest -q tests` | 通过 | 51 passed；全量 1541 passed, 1 skipped；`SecurityHeadersMiddleware` 为最外层，覆盖 401/503/422/CORS 预检，HSTS 仅在 HTTPS/X-Forwarded-Proto=https；`__main__` reload 仅 `settings.DEBUG` |
