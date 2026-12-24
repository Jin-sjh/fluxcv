---
modules: [frontend/workspace, frontend/resume-import, specs]
tags: [导入面板, 阶段状态, 已耗时, 成功重置, commitFailed, 重试入口互斥, 计时器卸载归零, 浏览器QA]
problem_type: 其他
---

# 经验记录：导入面板进度提示与重置/重试（import-progress-reset-retry）

## 现象

完整简历导入「保存原文并抽取经历」后按钮长期显示「保存中…」，用户分不清在存快照还是在等 AI；确认保存成功后原文与标题仍留在面板；保存整体失败（5xx/网络错误）时只有一行红字，没有重试入口。

## 根因

`use-resume-import.ts` 的 `saving`/`extracting`/`committing` 三个状态虽已存在，但展示层只在 `saving` 时显示「保存中…」、抽取时显示一行「正在抽取经历…」，未区分阶段也无耗时；`doCommit` 的 `catch` 只 `setError`，与部分失败路径不同，没有独立失败标记。

## 有效的方案

- 阶段文案由 `saving && !extracting` 与 `extracting` 派生，不新增 phase 枚举状态（避免两处状态漂移）；耗时在面板 effect 里用 `Date.now()` 起始差值 + 1s interval，结束/卸载清理，不累加防漂移。
- 整体失败用独立 `commitFailed` 布尔，渲染条件只绑它而不解析错误文案；「重试保存」调 `state.commit()` 重发完整 commit，与 S45 修好的部分失败重试分类链路（`buildCommitRequest`/`retryCommit`）彻底隔离。
- 成功重置只加在 `doCommit` 成功分支和无 AI 的 `saveSource` 完成路径；AI 可用与 `aiError` 路径保留原文，否则「重新抽取」无源可用。

## 验证证据

- 7/7 任务打勾，每轮先失败证据再实现；集成回归 `TOTAL=20 PASS=20 FAIL=0`，审查修复回归 `TOTAL=6 PASS=6 FAIL=0`；tsc/lint/build 0 错；规格一致性 0 阻塞。
- QA 脚本在 `%TEMP%\opencode\s47-qa\`（未入库）；3000 生产静态服务 + Playwright msedge headless + stub 路由（extract-experience / commit / ai-status）。

## 预防 / 已知限制

- **审查修出的两个状态复位坑**：`commitFailed` 必须在 `saveSource`/`uploadFile` 开始与校验失败时复位，否则旧失败标记会把「重试保存」错挂到无关校验错误旁；`doCommit` 的 catch 要清 `commitResult`、部分失败分支显式复位 `commitFailed`，否则「重试保存」与「重试保存剩余项」会在部分失败→整次整体失败时同时出现。
- **W2 已知限制（用户裁决接受）**：计时器在面板组件内，抽取进行中切换入口或折叠再展开会卸载重挂载面板，已耗时归零重算；StrictMode 双挂载无泄漏。若要彻底修，需把抽取起始时间戳移进 `useResumeImport` 并扩大 hook 对外字段，属范围变化。
- **QA 断言要点**：抽取阶段文案存在时间极短（stub 路由立即返回），观察阶段文案须挂起 `extract-experience` 请求；`get_by_role("alert")` 会同时命中 Next.js route announcer，需用 `div[role="alert"]`；`textarea` 取值用 `input_value()` 而非 `inner_text()`。
