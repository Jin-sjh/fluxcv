# 工程评审记录

- 时间：2026-12-22，阶段 2
- 评审方式：全新上下文子 agent（未参与设计），按「必须解决 / 建议解决 / 可以不管」分级
- 输入：`proposal.md`、`design.md`、全库代码与规格核实

## 必须解决（已采纳）

1. **D2 档案保存断言与代码不符**：`database.py` 的 `_save_user_data` 对 `existing_data` 原地合并固定键，不是整体替换；存量档案文件的 `experiences` 键保存后仍会残留。
   **采纳**：实现时在 `_save_user_data` 显式 `user_profile.pop("experiences", None)`，旧键一次保存后收敛（与 D3 点库 pop 同一原则）；验收 3「保存后回写文件不含 experiences」保持成立。
2. **D6 漏 resume-library「信息库总览」需求**：`resume-library/spec.md:51` 要求档案摘要统计含「旧经历数量」与空档案判定，正是本次要删的 UI。
   **采纳**：D6 与 proposal Capabilities 补该需求修改。

## 建议解决（已采纳）

3. 测试清理清单补 2 处：`test_resume_structure.py:278` 的 `"experiences": []`；`test_tag_library_writes.py:42` 的 `"migrated_experience_ids": []`。
4. D3 方法名修正：公开方法为 `create_project`（service.py:117，`source_experience_id` 参数在此），内部 `_add_project`。
5. 移除锁定用例落点改为现成的 `test_legacy_cleanup.py`（`LEGACY_REQUESTS`/`LEGACY_ROUTE_PATHS` 404+路由表机制）；规格场景并入 `legacy-cleanup` 能力（D6 增补该能力映射）。
6. `user-profile` 规格「依赖档案的其他接口（如迁移）也不返回 500」场景措辞需去掉迁移引用，D6 增补。

## 可以不管（记录在案）

7. `source_experience_id`「写回时消失」仅在项目被重写时成立（`update_project` 经 `Project(**stored)` 重建），纯点写入不重写 projects dict；行为无害，D3 措辞已改准确。
8. D3 的 pop 只在首次写路径收敛（只读不落盘），符合「不迁移存量」原则。

## 已核实通过

路由挂载链（A）、Pydantic extra=ignore 与唯一组装点（B）、点库加载/保存方式与 pop 兼容性（C）、前端与后端消费方占用面（D）、AuthGate 401/404 口径（E）、测试引用面（F，除问题 3）、规格映射主体（G，除问题 2/6）、无未列出的旧链路引用（H）。
