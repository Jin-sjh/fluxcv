# 范围外问题

提交方式：手工
提交位置：GitHub Issues（SinanHammer/fluxcv）

## I-001 前端源码：`src/lib` 下的 api-client、storage、crypto 被根 `.gitignore` 忽略，仓库里缺失

- 状态：已修复（2026-12-12 任务 S3：从 `frontend/dist` 内联 source map 恢复三个文件并入库，`.gitignore` 加 `!frontend/src/lib/`；恢复出的是旧版本，见 I-009）
- 严重程度：高
- 发现于：2026-12-11，历史项目前置阶段，阶段 1 代码库扫描，提交 0416738
- 位置：`.gitignore:13`（`lib/`）；引用处 `frontend/src/hooks/useModelConfig.ts:4-5`、`frontend/src/app/onboarding/page.tsx:28-29` 等
- 现象：页面和 hook 导入 `@/lib/api-client`、`@/lib/storage`、`@/lib/crypto`，但 `frontend/src/lib/` 里只有 `utils.ts`；`git check-ignore -v frontend/src/lib/api-client.ts` 显示被 `.gitignore:13` 的 `lib/` 规则忽略，`git ls-files frontend/src/lib` 只有 `utils.ts`。
- 预期：前端全部源码进版本库，干净检出即可构建。`lib/` 规则来自 Python 模板，本意不是忽略前端源码。
- 复现：在干净检出上执行 `git ls-files frontend/src/lib`；构建失败一项未核实（本机未安装 node_modules，未运行 `npm run build`）。
- 影响：任何人从仓库检出都无法构建前端，本工作区也缺这三个文件；`git log --all --stat` 中没有任何提交涉及它们。可能仍在别的机器上，`frontend/dist` 的开发构建里也能找到它们编译后的源码文本；两处都没有时源码即丢失。
- 范围外的原因：前置阶段只扫描不改业务代码；恢复源码和修改 `.gitignore` 是单独的任务。

## I-002 后端匹配：语义打分的 prompt f-string 抛 ValueError，语义得分恒为 0

- 状态：已修复：prompt 中 JSON 示例的花括号转义（enhanced_matcher.py），有测试 tests/test_fixes_batch.py
- 严重程度：中
- 发现于：2026-12-11，历史项目前置阶段，阶段 1 代码库扫描，提交 0416738
- 位置：`backend/app/modules/resume_gen/enhanced_matcher.py:179`（`_calculate_semantic_score`）
- 现象：f-string 里的 `{"score": 0-100, ...}` 被当作带格式说明符的表达式，构造 prompt 时抛 `ValueError: Invalid format specifier`，被同函数的 `except` 吞掉后返回 `(0.0, [])`，LLM 从未被调用。
- 预期：prompt 里输出字面的 JSON 示例（花括号需写成 `{{ }}`），语义打分实际调用 LLM。
- 复现：用 Python 3.12 单独执行同样的 f-string，得到 `ValueError Invalid format specifier ' 0-100, "matches": [...]' for object of type 'str'`。整条接口链路未运行。
- 影响：`Matcher`（`use_semantic=True`）和 `ResumeGenerator` 经 `EnhancedMatcher` 筛选经历时，语义维度总是 0，经历排序只靠关键词，且只打印 `[WARN]` 不报错。
- 范围外的原因：前置阶段只扫描不改业务代码。

## I-003 后端安全：CORS 放开所有来源且允许凭证，未鉴权的 `POST /api/config` 可改写 `.env` 中的 API Key 和 Base URL

