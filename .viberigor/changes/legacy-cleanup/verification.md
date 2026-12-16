# 验证记录：legacy-cleanup

任务起点提交：de98522

## 任务验证

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | 先运行 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_legacy_cleanup.py` 确认 23 项失败；实现后运行 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_legacy_cleanup.py tests/test_characterization.py tests/test_fixes_batch.py tests/test_llm_call_sites.py tests/test_llm_config_routes.py` → 71 passed；`cd backend && ./venv/Scripts/python -m pytest -q tests` → 950 passed, 1 skipped | 通过 | 删除旧路由/模块/缓存/模型，`test_legacy_cleanup.py` 覆盖 20 个旧路径 404、路由表无旧路径、旧模块不可导入；迁移 4 个指定测试；因旧路由删除导致 `test_admin_auth.py` 路由数阈值与 `test_resume_snapshot.py` 旧路由存在断言失败，同步改为 47 条路由阈值（≥40）与断言旧 `/api/resume/` 不存在（Files 外必要文件，已有说明） |
| 1.2 | 先运行 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_purposes.py tests/test_legacy_cleanup.py` 确认 21 项失败；实现后运行 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_purposes.py tests/test_llm_gateway.py tests/test_legacy_cleanup.py` → 86 passed；`cd backend && ./venv/Scripts/python -m pytest -q tests` → 970 passed, 1 skipped | 通过 | `llm_purposes.py` 仅保留 5 个用途；用途表测试参数化断言 5 个退役用途抛 `UnknownPurposeError`；`test_legacy_cleanup.py` 覆盖退役用途经 `structured`/`text`/`text_sync` 均拒绝、不建客户端且无用量记录；`test_llm_gateway.py` 旧用途样本迁移到 `connection_test`（同步温度 0、超时上限 30、退避环境变量改用连接测试用途） |
| 1.3 | 删除 `backend/API.md` 旧第 1–5 节，将剩余 6–14 节重编号为 1–9（含 14.1–14.6→9.1–9.6），用途表删除 5 个退役用途，交叉引用“第 9 节”改为“第 4 节”；人工核对章节编号与交叉引用；运行 `grep -nE "/api/(chat|jd/analyze|match/|resume/(generate|evaluate|export))|/api/optimization|/api/gap/(identify|questions|fill)|jd_analysis|gap_star|semantic_match|resume_tailor|optimization" backend/API.md` 无结果；补充检查旧路径/旧模块名/`Agent A`/`Agent B` 无结果 | 通过 | `No test needed`（仅文档更新，删除面行为由 1.1–1.2 测试覆盖）；章节标题为 1–7 与 8–9（9.1–9.6），仅剩保留用途 5 行 |
| 2.1 | 全仓检索确认待删 UI 基础组件仅被旧页面/旧组件引用后，删除旧页面目录、4 个旧专用组件与 6 个 UI 基础组件，首页 5 处链接改为 `/workspace`；运行 `cd frontend && npx tsc --noEmit` 与 `cd frontend && npm run lint` 均通过；检索 `frontend/src` 无 `/chat`、`/onboarding`、`/resume`、`/warehouse`、`/jd-input` 链接或 `router.push` 目标；清理 Lint 生成的 `frontend/dist` 缓存并核对 `git status --short -- frontend/dist` 为空 | 通过 | Files 外必要修改：`frontend/tsconfig.json` 在 `exclude` 增加 `.next`、`dist`（删除旧页面后已入库的 `frontend/dist/types/app/onboarding/page.ts` 与旧 `.next/types` 会让 `tsc` 报缺失模块）；首页保留原内容、按钮文案与 `ModelConfigModal`，工作区“返回首页”链接未改 |
| 2.2 | 精简 `api-client.ts` 删除旧方法及 `requestBlob`，保留健康检查、配置、`structureExperience`、点库、选点、新 `/api/gap-fill/*`、标签迁移、快照与 `exportResumeSnapshot`；重写 `storage.ts` 仅保留当前用户读写（`fluxcv_current_user` 与 `hasStorage`）；精简 `types/index.ts` 删除旧档案/聊天/JD/匹配/旧简历/优化类型并删除无引用 `types/api.ts`、`types/models.ts`；`experience-type.ts` 改引用 `ProjectType`；检索源码无旧 `apiClient` 方法、旧接口路径与旧类型垫片引用；运行 `npx tsc --noEmit`、`npm run lint`、`npm run build`（路由仅 `/`、`/_not-found`、`/workspace`），随后 `git restore --source=HEAD --worktree -- frontend/dist && git clean -fd -- frontend/dist`，`git status --short -- frontend/dist` 为空 | 通过 | 类型检查、Lint 与构建均通过；`storage.ts` 仅保留 `getCurrentUserId`/`setCurrentUserId`，不迁移或删除已有 localStorage 数据；`experience-type.ts` 的 `ExperienceType`、`EXPERIENCE_TYPE_OPTIONS`、`normalizeExperienceType` 导出与行为保持不变 |
| 3.1 | 使用临时 `FLUXCV_ENV_FILE`、临时 `DATA_DIR` 副本与本地 OpenAI 兼容桩（127.0.0.1:9100）启动隔离后端；前端以当前源码执行 `cd frontend && npm run build` 生成静态导出并由本地静态服务器托管于 localhost:3000（缺失路径回退 `404.html` 并返回 404）。用 Playwright 驱动本机 Chrome 运行 QA 脚本，57 项检查全部通过（`CHECKS_OK True`）：管理令牌门禁、首页与模型配置弹窗、旧链接/旧字符串审计、5 个旧 URL 404、无 Key 核心流程（录入/选点/无 JD 快照/Markdown 与 txt 导出）、配置 Key 后免刷新显示 AI 并执行 JD 匹配选点与带入、缺口追问补点、导入抽取、AI 草稿审阅、清除 Key 后 AI 隐藏；收尾清除密钥、停止临时服务并删除临时目录；运行 `git status --short -- backend/.env backend/.env.local backend/data frontend/dist` 无输出 | 通过 | 详见“QA”节；home/no-key/with-key/cleanup 阶段均 0 console error、0 pageerror、0 API 失败；仅首次无令牌 `GET /api/config` 401 与旧 URL 导航 5 次 404 为预期；with-key 阶段桩收到 6 次带鉴权的 `chat/completions` 调用；下载 `2026-12-16 #1.md`（88 字节）与 `2026-12-16 #1.txt`（41 字节）均包含所录点；`frontend/dist` 已还原清理无改动 |

