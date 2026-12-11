# Git 工作流专题

通用做法按 `vr-git-workflow-and-versioning`，本文只列 fluxCV 的约定和与它不同的地方。

## 提交信息

- 格式见 `tools/check-commit-msg.sh`，那是唯一的权威正文：`<type>[(scope)][!]: <描述>`。依据：2026-12-11 接入时用户确认。
- 比 Skill 的六个 type 多一个 `build`：只用于提交构建产物（目前是 `frontend/dist`），如 `build(frontend): 更新 Next.js 构建产物`。依赖、构建配置的改动仍用 `chore`。
- scope 建议用 `frontend` 或 `backend`，跨两端时省略。描述可用中文。

## 分支

- 任务在当前分支上进行，不使用 worktree。项目没有约定每个任务单开分支。
- 推送、开 PR、合并、部署每一步都要用户当次明确同意。
