# Tasks

## 1. 后端：档案候选抽取（CP1）

- [x] 1.1 档案候选模型与纯函数清洗
  - Files: `backend/app/models/resume_import.py`, `backend/app/modules/resume_import/cleaning.py`, `backend/tests/test_resume_import_cleaning.py`
  - Steps: 先写失败测试覆盖 `clean_profile`（单值长度、列表去重、教育/证书唯一归一键、全空丢弃、非法项不影响经历清洗）；再实现 `ImportProfileCandidates`/`ImportEducationCandidate`/`ImportCertificateCandidate` 与 `clean_profile`，`LLMResumeImport` 加 `profile: Any = Field(default_factory=dict)`，`ImportExtraction` 加 `profile_candidates: Optional[ImportProfileCandidates] = None`；清洗与比对统一使用 `matching.norm` 的归一键（注意 `cleaning.py` 不循环依赖 `matching.py`，`matching.py` 已 import `cleaning.py`，故归一函数放 `cleaning.py` 供两侧共用或由 `service.py` 统一调用）
  - Verify: `pytest -q tests/test_resume_import_cleaning.py` 全部通过；既有 `clean_projects` 测试不变

- [x] 1.2 prompt 增加档案候选输出
  - Files: `backend/app/modules/resume_import/prompts.py`, `backend/tests/test_resume_import_extract.py`
  - Steps: 先写失败测试断言 system 提示含六类档案字段、禁止编造、不抽求职意向/默认场景/主修课程、输出 JSON 含 `profile`；再改 `_SYSTEM` 与输出格式样例
  - Verify: `pytest -q tests/test_resume_import_extract.py` 通过；伪造边界标记测试仍通过

- [x] 1.3 `extract_experience` 组装档案候选与响应兼容
  - Files: `backend/app/modules/resume_import/service.py`, `backend/app/routes/resume_import.py`, `backend/tests/test_resume_import_extract.py`, `backend/tests/test_resume_import_flow.py`
  - Steps: 先写失败测试：①含档案文本抽取返回 `profile_candidates` 且抽取前后 `GET /api/profile` 完全一致；②空档案候选响应体不含 `profile_candidates` 键（`test_resume_import_extract.py:122` 精确断言保持不改）；③模型 `profile` 非法结构不影响经历候选；再在 `extract_experience` 调 `cleaning.clean_profile(draft.profile)` 组装返回，路由加 `response_model_exclude_unset=True`（曾用 `exclude_none=True` 误删既有点候选 `metric: None` 致 `KeyError: 'metric'`，已改为 `exclude_unset` 并仅在清洗出档案候选时赋值）
  - Verify: `pytest -q tests/test_resume_import_extract.py tests/test_resume_import_flow.py` 通过；全量 `pytest -q tests` 通过（含全部既有用例）

- [x] 1.4 API 文档同步（CP1 收尾）
  - Files: `backend/API.md`
  - Steps: 第 748 行 `POST /api/import/{user_id}/extract-experience` 节补 `profile_candidates` 响应字段、六类范围、无候选时不输出该键与只读语义
  - Verify: 人工核对 diff；CP1 暂停确认响应样例

## 2. 前端：档案建议预览与应用（CP2）

- [x] 2.1 类型与 API 客户端
  - Files: `frontend/src/types/index.ts`, `frontend/src/lib/api-client.ts`
  - Steps: 新增 `ImportProfileCandidates`/`ImportEducationCandidate`/`ImportCertificateCandidate` 与 `ImportExtraction.profile_candidates?`；新增 `ProfilePatch` 并让 `apiClient.updateProfile` 接受 `ProfilePatch | UserProfileUpdate`
  - Verify: `npx tsc --noEmit` 退出码 0、`npm run lint` 0 错误

- [x] 2.2 纯函数合并与默认勾选逻辑（先测后写）
  - Files: `frontend/src/app/workspace/import-profile-merge.ts`, `frontend/src/app/workspace/import-profile-merge.test.ts`
  - Steps: 先写失败断言覆盖：①唯一归一键与 `matching.norm` 一致（NFKC + 去标点 + casefold）；②默认勾选（空→勾、已填→不勾、命中已存在禁用）；③`basic_info` 未勾子字段回填；④列表去重追加且现有条目原对象透传；⑤候选教育显式 `courses: []` 与 `ranking`；⑥有效项计数 N=0；再实现纯函数
  - Verify: `node --experimental-strip-types frontend/src/app/workspace/import-profile-merge.test.ts` 全部通过；`npx tsc --noEmit` 0 错误

- [x] 2.3 hook 状态与 `applyProfile`
  - Files: `frontend/src/app/workspace/use-resume-import.ts`, `frontend/src/app/workspace/ai-errors.ts`（如复用映射）
  - Steps: 新增 `profileRows`/`profileApplying`/`profileApplyError`/`profileApplyMessage`/`applyProfile`/`retryLoadProfileBaseline`；`runExtract` 成功后取档案基线（失败则全不勾+错误+重试按钮）；`applyProfile` 重读当前档案构造 `ProfilePatch`，调 `apiClient.updateProfile`，成功后刷新并调 `onProfileApplied`，失败固定中文映射；严禁触碰 `error`/`message`/`commitFailed`/`savedSnapshot`/`extraction`/`projectRows`/`text`/`title`
  - Verify: `npx tsc --noEmit`、`npm run lint` 0 错误

- [x] 2.4 预览面板「档案建议」区块
  - Files: `frontend/src/app/workspace/resume-import-panel.tsx`, `frontend/src/app/workspace/page.tsx`
  - Steps: 在 `state.extraction` 内新增「档案建议」区块（按六类逐子字段/逐条目复选框、已存在禁用标注、基线失败重试、独立「应用到档案」按钮与独立成功/错误提示）；`busy` 纳入 `profileApplying`；`page.tsx` 传 `onProfileApplied` 刷新 `profile` 与 `profileRevision`
  - Verify: `npx tsc --noEmit`、`npm run lint`、`npm run build` 0 错误，还原 `frontend/dist`；CP2 暂停确认界面与请求体

## 3. 集成验证

- [x] 3.1 隔离浏览器端到端走查与最终回归
  - Files: `%TEMP%\opencode\s52-qa\`（临时脚本，不入库）
  - Steps: 隔离后端 + stub LLM + Playwright，用 `page.on("request")` 捕获 `POST /api/profile` 与 `POST /api/import/{uid}/commit` 请求体，覆盖：AC1 抽取只读、AC2 默认勾选、AC3 无勾选禁用、AC4 单值覆盖与列表去重追加、AC5 应用与 commit 互不影响、AC6 无 AI 不显示、AC7 中文错误与 403 鉴权、AC8 两入口切换状态保留、成功重置与「重试保存」不受干扰
  - Verify: 断言全通过、0 pageerror/console warning/error；后端 `pytest -q tests` 全绿；`tsc`/`lint`/`build` 0 错；提交信息检查通过；`frontend/dist` 0 行改动
