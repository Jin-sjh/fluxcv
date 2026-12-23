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
