# Proposal

## Why

`.viberigor/issues.md` 中还有 6 条未关闭条目（I-005、I-008、I-011、I-013、I-014、I-016），其中既有已经随旧页面删除而失效的，也有仍会影响用户数据隔离、错误提示和容错的实际缺陷：

- **I-005、I-008 已失效**：旧页面 `frontend/src/app/resume/page.tsx`、`warehouse/page.tsx`（含 `/jd-input` 链接）已在 legacy-cleanup 中删除，`frontend/src` 已没有 `/api/resume/export`、`/api/resume/export-pdf` 或 `/jd-input` 的引用；当前导出由 `GET /api/resumes/{user_id}/{resume_id}/export?format=` 提供。问题清单仍写着“部分已修复/部分待修”，与现状不符。
- **I-011**：读取档案时，若数据文件缺少 `basic_info`、`name` 为 null，或 `skills`/`honors` 不是字符串列表，`ProfileService.get_profile` 构造 `UserProfile` 失败，`GET /api/profile/{user_id}` 与 `GET /api/resume-structure/{user_id}` 返回 500。现有容错只覆盖 resume-structure 新增字段，旧字段没有同样的容错。
- **I-013**：用户 id 允许字母大小写，文件名为 `{user_id}.json`；在 Windows/macOS 等大小写不敏感文件系统上，`Alice` 与 `alice` 会读写同一个点库、简历和档案文件，互相读到甚至删除对方的数据。
- **I-014**：`validate_user_id` 的 `INVALID_USER_ID` 错误详情原样回显整个用户 id，路径里放 5000 个字符会得到约 5 KB 的错误响应。
- **I-016**：FastAPI 422 的 `detail` 是数组，前端 `toAPIError` 把整个数组当作消息传给 `Error`，界面显示 `[object Object]` 而不是可读的校验信息。

## Classification

- **Type**: bugfix（问题清单遗留缺陷清理）
- **Level**: L3。C3：跨后端存储、档案服务、前端 api-client 与问题清单；R3：修改用户数据的落盘路径约定（仅大写用户 id），影响用户间数据隔离这一核心业务。

## What Changes

- **I-013 文件命名区分大小写**：在 `backend/app/database.py` 中把文件名里的用户 id 编码后再拼路径——仅将大写字母 `A-Z` 转义为 `%XX`（如 `Alice` → `%41lice`）。小写 id 的现有文件路径（`user_<id>.json`、`point_library/<id>.json`、`resumes/<id>.json`）完全不变；大写或混合大小写的 id 落到独立文件，在大小写不敏感的文件系统上也不与全小写 id 冲突。归档备份文件名同步使用编码后的 id。用户 id 的校验规则、JSON 文件内容和接口路径不变；不再读写对方的数据，删除也只删自己的文件。
- **I-011 读取档案旧字段容错**：`Database._load_all_data` 对 `basic_info` 缺失或不是对象的情况不再跳过整个用户文件；`ProfileService.get_profile` 把 `basic_info.name/phone/email` 的非字符串或 null 按空字符串处理，把 `skills`/`honors` 不是列表时按空列表处理，列表中的非字符串项忽略；`education` 仍沿用现有的整列表容错。依赖档案的接口不再因此返回 500。
- **I-014 错误详情截断**：`validate_user_id` 在 `INVALID_USER_ID` 的 `details.user_id` 中回显用户 id 时截断到 64 个字符（与简历快照、选择错误详情的口径一致）；错误码和 HTTP 状态码不变。
- **I-016 前端解析 422 校验消息**：`frontend/src/lib/api-client.ts` 的 `toAPIError` 在 `body.message` 和字符串 `detail` 之后，支持 FastAPI 的 `detail` 数组：逐项取 `msg`，有 `loc` 时拼成 `loc: msg`，多项用 `；` 连接；数组为空或没有可用消息时使用通用中文提示“请求参数不合法”。任何响应都不会再把对象或数组转成 `[object Object]` 显示。
- **问题清单更新**：I-005、I-008 改为已失效并写明依据；I-011、I-013、I-014、I-016 修复后改为已修复，写明改动与验证。
- **文档**：`backend/API.md` 的用户 id 规则处补充大小写不同视为不同用户、错误详情回显截断到 64 个字符的说明。

## Existing Behavior To Preserve

