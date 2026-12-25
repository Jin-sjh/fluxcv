---
modules: [backend/resume-import, frontend/resume-import, workflow/browser-qa]
tags: [完整简历导入, 档案候选, 档案回填, 部分更新, 唯一归一键, 去重追加, 基线失败兜底, 状态隔离, 中文错误映射, Playwright QA]
problem_type: 经验
---

# 完整简历导入：档案字段候选抽取与确认后回填（import-profile-candidates）

## 背景

完整简历导入原本只把经历段抽成点库候选，基本信息/教育/技能/荣誉/证书/自我评价留在快照原文里，档案只能手填。本次在既有 `extract-experience` 一次 LLM 调用里追加六类档案字段候选，经服务端宽松清洗后，在导入预览中逐子字段/逐条目勾选，用户点独立「应用到档案」才经既有 `POST /api/profile/{user_id}` 写入。不静默回填、不自动覆盖、不标记来源。

## 关键决策与坑

- **响应兼容**：`ImportExtraction.profile_candidates: Optional[...] = None`，路由用 `response_model_exclude_unset=True`。曾误用 `response_model_exclude_none=True`，会把既有点候选 `metric: None` 删掉导致前端 `KeyError: 'metric'`；`exclude_unset` 只在显式赋值后输出 `profile_candidates`，空抽取响应与 `test_resume_import_extract.py:122` 精确字典断言逐字一致。
- **唯一归一键统一**：`cleaning.norm`（NFKC + `[\W_]+` 删除 + casefold）是六类字段唯一归一函数，`matching.norm` 委托它；前端 `import-profile-merge.ts` 的 `norm` 用逐码点 `isWordCodePoint` 同口径（兼容 ES5 target）。已知边缘差异：后端保留 `_` 与 CJK 扩展 A 等，前端只保留字母/数字；常见中英文数字场景一致，前端对含 `_` 条目偏保守（视为不存在→默认勾选，追加时按自身口径去重，不静默覆盖）。
- **`basic_info` 是整组顶层字段**：`POST /api/profile` 按 `model_fields_set` 部分更新，逐子字段勾选必须把未勾子字段的现有值一起带上，否则整组覆盖丢值。
- **教育条目显式字段**：`ProfileService._merge_education` 对缺 `courses`/`ranking` 的条目按 `(school, major, degree)` 从旧条目补值，所以新增候选教育必须显式带 `courses: []` 与 `ranking`（空为 `""`）；现有教育条目按 `GET /api/profile` 原对象透传保留全部字段与顺序。
- **基线失败不得用空档案**：`loadProfileBaseline` 失败时 `buildProfileSelection(candidates, null)` 全部不勾 + 中文错误 + 「重试加载档案」，禁用「应用到档案」；不能用空档案推断「用户未填」。
- **应用前重读基线**：`applyProfile` 先 `GET /api/profile` 再构造 patch，防止另一标签页已改档案；重算实际生效项数为 0 时不发请求（避免只发 `user_id` 触发 `updated_at`）。
- **状态隔离**：`applyProfile` 不触碰 `extraction`/`projectRows`/`updateConfirms`/`commitResult`/`clientKeyToProjectId`/`savedSnapshot`/`text`/`title`/`error`/`aiError`/`message`/`commitFailed`；`profileApplyMessage` 必须渲染在 `state.extraction` 之外，否则成功时清空 `profileSelection` 会把成功提示一起隐藏（QA 抓到的真实 bug）；`profileApplyError` 在有无 `profileSelection` 时都要可见；`busy` 纳入 `profileApplying`。
- **固定中文错误**：`profile-errors.ts` 按状态码映射 422/403/404/401/5xx 与 `TypeError` 网络异常为固定中文，绝不回显后端英文或上游原文；因此 `user-profile` 规格与档案路由都不改。
- **无 AI**：`aiAvailable=false` 时 `runExtract` 不执行，不显示「档案建议」区块；原文保存行为不变；hook 挂载时取 `default_scenario` 的 `GET /api/profile` 属既有行为（AC6 口径）。

## QA 经验

- 隔离四件套：AI 后端 18000（`.env` + 临时 `DATA_DIR`）、无 AI 后端 18001（`.env.noai`）、stub LLM 19001、单实例 Next dev 3100（`NEXT_PUBLIC_API_URL` 指向 18000）；不要同时起两个 Next dev 共享 `frontend/dist`。
- Playwright 故障注入只拦 `POST /api/profile/{uid}`，非 POST 调 `route.continue_()`；否则 `applyProfile` 的基线 `GET` 先失败触发「读取当前档案失败」。
- 跨用户 403 探针请求体必须带 `user_id`（如 `{"user_id": uid, "basic_info": {"name": "越权写入"}}`），否则 FastAPI 先 422 `missing body.user_id`。
- 用 `page.on("request")` 捕获真实 `POST /api/profile` 与 `POST /api/import/{uid}/commit` 请求体断言合并载荷和隔离；只对故意注入 HTTP 失败产生的资源加载错误做白名单过滤，保留真实 pageerror/console error 断言。
- 面板选择器 `page.locator(f"{selector}:visible").first`；`text=xxx:visible` 无效，提示用 `span:has-text(...)`/`[role="alert"]:has-text(...)`。切到第二入口（AI 增强）需先点 `button[role="tab"]:has-text("AI 增强")` 再点子标签「完整简历导入」。

## 可复用做法

- 扩展既有 AI 契约时优先「可选字段 + `exclude_unset`」而不是新接口，保住旧响应逐字兼容与既有精确断言。
- 候选→确认→写入类功能先写纯函数合并/计数模块并单测（`buildProfileSelection`/`mergeProfileSelection`/`countEffectiveItems`/`countPatchItems`），hook 只做取数与状态编排，QA 再验证真实请求体。
- 写入复用既有 `POST /api/profile` 部分更新语义，不新增写接口、不加来源标记，回退只需移除新增候选字段与区块。
- 独立子 agent 因模型配额不可用时，主执行者必须按同样分级标准逐文件复核并在 `verification.md` 如实标注替代方式与未覆盖范围。