## 规格一致性

待阶段 5 填写。

## 回归验证

待阶段 5 填写。

## 审查

待阶段 5 填写。

## QA

### 阶段 4 任务 3.1 临时环境浏览器 QA

环境：临时 `FLUXCV_ENV_FILE`（初始空 Key、Base URL 指向本地桩 `http://127.0.0.1:9100/v1`、管理员令牌独立）、临时 `DATA_DIR` 副本、本地 OpenAI 兼容桩与隔离后端 `127.0.0.1:8000`；前端由当前源码 `npm run build` 静态导出（路由仅 `/`、`/_not-found`、`/workspace`）并由本地静态服务器托管 `localhost:3000`（未知路径返回 404 状态与 `404.html`）；未读写真实 `backend/.env`、`backend/data/`。

操作与可见结果：
- 管理令牌：首次打开 `/` 弹出“请输入管理令牌”，保存令牌后刷新，`GET /api/config` 由预期 401 变为 200。
- 首页与模型配置：`/` 显示“千面千变/信息录入”，5 个链接指向 `/workspace`，0 个指向 `/chat`、`/onboarding`、`/resume`、`/warehouse`、`/jd-input`，页面文本无旧路径；打开“模型配置”弹窗显示“服务器未配置”，Base URL 为 `http://127.0.0.1:9100/v1`，默认/教练模型为 `qa-default`/`qa-instructor`，API 密钥输入为空。
- 旧 URL：访问 `/chat`、`/onboarding`、`/resume`、`/warehouse`、`/jd-input` 均返回 HTTP 404 且页面显示 404；控制台 5 条资源 404 为预期。
- 无 Key 分支：点击“信息录入”无整页刷新进入 `/workspace`，“返回首页”链接为 `/` 且点击回到 `/`；不显示“AI 增强”；完成创建项目“QA核心项目”、提交点“负责用户行为数据分析，产出周报并推动转化率提升 8%”、手动选点 1 个、创建无 JD 快照（显示“无 JD / 岗位”）、导出 Markdown 与纯文本（下载 `2026-12-16 #1.md` 88 字节、`2026-12-16 #1.txt` 41 字节，均含该点文本）。
- 有 Key 分支：在模型配置弹窗填入测试 Key 并保存，弹窗关闭后临时 env 写入 Key；点击“信息录入”无整页刷新进入工作区并立即可见“AI 增强”及 JD 匹配选点、缺口追问补点、导入抽取、AI 草稿审阅四个入口。执行 JD 匹配（选择“校招”）显示“匹配结果”、JD 要求、推荐项目与点“QA核心项目”，点击“带入选点”提示“已带入 1 个点”并切到 `tab=select`；执行缺口追问补点（选项目、填要求“具备后端性能优化经验”、获取追问、提交回答）显示追问问题、“已生成建议点（可在 AI 草稿审阅中确认）”及建议点；执行导入抽取显示“抽取预览/点草稿（2）/项目 QA导入项目”，保存提示“已保存 2 条草稿点，可在 AI 草稿审阅中确认。”；打开 AI 草稿审阅可见导入草稿点与建议点；页面 DOM 始终不含测试 Key。
- 清除 Key：首页模型配置弹窗显示“服务器已配置”，点击“清除 API 密钥”并“确认清除”后恢复“服务器未配置”，临时 env 的 `FLUXCV_API_KEY` 为空；再次进入 `/workspace` 时“AI 增强”重新隐藏。

