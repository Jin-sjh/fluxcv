---
modules: [backend/point_library, backend/database, delivery]
tags: [经历点库, 迁移, 拆点, 原子写入, 叠放PR, GitHub]
problem_type: 流程
---

# 经验记录：经历点模型与点库

## 现象

1. 迁移规则最初把原始输入和 STAR 都拆成点。在演示数据副本上试跑，5 个用户拆出 69 个点，里面有大量近似重复的点。
2. 代码审查发现：如果原始输入的第一行是“主要工作：”这类小标题，迁移会把下面真正的第一条经历当作标题丢掉。
3. 补“写入中断不损坏文件”的测试时发现：写入失败后，`.tmp` 临时文件会留在点库目录里。
4. 交付时用了两个叠放的 PR（#2 的 base 是 #1 的分支）。#1 合并后，#2 合进的是中间分支，没有进 `main`，但用户以为两个都已经进了 main。

## 根因

1. 演示数据里的 STAR 是原始输入的压缩复述，两者同时拆点等于把同一件事写了两遍。
2. 标题判断放在去掉小标题之后执行，所以“第一行”已经不是原始输入的第一行了。
3. `_atomic_write_json` 只在成功路径上执行 `os.replace`，失败路径上没有清理临时文件。
4. #1 合并时没有删除分支，GitHub 不会自动把 #2 的 base 改到 `main`。合并 #2 的时候没有核对它的 base。

## 失败的尝试

- 只靠去空白去重，处理不了第 1 点的近似重复：STAR 的措辞和原始输入不一样。
- 第 4 点在合并前没有被发现：推送后只核对了远端分支指向，没有在合并后核对提交是否进了 `origin/main`。

## 有效的方案

1. 每条经历只取一个来源，优先级是原始输入 > STAR 的 action+result > description。CP3 时由需求方确认。重新试跑后为 49 个点。
2. 只对原始输入的第一个非空行做标题判断：去掉序号之后、去掉小标题之前。
3. 写入用 `try/except BaseException`，失败时删除临时文件再重新抛出；成功路径加 `flush` 和 `fsync`。
4. 再开 PR #3（`chore/viberigor-onboarding` → `main`），先核对它的 diff 和 #2 完全相同，再合并。

## 验证证据

- 试跑报告：69 → 49 个点，重复迁移新增 0。
- `test_split_title_check_only_applies_to_first_raw_line`、存储的写入中断测试：都是修复前失败，修复后通过。
- `git merge-base --is-ancestor f1e217c origin/main` 在 #3 合并前不成立，合并后成立。

## 预防

- 改动现有数据结构的迁移规则，先在 `backend/data` 的副本上试跑，看过结果再定规则。不要只凭字段定义推断。
- 用叠放 PR 时，合并第一个 PR 前先把第二个 PR 的 base 改成 `main`，或者合并时勾选删除分支。每次合并后都用 `git merge-base --is-ancestor <最后一个提交> origin/main` 确认提交进了主干。适用于整个项目，2026-12-13 经用户审核，已写进 `.viberigor/rules/topics/git-workflow.md` 的“PR 与合并”一节。