- 状态：已修复（api-access-control，feat/api-access-control）：受保护接口需要管理令牌（FLUXCV_ADMIN_TOKEN），未配置时 503；CORS 只允许 CORS_ORIGINS 中的来源，默认本地开发来源且不允许凭证；写配置接口不能修改密钥和地址（llm-management）
- 严重程度：高
- 发现于：2026-12-11，历史项目前置阶段，阶段 1 代码库扫描，提交 0416738
- 位置：`backend/app/main.py:43-44`；`backend/app/routes/config.py:138`、`:188`
- 现象：`CORSMiddleware` 写死 `allow_origins=["*"]`、`allow_credentials=True`，没有使用 `settings.CORS_ORIGINS`；`POST /api/config` 无任何鉴权，直接把请求里的 `api_key`、`base_url`、模型名写进 `backend/.env` 并修改进程内配置。
- 预期：CORS 按 `CORS_ORIGINS` 配置限制来源；修改服务端密钥和上游地址的接口需要鉴权或只在本地开发启用。
- 复现：未核实（未启动服务）；依据代码阅读。
- 影响：后端部署到可访问的地址后，任何人都能把 LLM 的 Base URL 改到自己的服务器（之后用户简历内容会发往该地址），或替换、清空 API Key。
- 范围外的原因：前置阶段只扫描不改业务代码。

## I-004 后端配置：`POST /api/config` 声称“立即生效”，但已缓存的 LLM 客户端不会重建

- 状态：已失效（2026-12-15 核实）：模型名每次调用时从 settings 读取，立即生效；缓存的客户端只保存密钥和地址，而 API 已不能修改这两项，不会出现陈旧客户端
- 严重程度：中
- 发现于：2026-12-11，历史项目前置阶段，阶段 1 代码库扫描，提交 0416738
- 位置：`backend/app/routes/config.py:138`；`backend/app/services/llm_service.py:398-457`
- 现象：`get_llm_client`、`get_async_openai_client`、`get_sync_openai_client` 首次调用后把客户端缓存在模块全局变量里；`update_model_config` 只改 `settings` 和环境变量，`reset_clients()` 在全仓库没有任何调用处。
- 预期：保存配置后新的 API Key 和 Base URL 对后续请求生效，与返回的“配置已保存，立即生效”一致。
- 复现：未核实（未启动服务）；依据代码阅读和 `grep -rn reset_clients backend/app`。
- 影响：用户在模型配置弹窗里改了 Key 或地址，若此前已有过 LLM 调用，直到重启后端前仍使用旧配置；模型名会生效（调用时读 `settings`），Key 和地址不会。
- 范围外的原因：前置阶段只扫描不改业务代码。

## I-005 前后端接口：前端调用的 `/api/profiles`、`/api/resume/export`、`/api/resume/export-pdf` 在后端不存在

- 状态：已失效（2026-12-18 执行段 27 核实）：`/api/profiles` 等接口已存在；旧 `/resume` 页面与 `/api/resume/export`、`/api/resume/export-pdf` 调用已随 legacy-cleanup 删除，`frontend/src` 中无残留引用，当前导出由 `GET /api/resumes/{user_id}/{resume_id}/export?format=markup|text` 提供
- 严重程度：中
- 发现于：2026-12-11，历史项目前置阶段，阶段 1 代码库扫描，提交 0416738
- 位置：前端调用见 `frontend/dist/static/chunks/app/page.js`（开发构建里的 api-client 源码，源文件缺失见 I-001）；页面 `frontend/src/app/resume/page.tsx:140`、`:574`、`:595`；后端路由 `backend/app/routes/`
- 现象：后端 `/api` 下没有列出全部档案、导出简历、导出 PDF 的路由。
- 预期：前端用到的接口后端都有实现，或前端不再调用。
- 复现：未核实（未运行）；依据 dist 中的接口路径与后端 `@router` 列表对比。
- 影响：简历页加载用户列表、导出简历和导出 PDF 时会得到 404。
- 范围外的原因：前置阶段只扫描不改业务代码。

## I-006 前端模型配置：API Key 可能以明文写入 localStorage，且被打印到控制台

- 状态：已修复（llm-management）：前端不再保存密钥，启动时删除旧版本留下的副本；`useModelConfig` 不输出配置到控制台（2026-12-15 核实）
- 严重程度：中
- 发现于：2026-12-11，历史项目前置阶段，阶段 1 代码库扫描，提交 0416738
- 位置：`frontend/src/hooks/useModelConfig.ts:168`（`updateConfig` 直接写入 `newConfig`）、`:54`、`:78`、`:89`（`console.log` 输出配置）
- 现象：`saveConfig` 会加密 `apiKey` 后再存，但 `updateConfig` 不经加密直接写入；加载时把存储内容和合并后的配置（含 `apiKey`）打印到控制台。
- 预期：与 `API_ENCRYPTION_DEPLOYMENT_FIX.md` 描述一致，Key 只以加密形式存储，不在日志中出现。
- 复现：未核实（前端无法构建，见 I-001）；依据代码阅读。`updateConfig` 是否在输入过程中被调用未核实。
- 影响：同一浏览器里的其他脚本或打开控制台的人可以拿到用户的 API Key。
- 范围外的原因：前置阶段只扫描不改业务代码。