- 用户 id 校验规则不变：只允许字母、数字、`_`、`-`，长度 1–64；不合法返回 400 `INVALID_USER_ID` 且不读写任何文件。
- 全小写用户 id 的所有文件路径、JSON 结构和已有测试断言不变；`backend/data/` 演示数据可继续读取。
- `GET /api/profile/{user_id}` 对不存在的用户仍返回 200 和空档案；新增字段及其容错、只更新发来字段的保存语义、连带删除点库和简历的行为不变。
- 点库、简历快照、简历结构、简历导出的接口路径、请求与响应结构、错误码不变；其他错误详情措辞不变。
- 前端 `toAPIError` 继续优先使用 `body.message`，其次字符串 `detail`，再回退到 `statusText` 或 `HTTP <status>`；401 与 503 `ADMIN_TOKEN_NOT_CONFIGURED` 的令牌事件行为不变；`APIError` 的 `status`、`code`、`details` 字段不变。
- 不新增依赖；不提交 `.env` 或密钥；测试不读写真实 `backend/data/`。

## Acceptance Criteria

1. 数据文件缺少 `basic_info`、`basic_info` 为 null/非对象、`name`/`phone`/`email` 为 null 或非字符串、`skills`/`honors` 不是列表或含非字符串项时，`GET /api/profile/{user_id}` 返回 200 且不 500；这些值按空字符串、空列表处理（列表中的非字符串项忽略）；带合法场景调用 `GET /api/resume-structure/{user_id}?scenario=internship` 也返回 200。（对应 I-011）
2. 在大小写不敏感的文件系统上，用户 id 仅大小写不同（如 `Alice` 与 `alice`）时：点库、简历快照、档案分别存储、互不读取；删除其中一方不影响另一方；全小写 id 仍使用原文件名；大写 id 的备份文件名也不冲突。（对应 I-013）
3. `GET /api/points/{5000 个字符的 id}/projects` 等非法 id 请求返回 400 `INVALID_USER_ID`，`details.user_id` 长度不超过 64 个字符。（对应 I-014）
4. 前端收到 FastAPI 422 响应 `{"detail":[{"type":"...","loc":["body","content"],"msg":"Field required","input":...}]}` 时，抛出的 `APIError.message` 包含字段位置和 `msg`（如 `body.content: Field required`），不出现 `[object Object]`；多个校验错误用 `；` 连接；`detail` 数组为空或没有可用消息时回退为“请求参数不合法”；`body.message` 与字符串 `detail` 的优先级保持不变。（对应 I-016）
5. `issues.md` 中 I-005、I-008 标为已失效并写明依据；I-011、I-013、I-014、I-016 标为已修复并写明改动与验证。
6. 后端新增回归测试覆盖上述 1–3，`cd backend && ./venv/Scripts/python -m pytest -q tests` 全部通过；前端 `npx tsc --noEmit` 0 错误、`npm run lint` 0 错误 0 警告、`npm run build` 通过并还原 `frontend/dist`。
7. `backend/API.md` 中用户 id 规则与 `INVALID_USER_ID` 说明与实现一致；已有相关测试全部通过，没有新增失败。

## Decisions Confirmed

- **I-013 修法**：用户选择“文件名编码区分大小写（推荐）”——仅转义大写字母，全小写 id 的现有路径不变，大小写不同的用户在文件系统上落到不同文件，不新增错误码。

## Capabilities

### New Capabilities
- `frontend-api-errors`: 前端解析后端错误响应并生成可读错误消息（FastAPI 422 `detail` 数组提取）。

### Modified Capabilities
- `user-profile`: “读取档案”增加旧字段（basic_info、skills、honors）的容错；档案文件按编码后的用户 id 存取，大小写不同的用户互不读取、互不影响删除。
- `experience-point-library`: “用户标识校验”补充大小写不同的用户 id 视为不同用户、分别存储互不读取，以及 `INVALID_USER_ID` 的 `details.user_id` 截断到 64 个字符。
- `resume-snapshot`: “列表与读取 / 用户之间隔离”补充大小写不同的用户 id 也互相隔离。

## Impact

- **后端**：`backend/app/database.py`、`backend/app/modules/data_entry/profile_service.py`、`backend/API.md`、`backend/tests/`（新增与补充测试）。
- **前端**：`frontend/src/lib/api-client.ts`（可能新增一个只做消息格式化的纯函数模块便于验证）。
- **文档与记录**：`.viberigor/issues.md`、`.viberigor/specs/` 下上述能力正式规格、本需求目录与 `.viberigor/state/workflow-state.md`。
- **数据与契约**：仅大写/混合大小写用户 id 的落盘文件名变化（仓库与演示数据均为全小写，无迁移）；接口路径、状态码、JSON 结构不变；`INVALID_USER_ID` 的 `details.user_id` 变短（超长时截断）。
