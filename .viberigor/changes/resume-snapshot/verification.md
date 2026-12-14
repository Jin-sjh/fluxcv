# 验证记录：resume-snapshot

任务起点提交：3c0c215

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `pytest -q tests/test_resume_snapshot.py -k "model or exception"`；全量 `pytest -q tests` | 通过；全量 350 passed | 实现前测试在收集阶段因 `resume_snapshot` 模型和 `ResumeSnapshotException` 不存在而报错；实现后一次通过。同一台机器上另一个项目的测试在占 CPU，期间命令多次超时转后台，不是本项目用例变慢（本文件 28 个用例 0.4 秒） |
| 1.2 | `pytest -q tests/test_resume_snapshot.py -k storage`；全量 `pytest -q tests` | 通过；全量 363 passed | 实现前 13 个用例按预期失败（方法不存在），实现后全部通过。写入失败用例模拟 `os.replace` 抛错，原文件内容不变且没有残留临时文件 |
| 1.3 | `pytest -q tests/test_point_api.py -k resume`（用户删除相关用例）；全量 `pytest -q tests` | 通过；全量 367 passed，原有的用户删除用例不变 | 实现前 2 个用例失败；另 2 个（简历文件删不掉时用户删除仍成功、非法 id 不触及简历）实现前就通过，说明这两条约束本来成立，保留。测试放在 test_point_api.py（用户删除的现有用例都在那里），没放 test_resume_profile.py，与 tasks.md 写的文件不同。简历删除放在独立的 try 里，点库删除失败时简历仍被删除，有测试 |
| 1.4 | `pytest -q tests/test_resume_snapshot.py -k "freeze or default_title"`；全量 `pytest -q tests` | 通过；全量 378 passed | 实现前测试在收集阶段因 `freeze` 模块不存在而报错；实现后一次通过。五种 `INVALID_SELECTION` 的 reason、固定检查顺序、跨模块顺序（同模块按请求、模块按模板）、深拷贝、不改输入、id 截断都有用例。“点是草稿或已归档、项目被场景隐藏”靠 `build_structure` 的输出里本来就没有它们来表达，用例里直接从结构里删掉对应的点和模块 |
| 1.5 | `pytest -q tests/test_resume_snapshot.py -k "create or list or get or frozen"`；全量 `pytest -q tests` | 通过；全量 392 passed | 实现前测试在收集阶段因 `service` 模块不存在而报错；实现后一次通过。冻结用例：保存之后修改点原文、归档点、改档案，读取结果与保存时完全一致；读取用例把点库、档案读取和 `build_structure` 都换成一调用就报错的假实现，证明读取只依赖快照文件。`get` 和 `list_resumes` 是同步函数（没有 await 的必要），`create` 是 async |
| 2.1 | `pytest -q tests/test_resume_snapshot.py -k "update or submit or archive or transition"`；全量 `pytest -q tests` | 通过；全量 402 passed | 这一步测试和实现在同一次调用里写完，没有单独跑出“实现前失败”的红灯，与前几步不同；用例覆盖状态机全部合法/非法转移、409 的 details、422 APPLICATION_INCOMPLETE、naive 时间按 UTC、空 PATCH 不写入（updated_at 不变）、其他简历不受影响 |
| 2.2 | `pytest -q tests/test_resume_snapshot.py -k sync`；全量 `pytest -q tests` | 通过；全量 412 passed | 实现前 10 个用例失败（1 个因 sync 不存在以外的原因本来就通过）。一个用例先失败是因为我的测试前提错了（档案 POST 不传 education 时保留原值），改成显式传空列表，不是实现问题。并发用例用会真正让出事件循环的假 build_structure，同时跑 sync 和 submit：投递成功，sync 在最终检查时得到 409，投递记录没有丢 |
| 2.3 | `pytest -q tests/test_resume_snapshot.py -k "copy or delete"`；全量 `pytest -q tests` | 通过；全量 418 passed | 实现前 6 个用例失败（另 3 个只断言“不存在就 404”或不依赖实现的约束，本来就通过）。覆盖：任何状态可复制、副本是草稿且无投递记录、与原件相互独立、标题截断到 100、删除后列表和读取都找不到、再删得 404、不改点库与档案 |
| 2.4 | `pytest -q tests/test_resume_snapshot.py -k http`；全量 `pytest -q tests` | 通过；全量 422 passed | 路由和测试同一步写完，没有单独跑红灯。覆盖：保存与复制返回 201、完整流程、各错误码与状态码（404/400/409/422）、非法 status 筛选 422、多余字段 422、已有 /api/resume/* 路由仍在（从 OpenAPI 读路径）、所有路由都不写点库和档案文件（逐个调用前后对比哈希）。两次测试自身的小错（取路由的方式）已修正，不是实现问题 |
| 2.5 | 真实 uvicorn（端口 8765）跑在演示数据副本上，脚本 cp2_snap_trial.py：迁移 → 保存两份 → 改点库后同步 → 投递 → 重复投递 → 复制 → 淘汰 → 改已淘汰 → 重启服务 → 列表对比 → 删除 → 删用户 | 通过：保存/复制 201；同步后原文是改过的；重复投递、改已淘汰都是 409；重启前后列表完全一致；删除后 404；删用户后简历文件不存在；`git status --short backend/data` 为空 | 点库文件有变化，是试跑里我自己改了一条点的原文，用户档案文件的哈希不变。服务是我启动的，按进程号停掉，端口已释放；没有调用 LLM（密钥已清空） |
| 3.1 | `backend/API.md` 新增第 10 节 | 已写：9 个端点、状态机、201、请求/快照/同步/投递的字段、错误码表、连带删除、单进程假设 | 本任务无测试，为文档；字段与实现、HTTP 测试对照过 |