## I-007 前端环境变量：api-client 读 `NEXT_PUBLIC_API_URL`，`.env.example` 只给出 `NEXT_PUBLIC_API_BASE_URL`

- 状态：已修复（api-access-control，feat/api-access-control）：统一为 `NEXT_PUBLIC_API_URL`，简历页连接测试改走 api-client；`.env.example` 与文档同步
- 严重程度：中
- 发现于：2026-12-11，历史项目前置阶段，阶段 1 代码库扫描，提交 0416738
- 位置：`frontend/.env.example:5`、`:9`；api-client 见 `frontend/dist/static/chunks/app/page.js`（`const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"`）；`frontend/src/app/resume/page.tsx:251` 用的是 `NEXT_PUBLIC_API_BASE_URL`
- 现象：大部分请求走 `NEXT_PUBLIC_API_URL`，未设置时回落到 `http://localhost:8000`；`.env.example` 说明“留空则同源相对路径”针对的是另一个变量名，只对测试连接一处生效。
- 预期：一个变量名，留空时按 `.env.example` 的说明使用同源相对路径。
- 复现：未核实（源码缺失见 I-001，依据 dist 开发构建中的源码）。
- 影响：按 `.env.example` 配置的同源部署中，除测试连接外的请求都会发往访问者本机的 `localhost:8000`。
- 范围外的原因：前置阶段只扫描不改业务代码。

## I-008 前端仓库页：链接到不存在的 `/jd-input` 页面

- 状态：已失效（2026-12-18 执行段 27 核实）：`frontend/src/app/warehouse` 页面与 `/jd-input` 路由已随 legacy-cleanup 删除，`frontend/src` 中无 `/jd-input` 引用；当前页面仅有 `/`、`/workspace`、`/workspace/resume`
- 严重程度：低
- 发现于：2026-12-11，历史项目前置阶段，阶段 1 代码库扫描，提交 0416738
- 位置：`frontend/src/app/warehouse/page.tsx:573`、`:597`
- 现象：“编辑 JD”和“新增 JD”链接指向 `/jd-input`，`frontend/src/app/` 下没有该路由。
- 预期：链接指向存在的页面，或 JD 录入改在 `/resume` 完成。
- 复现：未核实（前端无法构建）；依据 `ls frontend/src/app`。
- 影响：在仓库页点这两个链接会到 404。
- 范围外的原因：前置阶段只扫描不改业务代码。

## I-009 前端 `src/lib`：恢复出的 storage.ts、api-client.ts 比页面使用的版本旧，接口对不上

