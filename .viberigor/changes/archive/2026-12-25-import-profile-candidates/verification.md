# Verification

## 任务验证

| 任务 | 状态 | 证据 |
|---|---|---|
| 1.1 档案候选模型与纯函数清洗 | 已完成 | `test_resume_import_cleaning.py` 先红 5 项→实现 `clean_profile`/`norm` 与候选模型→18 passed |
| 1.2 prompt 增加档案候选输出 | 已完成 | 先红 `test_prompt_covers_profile_candidates`→改 `_SYSTEM` 与 JSON 样例→17 passed |
| 1.3 extract_experience 组装与响应兼容 | 已完成 | 先红 3 项（空响应兼容、档案候选只读、非法 profile 隔离）→`service.py` 组装 + `routes/resume_import.py` `response_model_exclude_unset=True`（保留既有点 `metric: None`）→导入三组 40 passed；全量 `pytest -q tests` → 1484 passed, 1 skipped |
| 1.4 API 文档同步 | 已完成 | `backend/API.md` 10.3 节补 `profile_candidates` 字段、范围、清洗与无候选不输出该键 |
| 2.1 类型与 API 客户端 | 已完成 | `types/index.ts` 增六类档案候选类型与 `ProfilePatch`；`api-client.ts` `updateProfile` 放宽参数；`tsc`/`lint` 0 错 |
| 2.2 纯函数合并与默认勾选逻辑 | 已完成 | 先红（模块不存在→正则/断言失败）→`import-profile-merge.ts` 实现 `norm`/`buildProfileSelection`/`countEffectiveItems`/`countPatchItems`/`mergeProfileSelection`→`node --experimental-strip-types import-profile-merge.test.ts` 6 passed；`tsc`/`lint` 0 错 |
| 2.3 hook 状态与 applyProfile | 已完成 | `use-resume-import.ts` 增独立 `profileSelection`/`profileBaselineFailed`/`profileApplying`/`profileApplyError`/`profileApplyMessage`/`applyProfile`/`retryLoadProfileBaseline`、`onProfileApplied`；`profile-errors.ts` 固定中文映射；`tsc`/`lint` 0 错 |
| 2.4 预览面板档案建议区块 | 已完成 | `resume-import-panel.tsx` 六类逐项复选框、已存在禁用标注、基线失败重试、独立「应用到档案」按钮与独立提示、`busy` 纳入 `profileApplying`；`page.tsx` 传 `onProfileApplied` 刷新档案；`tsc`/`lint`/`build` 0 错，`frontend/dist` 已还原 0 改动 |
| 3.1 隔离浏览器走查与最终回归 | 已完成 | 隔离后端 18000 + 无 AI 后端 18001 + stub LLM 19001 + Next dev 3100 + Playwright：`qa52.py` 27 checks passed（AC1–AC6：只读、八项默认勾选、无勾选禁用与 0 档案 POST、一次精确 `POST /api/profile/{uid}` 请求体、commit 与档案互不影响、无 AI 不显示档案建议/不触发抽取）；`qa78.py` 25 checks passed（AC7 422/403/500/网络异常固定中文错误、跨用户 403、AC8 两入口切换勾选保留、成功重置与成功提示可见、「重试保存」隔离）；两脚本均 0 pageerror/console warning/error。全量后端 `pytest -q tests` → 1484 passed, 1 skipped（996.05s）；前端 `tsc`/`lint`/`build` 0 错，`frontend/dist` 已还原 0 行改动 |

## 规格一致性

检查时间：2026-12-25　轮次：第 1 轮
改动范围：`81e1dd6..HEAD`（`24f9e6e`）加当前未提交工作树，共 20 个改动/新增文件（后端子模块 6 + 测试 2、前端 src 6、文档 4、规划 6；另有 3 个新前端纯函数模块）；独立子 agent 因模型配额不可用，改为主执行者按规格一致性检查逐条对照并复核全部改动文件。
检查方式：按规格一致性检查逐条对照

### 对照汇总

| 承诺来源 | 行数 | 符合 | 有问题 | 不适用 | 未核实 |
|---|---|---|---|---|---|
| 任务 | 8 | 8 | 0 | 0 | 0 |
| 需求（新增、修改） | 4 | 4 | 0 | 0 | 0 |
| 需求（删除） | 0 | — | 0 | 无删除 | 0 |
| 需求（改名） | 0 | — | 0 | 无改名 | 0 |
| 场景 | 13 | 13 | 0 | 0 | 0 |
| 设计决定 | 6（D1–D6） | 6 | 0 | 0 | 0 |
| 规格外行为 | — | — | 0 | — | — |

