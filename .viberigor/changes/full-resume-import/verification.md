# Verification

## 任务验证

### 1.1 文件解析依赖与文本提取接口

- 测试命令：`cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_import_extraction.py`
- 结果：18 passed (9.83s)
- 测试覆盖：
  - `.md`/`.txt` utf-8-sig/gb18030 解码
  - `.pdf` pypdf 逐页提取
  - `.docx` zipfile + ElementTree 段落/表格
  - 校验矩阵：UNSUPPORTED_FILE_TYPE / IMPORT_FILE_TOO_LARGE / EMPTY_FILE / PARSE_FAILED / NO_TEXT_EXTRACTED
  - 文件名路径穿越（basename 提取）
  - 401 未登录 / 403 跨用户
  - 日志不含原文
- 全量测试：其他测试文件存在既有超时问题（非本次引入），本任务定向测试全绿

### 1.2 原文存快照接口与路由级结构校验

- 测试命令：`cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_import_source.py`
- 结果：17 passed (7.57s)
- 测试覆盖：
  - 显式 scenario 创建草稿快照，markup 逐字保留（含首尾空白、混合换行）
  - `GET /api/resumes/{uid}/{id}/source` 与 `GET .../export?format=markup` 逐字返回
  - 档案默认场景回退（未传 scenario 时用 `default_scenario`）
  - 标题去空白 >100 字 → 422，不建快照
  - 无 scenario 且无默认 → 400 SCENARIO_REQUIRED
  - 非法 scenario / 多余字段 / 类型错误 → 422 INVALID_IMPORT_INPUT（`_ImportRoute`）
  - 文本空 / 纯空白 / 超 100000 字 → 422
  - 失败前后 DATA_DIR 文件列表不变
  - 401 未登录 / 403 跨用户
- 1.1 + 1.2 合并：35 passed (16.64s)

### 2.1 抽取清洗与去重匹配纯函数

- 测试命令：`cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_import_cleaning.py tests/test_resume_import_matching.py`
- 结果：32 passed (0.23s)
- 测试覆盖：
  - 清洗：控制字符/空白折叠、project name 空丢弃、非法 type 回退 other、tags 去空去重/单标签≤20/最多5、metric 空或>100→null、按 line 去重、20 项目/每项目 20 点上限、宽松顶层 null/非列表
  - 匹配：norm（去空白标点 casefold）、SequenceMatcher 相似度；项目 same_name/same_org_role_time→existing、similar_name≥0.75→possible_duplicate、候选按相似度降序≤3；点 existing（含归档）/possible_duplicate≥0.85/本次导入内重复
  - 建议更新资格：目标存在于快照、source=ai、非 locked/archived、至少一字段清洗后不同、new 仅变化字段、expected_version
- 1.1–2.1 合并：67 passed (15.07s)