- 状态：已修复：storage.ts 改为再导出 @/types 的共享类型，函数全部 async、按页面用法合并保存；api-client 去掉旧 UserProfile；经历类型统一为后端 ProjectType 枚举并兼容旧中文标签；删除三份损坏的残留 profile-panel 文件后类型检查 0 错误，next lint 0 错误，build 通过，浏览器内各页无运行时报错
- 严重程度：高
- 发现于：2026-12-12，任务 S3（恢复 src/lib，L1），提交 e955033 加工作区改动
- 位置：`frontend/src/lib/storage.ts`、`frontend/src/lib/api-client.ts`；调用方 `frontend/src/app/chat/page.tsx`、`onboarding/page.tsx`、`resume/page.tsx`、`warehouse/page.tsx`、`frontend/src/components/user-selector.tsx`、`profile-panel.tsx`
- 现象：三个文件取自 `frontend/dist` 开发构建的 source map，各份副本一致，但比页面代码旧。页面读写的 `UserData.jd_list`、`optimization_session`、`match_result`、`generated_resume`、`resume_evaluation`、`jd_info`，用户摘要的 `user_id`、`has_data`、`exp_count`、`edu_count`，以及 16 处两参数调用，在恢复的 `storage.ts` 里都不存在（恢复的摘要字段是 `userId`、`experienceCount`）；`getAllProfiles` 的返回类型是 `{profiles}`，页面读 `.users`。排除三个残留文件后 `tsc` 语义错误 243 个（恢复前 75 个），其中 TS2339 88、TS18047 56、TS2554 16。
- 预期：`src/lib` 与页面是同一版本，类型检查只剩与此无关的错误。
- 复现：`cd frontend && npx tsc --noEmit -p <排除 profile-panel-old/backup/test 的临时 tsconfig>`。运行时表现未核实（未在浏览器中运行）。
- 影响：`npm run build` 因忽略类型错误能通过，但用户切换、仓库页、优化会话等读写本地用户数据的功能在运行时很可能取到 `undefined`。
- 范围外的原因：S3 只负责把现存源码入库；按页面用法重建接口是另一个任务。用户 2026-12-12 决定原样入库，PRD 重构会重做前端存储。

## I-010 后端存储：用户数据文件名直接由 URL 里的 user_id 拼成，未校验，可路径穿越

- 状态：已修复：旧存储路径入口先校验 user_id（database.py），非法 id 不触碰文件，有测试
- 严重程度：中
- 发现于：2026-12-12，变更 experience-point-library 阶段 2 设计评审，提交 424a7b9
- 位置：`backend/app/database.py` 的 `_save_user_data`、`Database.delete_user`（`user_{user_id}.json` 拼接）；调用方 `/api/profile/{user_id}`、`/api/experience/{user_id}`
- 现象：user_id 不做字符校验就拼进 `DATA_DIR` 下的文件名，含 `..` 或路径分隔符时可能读写或删除 `DATA_DIR` 外的 `.json` 文件（未实测）。
- 预期：user_id 只接受安全字符，不合法时返回 400。
- 复现：未实测；按代码推断。
- 影响：无登录的情况下，任何能访问后端的人都可能删除或覆盖服务器上的 json 文件。
- 范围外的原因：本变更只新增点库，不改旧接口；新代码已按设计做校验。

## I-011 后端档案：数据文件缺少 basic_info 或 skills 不是列表时，读取档案返回 500

- 状态：已修复（2026-12-18 执行段 27，任务 1.1）：`Database._load_all_data` 兼容非对象 `user_profile`/`basic_info`；`ProfileService.get_profile` 对 `name`/`phone`/`email` 非字符串或 null 按空字符串、`skills`/`honors` 非列表按空列表并忽略非字符串项、`education` 非列表按空列表。回归测试 `backend/tests/test_known_issue_fixes.py`（related 87 passed，全量 1253 passed/1 skipped）
- 严重程度：低
- 发现于：2026-12-14，变更 resume-structure 阶段 5 代码审查，提交 6bd7294
- 位置：`backend/app/modules/data_entry/profile_service.py` 的 `get_profile`（basic_info、skills、honors 的解析）
- 现象：文件里 `basic_info` 缺失、`name` 为 null，或 `skills` 不是列表时，构造 `UserProfile` 失败，`GET /api/profile/{user_id}` 和 `/api/resume-structure/{user_id}` 返回 500。
- 预期：旧字段也按空值容错，和本次新字段一样。
- 复现：审查子 agent 用临时 DATA_DIR 手写这样的文件后调用接口。
- 影响：只在文件被手改或外部写坏时出现；接口写入的数据不会这样。
- 范围外的原因：改动前就存在，属于旧字段的读取逻辑；本变更只给新字段加了容错。


## I-012 演示数据：`backend/data/user_demo_001.json` 里一条教育的 `degree` 是乱码

