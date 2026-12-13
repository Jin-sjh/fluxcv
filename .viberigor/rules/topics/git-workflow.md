# Git 工作流专题

通用做法按 `vr-git-workflow-and-versioning`，本文只列 fluxCV 的约定和与它不同的地方。

## 提交信息

- 格式见 `tools/check-commit-msg.sh`，那是唯一的权威正文：`<type>[(scope)][!]: <描述>`。依据：2026-12-11 接入时用户确认。
- 比 Skill 的六个 type 多一个 `build`：只用于提交构建产物（目前是 `frontend/dist`），如 `build(frontend): 更新 Next.js 构建产物`。依赖、构建配置的改动仍用 `chore`。
- scope 建议用 `frontend` 或 `backend`，跨两端时省略。描述可用中文。

## 分支

- 任务在当前分支上进行，不使用 worktree。项目没有约定每个任务单开分支。
- 推送、开 PR、合并、部署每一步都要用户当次明确同意。

## PR 与合并

- 用叠放 PR（后一个 PR 的 base 是前一个 PR 的分支）时，合并前一个之前，先把后一个的 base 改成 `main`，或者合并前一个时勾选删除分支，让 GitHub 自动改 base。合并后一个之前，再核对一次它的 base。依据：2026-12-13 经历点库交付时，#2 合进了中间分支，没有进 `main`，只好另开 #3 补合并（见 `.viberigor/changes/archive/2026-12-13-experience-point-library/knowledge.md`）。
- 每次合并后，先确认本任务的最后一个提交进了主干，再记为“已合并”：`git fetch origin && git merge-base --is-ancestor <最后一个提交> origin/main && echo merged`。没有输出 `merged` 时，不能记为已合并。