核对要点：
- 任务 1.1–3.1 全部 `[x]`，每项在「任务验证」有先红后绿或实测证据；`tasks.md` 1.3 仍写 `response_model_exclude_none=True` 属规划文字未随实现回写，实现与验证记录为 `response_model_exclude_unset=True`（建议级，不影响行为）。
- MODIFIED「经历抽取只读」：`prompts.py` 禁止编造 + 六类范围 + 不抽求职意向/默认场景/主修课程；`service.py:178-182` 仅组装 `profile_candidates`；`routes/resume_import.py:111` `response_model_exclude_unset=True` 使无候选时不含该键，`test_resume_import_extract.py:122` 精确断言保持。
- MODIFIED「抽取输入校验与输出清洗」：`cleaning.clean_profile` 独立宽松清洗，长度/数量上限与规格逐项一致；`test_invalid_profile_does_not_break_projects` 证明非法档案不影响经历。
- ADDED「档案字段候选」：六类范围与 `MUST NOT` 在 prompt、模型、前端类型与 UI 中均未出现求职意向/默认场景/主修课程（`courses` 仅出现在追加的教育条目显式空数组）。
- ADDED「档案建议预览与应用」：`buildProfileSelection` 默认勾选/已存在禁用、基线失败全不勾 + 「重试加载档案」、`mergeProfileSelection` 单值覆盖/未勾带原值/列表去重追加/现有条目原对象透传、`countEffectiveItems===0` 禁用、`applyProfile` 独立状态且不触碰经历状态、`profileApplyErrorMessage` 固定中文、无 AI 不渲染均一一对应。
- 规格外行为：未发现对外新增行为；`runExtract` 抽取成功后额外调用一次 `GET /api/profile` 取合并基线属设计 D4 明示行为，不写数据。

### CRITICAL

无

### WARNING

无

### SUGGESTION

- **S1** `tasks.md` 1.3 步骤文字仍写 `response_model_exclude_none=True`，与最终实现 `response_model_exclude_unset=True` 不一致
  - 位置：`.viberigor/changes/import-profile-candidates/tasks.md:17`
  - 归因：规划文档未随实现回写（阶段 4 已改代码，验证记录已注明）
  - 处理：不影响交付；归档前由主执行者一并修订为 `response_model_exclude_unset=True` 并注明原因。

### 未核实

无

### 结论

无 CRITICAL、无 WARNING；8 任务 / 4 需求 / 13 场景 / 6 设计决定全部符合；1 条 SUGGESTION 已直接修订。

## 审查

审查时间：2026-12-25　范围：`81e1dd6..工作树`（全部改动 + 新增文件）
方式：独立子 agent 因模型配额不可用未返回结果，由主执行者按 `vr-code-review` 分级标准完成只读审查（复核 `cleaning.py`、`import-profile-merge.ts`、`use-resume-import.ts`、`resume-import-panel.tsx`、`profile-errors.ts`、`service.py`、`routes/resume_import.py`、`models/resume_import.py`、`prompts.py`、`page.tsx`、`api-client.ts`、`types/index.ts` 及测试）。

| 级别 | 编号 | 位置 | 问题 | 处理 |
|---|---|---|---|---|
| CRITICAL | — | — | 无 | — |
| WARNING | — | — | 无 | — |
| SUGGESTION | R1 | `backend/app/modules/resume_import/cleaning.py:35-39` 与 `frontend/src/app/workspace/import-profile-merge.ts:21-41` | 归一键存在边缘口径差：后端 Python `re` 的 `\w` 含 `_` 且 `[\W_]+` 不删下划线，JS `isWordCodePoint` 只保留字母/数字、不保留下划线；CJK 扩展 A（U+3400–U+4DBF）与谚文/假名等后端保留、前端不保留。常见中文/英文/数字/全角/大小写场景一致（单测覆盖 NFKC、标点、空白、全角字母）。 | 不阻塞：两边各自内部一致，跨端只在「已存在」判定与追加去重上可能对含 `_` 或罕见字符条目出现保守差异（前端视为不存在→默认勾选，追加时按自身口径去重，后端不按归一键去重，不会静默覆盖）；记录为已知限制，后续若需要严格一致可统一去掉后端 `_`。 |
| SUGGESTION | R2 | `frontend/src/app/workspace/use-resume-import.ts:190-215` | 基线读取失败时 `loadProfileBaseline` 直接 `setProfileSelection(buildProfileSelection(candidates, null))`，若用户在旧基线已手动勾选后点「重试加载档案」仍失败，会重置为全不勾（勾选丢失）。 | 不阻塞：基线失败态下数据不可信，重置为全不勾符合「不得以空档案推断用户未填」；仅影响失败重试路径。 |
| SUGGESTION | R3 | `frontend/src/app/workspace/use-resume-import.ts:446-450` | `applyProfile` 重读基线后实际生效项为 0（例如另一标签页已写入同值）时显示「没有可应用的档案改动」并清空 `profileSelection`，未调 `POST`；与 AC3 无发请求一致，但提示文案未在规格中列出。 | 不阻塞：行为保守且不发请求，记录为规格外提示文案。 |

