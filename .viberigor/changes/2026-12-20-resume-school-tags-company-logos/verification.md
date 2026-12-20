# 验证记录

## 自动化检查

| 检查 | 命令 | 结果 |
|---|---|---|
| 后端新增与相关测试 | `venv\Scripts\python -m pytest -q tests/test_logo_upload.py tests/test_resume_source.py tests/test_admin_auth.py` | 通过 |
| 后端全量测试 | `venv\Scripts\python -m pytest -q tests` | `1296 passed, 1 skipped`（277.33s） |
| 前端 Lint | `npm run lint` | 0 错误 0 警告 |
| 前端类型检查 | `npx tsc --noEmit` | 退出码 0 |
| 前端静态构建 | `NEXT_PUBLIC_API_URL=http://localhost:8100 npm run build` | 成功；构建产物已还原（`frontend/dist` 仅剩 HEAD 跟踪的开发构建文件） |

## 浏览器实测（隔离副本）

环境：`DATA_DIR` 为 `%TEMP%\fluxcv-qa-20261220b\data` 副本，后端 8100（隔离令牌 `qa-token-20261220`、`CORS_ORIGINS` 含 3100），前端静态导出于 3100，种子路由写入 localStorage 打开演示简历 `c8e011a2-cafb-4b98-98b6-000b19b75730`。

| 项目 | 结果 | 证据 |
|---|---|---|
| 学校标签自动识别 | PASS | 预览显示 `南京大学 985 211 双一流 QS Top 200`、`东南大学 985 211 双一流 QS Top 500` |
| 表单标签覆盖与恢复 | PASS | 取消南京大学 `QS Top 200` 后预览移除该标签、源码出现 `@[tags](985、211、双一流)`；点「恢复自动识别」后字段移除、预览恢复四个标签 |
| 内置 Logo 弹窗选择 | PASS | 打开字节跳动条目「选择 Logo」，搜索「字节」点选「字节跳动」后弹窗关闭，预览 `<img>` 的 src 为 `http://localhost:3100/company-logos/bytedance.svg`（18×18） |
| 本地上传 Logo | PASS | 上传 QA 小图后弹窗关闭，表单预览与简历预览 `<img>` 的 src 均为 `http://localhost:8100/uploads/logos/<32hex>.png` |
| 控制台/网络 | 通过 | 后端日志：`POST /api/uploads/logos` 200、公开读取 `/uploads/logos/...` 200；无预览相关报错 |

## 清理

- 停止 8100 后端与 3100 静态服务。
- `frontend/dist` 已用 `git restore` 还原跟踪文件，本次构建产生的未跟踪静态导出文件已移出至 QA 临时目录（不污染仓库）。
- QA 数据副本与临时文件位于 `%TEMP%\fluxcv-qa-20261220b`，未写入仓库 `backend/data`。

## 规格同步

- `.viberigor/specs/resume-editor/spec.md`：新增「学校等级标签」「条目 Logo 选择与上传」两项 Requirement 与场景，更新源码语法与预览图标说明。
- `.viberigor/specs/resume-export/spec.md`：更新纯文本导出学校标签格式并新增场景。
- 已直接同步到正式规格（未另留存 delta 规格文件）。