- 状态：已放弃（2026-12-14，变更 resume-markup 任务 2.2 核对：不是数据问题）
- 严重程度：低
- 发现于：2026-12-14，变更 resume-snapshot 任务 1.5 的 CP1 试跑，提交 46ff4b5
- 位置：`backend/data/user_demo_001.json`，北京大学那条教育的 `degree` 字段，值是 `˶ʿ`（应该是“硕士”一类的文字）
- 现象：用演示用户保存简历快照时，快照里的教育模块带着这个乱码；读取档案接口返回的也是同一个乱码。
- 预期：演示数据里的学位是可读的文字。
- 复现：`python -c "import json;print(json.load(open('backend/data/user_demo_001.json',encoding='utf-8'))['user_profile']['education'][0]['degree'])"`
- 影响：只影响演示数据的展示；代码对该字段只是原样读写，没有出错。
- 范围外的原因：数据文件本身的内容问题，不是本变更的代码造成的；本变更不改 `backend/data`。
- 放弃原因：用 `unicode_escape` 看原始值是 `\u7855\u58eb`（“硕士”），变更 4 的快照 JSON 文件里也是“硕士”；之前看到的乱码是 Windows 控制台输出的显示问题，不是文件内容。教训：看到乱码先查字节，别从控制台输出下结论。

## I-013 存储：用户 id 区分大小写，但文件名在 Windows/macOS 上不区分，"Alice" 和 "alice" 会共用同一个文件

- 状态：已修复（2026-12-18 执行段 27，任务 1.3）：文件名中的大写字母转义为 `%XX`（`Alice` → `%41lice`），全小写 id 路径不变；点库、简历、旧档案保存/删除与点库备份均使用编码后的文件名，大小写不同的用户互不读取、互不影响删除。回归测试 `backend/tests/test_known_issue_fixes.py`（related 189 passed，全量 1263 passed/1 skipped）。2026-12-28 执行段 66 `postgres-storage` 阶段 7 核实：存储迁移到 PostgreSQL 后，`user_profiles`/`point_libraries`/`resume_snapshots` 均以 `user_id text PRIMARY KEY` 精确区分大小写，`Alice` 与 `alice` 为不同主键行且互不读取/覆盖/影响删除，运行时不再生成旧数据文件；`_encoded_user_id` 保留用于点库备份名前缀编码。验证：`backend/tests/test_known_issue_fixes.py` 大小写隔离用例与 `backend/tests/test_postgres_storage.py` 随全量回归 `1665 passed, 1 skipped` 通过
- 严重程度：中（仅限大小写不敏感的文件系统）
- 发现于：2026-12-14，变更 resume-snapshot 阶段 5 独立代码审查，提交 6bfcb7b
- 位置：`backend/app/database.py` 的 `validate_user_id`、`_resumes_path`、`_point_library_path`，以及 `user_{id}.json`
- 现象：校验允许大小写字母，文件名是 `{user_id}.json`；在 Windows 上先用 `Alice` 保存，再用 `alice` 读取，会读到 Alice 的数据。审查者用 `Database.load_resumes("alice")` 复现。
- 预期：不同的用户 id 不会读到彼此的数据。
- 影响：用户档案、点库、简历快照三处都有同样的问题；本变更的"用户之间隔离"只在大小写敏感的文件系统上成立。
- 范围外的原因：改动前档案和点库就是这样；修法（把 id 统一成小写，或在文件里校验 user_id）会改变现有数据的路径，需要单独设计。

## I-014 校验：INVALID_USER_ID 的错误详情原样回显整个用户 id

- 状态：已修复（2026-12-18 执行段 27，任务 1.2）：`database.py` 定义 `USER_ID_MAX_CHARS = 64`，`validate_user_id` 的 `details.user_id` 截断到 64 个字符；回归测试 `backend/tests/test_known_issue_fixes.py` 断言常量、5000 字符请求与直接调用截断（related 71 passed，全量 1256 passed/1 skipped）
- 严重程度：低
- 发现于：2026-12-14，变更 resume-snapshot 阶段 5 独立代码审查
- 位置：`backend/app/database.py` 的 `validate_user_id`
- 现象：请求路径里放 5000 个字符的 user_id，400 响应约 5 KB，`details` 里带着整个 id。
- 预期：回显的 id 截断到合理长度（新代码里已用 `truncate_id` 截到 64）。
- 影响：响应体大小受请求长度限制，影响很小。
- 范围外的原因：该函数改动前就存在，所有接口共用，不属于本变更。