审查结论：无阻断问题，2 条已知限制/边缘行为已记录，可在归档 `knowledge.md` 中留档。

## 验收条件

| AC | 结论 | 证据 |
|---|---|---|
| AC1 抽取返回经历与档案候选、只读 | 通过 | `test_profile_candidates_readonly_and_cleaned`（抽取前后 `GET /api/profile` 完全一致、`profile_candidates` 内容断言）；`test_invalid_profile_does_not_break_projects`；`qa52.py` AC1（stub LLM 返回六类，页面显示「档案建议」且未发 `POST /api/profile`） |
| AC2 档案建议逐项勾选与默认规则 | 通过 | `import-profile-merge.test.ts` 6/6（空→勾、已填→不勾、命中已存在禁用/标「已存在」）；`qa52.py` 八项默认勾选断言（姓名已填不勾并标「已存在」，电话/邮箱/教育/技能/荣誉/证书/自我评价默认勾） |
| AC3 全不勾禁用且不发请求 | 通过 | `countEffectiveItems===0` 禁用按钮；`qa52.py` 取消全部勾选后按钮 `disabled`、`POST /api/profile` 计数 0、档案不变 |
| AC4 成功应用后单值覆盖、列表去重追加、原条目保留、页面反映 | 通过 | `import-profile-merge.test.ts` 载荷断言（`basic_info` 未勾子字段带原值、候选教育显式 `courses: []`/`ranking`、现有教育原对象透传、列表去重追加）；`qa52.py` 捕获一次精确 `POST /api/profile/{uid}` 请求体并核对 `GET /api/profile` 结果及档案区显示 |
| AC5 与「确认保存」互不影响 | 通过 | `qa52.py`：应用档案后 `POST /api/import/{uid}/commit` 请求体与结果符合预期、点库/快照不变；确认保存后档案不变；提交路由与档案路由互不调用 |
| AC6 无 AI 不显示档案建议、不触发抽取 | 通过 | `qa78.py` / `qa52.py` 无 AI 后端 18001：保存原文后无「档案建议」区块与「应用到档案」按钮、无 `extract-experience` 请求（hook 挂载为取 `default_scenario` 的 `GET /api/profile` 属既有行为，见 design AC6 口径） |
| AC7 失败中文错误、档案不变、跨用户 403、无效勾选不发请求 | 通过 | `profile-errors.ts` 固定中文映射；`qa78.py` 注入 422/403/500/网络异常均显示固定中文且档案不变、勾选保留；跨用户 403 探针（带 `user_id` 请求体）返回 `ACCESS_DENIED`；AC3 无勾选 0 请求 |
| AC8 规格 delta 合入、文档同步、全量 pytest、前端检查、浏览器走查 | 通过 | 阶段 6 已合入 `.viberigor/specs/resume-import/spec.md`（2 MODIFIED + 2 ADDED + Purpose）；`backend/API.md`、`README.md`、`项目说明文档.md` 已同步；`pytest -q tests` 1484 passed, 1 skipped；`tsc`/`lint`/`build` 0 错、`frontend/dist` 0 改动；`qa52.py` 27 checks + `qa78.py` 25 checks 全过 |

### 未覆盖范围

- 独立子 agent 规格一致性与代码审查因模型配额不可用未执行，由主执行者复核替代（结论见上）。
- 真实 LLM 供应商未测（stub 模拟 OpenAI 兼容响应）；`norm` 对下划线与罕见 CJK 扩展字符的跨端差异见 R1。
- 并发多标签页同时写档案无乐观锁（既有接口限制，见 design Risks）。

## 交付

- 交付范围：后端 6 文件 + 2 测试；前端 6 源码 + 3 新纯函数模块；文档 `backend/API.md`、`README.md`、`项目说明文档.md`；规划目录归档至 `.viberigor/changes/archive/2026-12-25-import-profile-candidates/`。
- 规格同步：`.viberigor/specs/resume-import/spec.md` 已合入 2 条 MODIFIED（经历抽取只读、抽取输入校验与输出清洗）与 2 条 ADDED（档案字段候选、档案建议预览与应用），Purpose 更新为包含档案候选抽取与确认回填。
- 提交：本地提交 `b078dd2`（实现与规格/文档同步）、`695f07f`（归档与基线更新）；未推送、未开 PR、未合并、未发布；提交信息检查 `tools/check-commit-msg.sh --range 81e1dd6..HEAD` 通过。
- 归档目标：`.viberigor/changes/archive/2026-12-25-import-profile-candidates/`（目录齐全，8 任务全部完成，正式规格已同步）。