网络请求摘要：
- gate：`GET /api/config` 401 x1（无令牌门禁预期）。
- home：`GET /api/config` 200 x1。
- no-key：`GET /api/config` 200 x2；点库/项目/快照读取 200；`POST /api/points/user_qa_cleanup/projects` 200、`POST /api/points/user_qa_cleanup` 200、`POST /api/resumes/user_qa_cleanup` 201、两次导出 `GET .../export?format=markup|text` 200。
- with-key：`POST /api/config` 200；`POST /api/resume-selection/user_qa_cleanup` 200；`POST /api/gap-fill/user_qa_cleanup/questions` 200、`POST /api/gap-fill/user_qa_cleanup/answer` 200；`POST /api/experience/structure` 200；项目/点写入 200；其余读取与配置探测 200。桩日志记录 6 次 `POST /v1/chat/completions`（均带 Authorization、模型 `qa-instructor`，对应 JD 要求拆解、两层选点、缺口追问、缺口回答、导入抽取）。
- cleanup：`DELETE /api/config/api-key` 200，其余读取 200。
- 各核心阶段（home、no-key、with-key、cleanup）控制台错误 0、警告 0、页面异常 0、失败请求 0；仅 gate 的 2 条 401 控制台报错与 old-urls 的 5 条 404 控制台报错为预期。

受保护路径核对：QA 后停止临时后端、桩与静态服务并删除临时目录；`git status --short -- backend/.env backend/.env.local backend/data frontend/dist` 无输出，`frontend/dist` 已执行 `git restore --source=HEAD --worktree -- frontend/dist && git clean -fd -- frontend/dist` 还原清理。

## 验收条件

待阶段 5 填写。

## 未覆盖的范围

待阶段 5 填写。

## 交付

待阶段 6 填写。
