---
modules: [frontend, backend, tests, viberigor-specs]
tags: [legacy-deletion, tsconfig, next-lint, dist-generated-types, route-404]
problem_type: 架构
---

# 经验记录：legacy-cleanup

## 现象

删除前端旧路由后，`tsc --noEmit` 因已入库的 `frontend/dist/types/app/onboarding/page.ts` 引用已删除源文件而报错；按常规做法把 `dist`、`.next` 加进 `tsconfig.json` 的 `exclude` 后类型检查通过，但 `npm run lint`（Next 14）会重写 `tsconfig.json`，把 `dist/types/**/*.ts` 加回 `include`，并删掉 `exclude` 里的 `.next`，修复因此不稳定。

## 根因

Next 14 的 `writeConfigurationDefaults` 要求 `include` 含 `.next/types/**/*.ts` 与 `<distDir>/types/**/*.ts`，缺失时每次 lint 都会改写；但本项目 `dist` 被 git 跟踪，其中的生成类型滞后于源码，整目录纳入类型检查就会引用已删除页面。

## 失败的尝试

- 在 `exclude` 里同时排除 `.next` 与整个 `dist`：lint 会改写回来，修复不能稳定保持。
- 仅排除整个 `dist/types`：与 Next 强制 include 冲突，lint 反复改写。

## 有效的方案

保留 Next 必需的 `include` 项（`.next/types/**/*.ts`、`dist/types/**/*.ts`），只把过期生成类型的具体目录（`dist/types/app/onboarding`）放进 `exclude`；连续运行两次 lint 确认文件不再被改写。

## 验证证据

`npx tsc --noEmit` 退出码 0；`npm run lint` 两次均为 0 错误 0 警告且 `tsconfig.json` 无变化；`npm run build` 只生成 `/`、`/_not-found`、`/workspace`，构建后 `frontend/dist` 已还原。

## 预防

- 这个仓库的 `frontend/dist` 入库且滞后，涉及生成类型的排查先看 `dist/types` 是否引用了已删源码，再动 `tsconfig.json`。
- 删除类需求的验证写成行为断言（旧路径 404、旧模块不可导入、退役用途被拒），不要用标题关键词检索代替。
- 交付后按流程刷新 `.viberigor/artifacts/project/context/baseline.md` 的测试计数与警告，避免旧基线误导后续审查。