## I-015 前端：`src/lib/crypto.ts` 在模型配置改为服务端存储后已无引用

- 状态：已修复：frontend/src/lib/crypto.ts 已删除（无引用）
- 严重程度：低
- 发现于：2026-12-15，变更 llm-management 阶段 5 独立代码审查
- 位置：`frontend/src/lib/crypto.ts`
- 现象：`useModelConfig` 原来用它加密浏览器里的 API 密钥。现在密钥不再进入浏览器，该文件没有任何引用。
- 预期：删除该文件，或确认另有用途后保留。
- 影响：无运行时影响，只是死代码。
- 范围外的原因：删除前需要确认没有其他用途，且该变更已将前端改动控制在最小范围。

## I-016 前端校验错误：FastAPI 422 的 `detail` 数组被显示成 `[object Object]`

- 状态：已修复（2026-12-18 执行段 27，任务 2.1）：新增纯函数 `frontend/src/lib/api-error.ts` 解析 FastAPI 422 `detail` 数组（`msg` 去空白、`loc` 用 `.` 拼接成 `loc: msg`、多项 `；` 连接、空回退“请求参数不合法”），`toAPIError` 先归一非对象响应体再接入；Node 13 条断言、`tsc --noEmit`、`npm run lint`、`npm run build` 均通过（dist 已还原）
- 严重程度：低
- 发现于：2026-12-16，变更 core-workspace 阶段 5 独立代码审查
- 位置：`frontend/src/lib/api-client.ts:52-61` 的 `toAPIError`
- 现象：FastAPI 的请求校验失败返回 `{"detail":[{...}]}`；`toAPIError` 把 `body.detail` 数组传给 `new APIError(status, message)`，`Error` 构造把数组转成字符串 `[object Object]`。新工作区的 `errors.ts` 渲染 `error.message` 时显示 `[object Object]`，而不是可读的校验信息。经核实不会触发 React 渲染异常（`Error.message` 已被强制转为字符串）。
- 预期：从 `detail` 数组提取可读消息（如拼接 `loc` 与 `msg`），或至少回退为通用提示。
- 复现：向点库/快照接口发送不合法请求体（例如空 `line` 或空 `selection`）得到 422，前端展示的错误文本为 `[object Object]`。
- 影响：所有沿用 `toAPIError` 的前端页面都会受影响；正常路径下前端已做基础非空校验，工作区的验收流程不涉及 422 提示。
- 范围外的原因：`toAPIError` 是既有代码，不在本任务的改动行里；修复会改变所有页面的错误文案。本任务不修，留待单独处理。

## I-017 文档：`backend/API.md` 技术栈与数据模型段落仍描述旧实现

- 状态：已修复并推送 main（2026-12-16 执行段 20：`backend/API.md` 技术栈、数据模型、环境变量与启动命令已按当前实现重写）；GitHub Issue #23 已关闭
- 严重程度：低
- 发现于：2026-12-16，变更 legacy-cleanup 阶段 5 独立代码审查（S4）
- 位置：`backend/API.md:626-641`
- 现象：技术栈仍写 “OpenAI GPT-4o / GPT-4o-mini、Instructor、Supabase、Playwright”，数据模型仍列旧 “STAR 经历结构”，与当前统一 LLM 网关、JSON 文件存储、无 PDF 导出的实现不符。
- 预期：按当前实现更新技术栈与数据模型说明，或删除已不存在的段落。
- 影响：只影响文档准确性，不影响运行。
- 范围外的原因：改动前已过时，本变更只删除了旧接口章节与用途表，未重写技术栈；留待单独的文档更新。

## I-018 文档：`README.md` 与 `项目说明文档.md` 仍列已删除页面和接口

- 状态：已修复并推送 main（2026-12-16 执行段 20：`README.md` 与 `项目说明文档.md` 已按当前页面、能力、结构、接口与环境变量重写）；GitHub Issue #24 已关闭
- 严重程度：低
- 发现于：2026-12-16，变更 legacy-cleanup 阶段 5 独立代码审查（S5）
- 位置：`README.md:96-98`；`项目说明文档.md:227,273,278-282`
- 现象：仍描述 `/chat`、`/resume`、`/warehouse`、`jd-input`、`POST /resume/generate`、`/api/chat` 等已删除入口。
- 预期：改为当前 `/workspace` 与保留接口，或标注文档过时。
- 影响：误导读者，不影响运行。
- 范围外的原因：改动前已过时，超出删除面清理范围；留待单独的文档更新。

