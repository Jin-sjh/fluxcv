---
modules: [database, profile_service, api-client, api-error, resume-snapshot, point-library, issues]
tags: [user-id, filename-encoding, case-insensitivity, legacy-data, error-formatting, fastapi-422, issue-cleanup]
problem_type: 缺陷修复
---

# 经验记录：遗留问题清单修复（I-011/I-013/I-014/I-016）

## 现象

`.viberigor/issues.md` 中 6 条“未修复”条目需要处理：I-005/I-008 所指旧页面和接口其实已在 legacy-cleanup 删除（清单过时）；I-011 旧档案文件缺少或写坏 `basic_info`/`skills`/`honors`/`education` 时读取档案与简历结构接口返回 500；I-013 在大小写不敏感文件系统上 `Alice` 与 `alice` 共用点库/简历/档案文件；I-014 `INVALID_USER_ID` 的 `details.user_id` 原样回显 5000 字符 id；I-016 前端 `toAPIError` 把 FastAPI 422 的 `detail` 数组塞进 `new Error`，界面显示 `[object Object]`。

## 根因

- 用户 id 允许大小写字母，但落盘文件名直接使用原始 id；Windows/macOS 文件系统不区分大小写，导致不同用户映射到同一文件。
- 旧档案读取假设 JSON 结构可信：`user_profile` 不是对象时 `.get` 抛 AttributeError（整个用户文件被跳过）；`basic_info` 非对象、`name/phone/email` 非字符串、`skills/honors/education` 非列表时构造 Pydantic 模型抛错返回 500。保存路径也假设 `existing_data["user_profile"]["user_id"]` 可写，读取容忍畸形文件后保存仍会 500。
- `details.user_id` 直接放请求原值，没有复用简历快照已有的 64 字符截断口径。
- 前端错误解析只处理字符串 `message`/`detail`，FastAPI 的 Pydantic 422 `detail` 是对象数组，`Error` 构造把数组转成 `[object Object]`。
- 问题清单的“已失效/已修复”没有随代码变化同步更新，I-005/I-008 的描述停留在旧页面存在时期。

## 失败的尝试

- 最初考虑把用户 id 统一转小写来避开大小写文件系统冲突：会改变对外 id 与既有全小写路径之外的行为，也会让 `Alice` 与 `alice` 变成同一用户；改为仅把大写字母转义为 `%XX`，全小写 id 路径保持不变。
- 编码方案第一版设计曾承诺“不会文件名冲突，包括 `user_` 前缀别名”，核对旧实现后收窄为保证仅大小写变体不冲突；`user_alice` 与 `alice` 的别名冲突是既有规则，记为 I-020 不扩范围。
- 阶段 5 审查曾要求迁移/兼容升级前已存在的大写旧文件：提案与设计阶段用户已确认“仓库与演示数据均为小写、无迁移”；最终不迁移，但采纳其派生风险，加载时校验文件名与编码结果一致，避免旧 `user_Alice.json` 与新 `user_%41lice.json` 并存时覆盖顺序不定。
- 隔离 HTTP QA 脚本首版把临时目录放进脚本自身所在目录并在启动时清空，导致脚本自删；另外把 `AliceQA` 的编码误写成 `%41liceQA`（只转义了 `A`，漏了 `Q` 和末尾 `A`）。两处均为脚本错误，修正后 QA 通过。

## 有效的方案