## I-019 前端：首页“优化导出/自然对话式交互”文案与当前能力不符

- 状态：已修复并推送 main（2026-12-16 执行段 20：`frontend/src/app/page.tsx` 首页文案已改为当前点库、选点、快照、AI 增强与 Markdown/纯文本导出能力）；GitHub Issue #25 已关闭
- 严重程度：低
- 发现于：2026-12-16，变更 legacy-cleanup 阶段 5 独立代码审查（S6）
- 位置：`frontend/src/app/page.tsx:225,428,432`
- 现象：首页仍写“自然对话式交互”“AI对话优化细节”“一键导出PDF/Word”，当前工作区只有 AI 增强、导入抽取、选点和缺口追问，导出仅 Markdown/txt/JSON。
- 预期：按当前能力改写首页文案。
- 影响：文案误导，不影响功能。
- 范围外的原因：`design.md` D4 明确本变更只把首页链接改到 `/workspace`、不改文案；文案更新留给单独变更。

## I-020 后端存储：旧档案 `user_` 前缀别名共用文件（`alice` 与 `user_alice`）

- 状态：已修复（2026-12-28 执行段 66 `postgres-storage` 阶段 7 核实）：旧文件存储辅助函数 `_legacy_user_path` 已随 `backend/app/database.py` 的 PostgreSQL 重写移除，档案改存 `user_profiles` 并以 `user_id text PRIMARY KEY` 精确区分，`alice` 与 `user_alice` 是不同主键行，不再共用、互相覆盖、读取或删除；`backend/tests/test_postgres_storage.py` 断言 `Database` 不再存在 `_legacy_user_path` 属性（原发现时的待修复记录为 2026-12-18 执行段 27 设计评审、用户确认不属当次 I-013 范围）。验证：`backend/tests/test_postgres_storage.py`、`backend/tests/test_known_issue_fixes.py` 随全量回归 `1665 passed, 1 skipped` 通过
- 严重程度：中
- 发现于：2026-12-18，变更 known-issue-fixes 阶段 2 独立工程评审
- 位置：`backend/app/database.py` 的 `_legacy_user_path`（已随执行段 66 移除）
- 现象：旧档案文件名保留 `user_` 前缀归一逻辑：`user_id` 以 `user_` 开头时落为 `{id}.json`，否则为 `user_{id}.json`，因此 `alice` 与 `user_alice` 都落到 `user_alice.json`（`Alice` 与 `user_Alice` 都落到 `user_%41lice.json`），会互相覆盖、读取或删除对方档案。
- 预期：不同用户 id 的档案文件互不共用（统一命名规则或校验前缀别名）。
- 影响：只在有用户同时使用带与不带 `user_` 前缀的 id 时出现；点库与简历快照没有前缀归一，不受影响。
- 复现：`Database.create_or_update_profile("alice", ...)` 与 `Database.create_or_update_profile("user_alice", ...)` 写同一文件。
- 范围外的原因：改动前就存在，与 I-013 的“仅大小写变体冲突”不同；本次只修复大小写冲突，前缀别名如何处理需单独评估对既有数据的兼容。

## I-021 文档：README「核心功能」仍列已删除的旧经历迁移

- 状态：已修复（2026-12-22 执行段 44 阶段 6 文档同步随规格同步提交入库，删除该短语；GitHub Issue 未提交——用户裁决暂缓）
- 严重程度：低
- 发现于：2026-12-22，执行段 44 任务 3.1 文档核对
- 位置：`README.md:9`（「支持标签归一与待归位、版本历史和回滚、旧经历迁移」）
- 现象：执行段 42 已移除旧档案迁移功能与旧经历链路，该句仍宣传「旧经历迁移」
- 预期：删除该短语，与 `.viberigor/specs/legacy-cleanup` 现状一致
- 影响：误导读者以为存在迁移入口；不影响运行。
- 范围外原因：属执行段 42 文档同步遗漏，与本任务（信息库整合面板）行为无关，不混入本任务提交