- **I-013**：`validate_user_id` 先校验（字母、数字、`_`、`-`，1–64）；`_encoded_user_id` 把 `A-Z` 逐字符转义为 `%XX`（`Alice` → `%41lice`）；原字符集无 `%`，编码不歧义；点库、简历、旧档案保存与删除、点库备份名均用编码后的 id（备份名用 `source.stem`）；`_load_all_data` 只加载文件名与 `_legacy_user_path(user_id).name` 一致的文件，跳过旧文件名。
- **I-011**：`_load_all_data` 把非对象 `user_profile`/`basic_info` 归一为 `{}`；`get_profile` 用 `_text_or_empty`、`_optional_text`、`_string_list` 并仅在 `education` 为列表时逐条解析；`_save_user_data` 读取已有文件时根非对象按 `{}`、`user_profile` 非对象重置为 `{}`。
- **I-014**：`database.USER_ID_MAX_CHARS = 64` 与 `resume_snapshot.models.ID_MAX_CHARS` 互锚，`details.user_id` 只回显 `str(user_id)[:64]`。
- **I-016**：新增无依赖纯函数 `frontend/src/lib/api-error.ts` 的 `formatAPIErrorMessage(body, statusText, status)`，优先级为 `message`（长度 >0，不 trim）→ 字符串 `detail` → `detail` 数组（丢弃非对象/无效 `msg`，`msg` 去空白，`loc` 字符串/数字用 `.` 拼前缀，空 `loc` 只输出 `msg`，多项 `；` 连接，无可用项为“请求参数不合法”）→ `statusText` → `HTTP <status>`；`toAPIError` 先把非对象响应体归一为 `{}` 后调用，保留 401/503 令牌事件。
- **测试**：后端新增 `backend/tests/test_known_issue_fixes.py`（先写失败测试再实现，使用临时 `DATA_DIR`）；前端无测试框架，用 `npx tsc` 单独编译 `api-error.ts` 到临时目录后由 Node 运行 13 条断言；另用隔离 `DATA_DIR`/`FLUXCV_ENV_FILE` 启动真实 uvicorn 进程做 HTTP QA。

## 验证证据

- 后端全量 `pytest -q tests`：1267 passed、1 skipped（137.55s 阶段 5 / 186.57s 阶段 7 基线复跑）；`test_known_issue_fixes.py` 25 passed。
- 前端：`npx tsc --noEmit` 退出 0、`npm run lint` 0 错误 0 警告、`npm run build` 通过；构建后 `git restore` + `git clean` 还原 `frontend/dist`。
- 纯函数 Node 断言 13 条通过；隔离 HTTP QA 输出 `S5 HTTP QA PASS: I-011 read/save malformed, I-014 truncate 64, I-013 Alice/alice isolation`。
- 规格同步：4 个能力落盘（3 合并、1 新建）并自检通过；PR #28 合并为 `fa81b4b`。

## 预防

- 任何用作文件名的外部标识都要先按字符集校验，再考虑大小写不敏感文件系统的碰撞；仅大小写变体冲突时优先保留全小写路径不变的转义方案，并在规格/发布说明写清旧混合大小写文件的影响。
- 用 `glob` 批量加载按 id 命名的文件时，必须用“标准文件名 == 实际文件名”校验，防止旧命名或重复文件按遍历顺序覆盖。
- 给旧 JSON 文件加读取容错时，同时检查对应的写路径是否会与畸形结构组合触发异常，并把“读取畸形文件后再写”的用例纳入测试。
- 错误消息格式化抽成无依赖纯函数，按优先级和每种 JSON 形状写表驱动用例；前端没有测试框架时用临时编译 + Node 断言覆盖，并在验证记录写明未做真实浏览器路径的原因。
- 交付前核实问题清单条目是否已失效；修复的 GitHub Issue 是否关闭、范围外问题是否提交属于外部写操作，必须在当次征得用户同意后执行。

## 项目级建议（待用户审核）

- GitHub Issues 与 `.viberigor/issues.md` 状态未联动：本次修复的 #13/#14/#15/#16/#19 已合并到 `main`，但 Issue 仍打开（I-020 也未提交）；建议在交付流程中增加“是否评论/关闭对应 Issue、是否提交新条目”的确认步骤。
- 前端仍无测试框架：I-016 的纯函数断言只能临时编译运行；建议单独立项评估引入最小前端测试框架，把 `api-error` 这类纯函数断言固化进仓库。