## I-022 前端：375px 窄屏下编辑器头部工具条（shrink-0）导致页面横向溢出约 48px

- 状态：待处理
- 严重程度：低
- 发现于：2026-12-22，执行段 44 任务 4.1 隔离走查 375px 检查
- 位置：`frontend/src/app/workspace/resume-editor.tsx` 头部按钮组 `div.flex.shrink-0.items-center.gap-2`（标题/修改/源码/导出按钮行）
- 现象：375px 视口下 `document.documentElement.scrollWidth - clientWidth = 48`，越界元素全部在编辑器主区，抽屉面板自身无溢出（`[role=dialog]` 内无越界元素、aside 不超视口）
- 预期：窄屏下按钮组可换行或横向滚动容器包裹
- 影响：窄屏用户主区可横向拖拽，轻微；不影响信息库面板操作
- 范围外原因：该文件本次任务零改动（git diff `14ca91c..HEAD` 未含），属历史遗留，与本任务「整合面板」无关


## I-023 工具：restore-db.sh 传入含反斜杠的路径（Windows 绝对路径）时误报 checksum mismatch

- 状态：暂缓（用户 2027-01-02 阶段 6 决定留到下一个任务的阶段 6 再决定提交/放弃）
- 严重程度：低
- 发现于：2027-01-01，执行段 72 任务 1.4 回退演练（	ools/restore-db.sh 恢复步骤）
- 位置：	ools/restore-db.sh checksum 校验段（sha256_hex 直接取 sha256sum <file> | awk '{print }'）
- 现象：DUMP 传 Windows 绝对路径（如 D:\Code\...\fluxcv-db-....dump）时，GNU sha256sum 因文件名含反斜杠在输出行首加 \ 转义前缀，实际算出的 hash 变成 \3aa0b7c5...，与 .sha256 文件里的 3aa0b7c5... 比较失败，脚本报 estore-db: checksum mismatch 并退出；改用相对路径（ackups/....dump）后校验通过、恢复成功
- 预期：校验逻辑剥离 GNU coreutils 的 \ 转义前缀（或改用 sha256sum -b/按 POSIX 路径传参），Windows 绝对路径与 POSIX 路径行为一致
- 影响：仅在 DUMP 路径含反斜杠（Windows 绝对路径）时误拒恢复，脚本安全侧失败（false negative 偏保守方向）；按文档用相对路径或 Git Bash POSIX 路径调用不受影响
- 范围外原因：属既有工具脚本的健壮性缺口，与本变更（point-expressions 回退脚本 + 演练）无关；演练已按相对路径调用完成闭环

## I-024 后端：resume-import 抽取预览的 match_point 仍只按点级 line 去重，与 D5 任一表达去重口径不一致

- 状态：暂缓（用户 2027-01-02 阶段 6 决定留到下一个任务的阶段 6 再决定提交/放弃）；严重程度：低
- 发现于：2027-01-02，执行段 72 阶段 5 规格一致性检查
- 位置：ackend/app/modules/resume_import/matching.py::match_point（L119-152，
orm(pt.line) 单键比对）
- 现象：D5 的去重扩展（任一表达 line_key 命中即同一现有点）只落在写入守卫 dd_import_points/dd_suggested_points（_point_line_keys）；抽取预览的 duplicate/possible_duplicate 标注仍只比对点级 line。新描述命中某点非默认表达时，预览标 
one（看起来会新建），但 commit 实际跳过（不新建）——预览标注与最终结果可能不一致
- 预期：match_point 的精确匹配分支同样按点的任一表达 line_key 比对，使预览标注与写入守卫口径一致
- 影响：仅预览提示层面；commit 兜底不产生重复点，无数据损坏；相似度匹配（possible_duplicate）分支不受影响
- 范围外原因：本变更 delta 未修改抽取/预览需求（tasks 2.5 只点名去重键写入守卫处），修复属 resume-import 预览体验的后续任务
