# Tasks

测试命令统一用 `cd backend && ./venv/Scripts/python -m pytest -q tests`（下文简称“全量测试”）。每个任务先写失败的测试，再实现，最后跑测试；先看到测试失败再写实现，看不到失败就停下查原因。测试经 `conftest.py` 使用临时 `DATA_DIR`，不读写 `backend/data/`，不调用 LLM。测试里用的快照用代码直接构造 `ResumeSnapshot`（渲染函数是纯函数，不需要起服务）；HTTP 测试里造简历用档案接口、点库接口和 `POST /api/resumes/{user_id}`，像 `test_resume_snapshot.py` 的 `_user` 和 `_create_resume` 那样。

## 1. 渲染

- [x] 1.1 净化函数与响应模型
  - Files: `backend/app/modules/resume_export/__init__.py`（新建）、`backend/app/modules/resume_export/render.py`（新建，先放净化和标签函数）、`backend/app/models/resume_export.py`（新建）、`backend/app/models/__init__.py`、`backend/tests/test_resume_export.py`（新建）
  - Steps:
    - 先写测试：
      - 净化：换行折成空格（含 `\r\n`、`\v`、` ` 等）并去首尾空白；`<!--` 变 `&lt;!--`；`｜` 变 `|`；行首 `#`、`-`、`+`、`*`、`>`、`\` 的单独成行文字加反斜杠，其他位置不加；
      - 标签：去开头 `#`、空白折成 `-`、`--` 反复替换成 `-`、空的丢弃、`x-->y` 变 `x->y`；
      - front matter 取值：只含允许字符的写裸值，含冒号、引号、`#` 开头、空格结尾或空串的写成双引号字符串（引号和反斜杠被转义）；
      - 响应模型 `ResumeExport{resume_id, format, content}`，`format` 只接受 `markup`、`text`。
    - 实现上述函数和模型。
  - Verify: `pytest -q tests/test_resume_export.py -k "sanitize or tag or scalar or model"` 通过；全量测试通过

- [x] 1.2 协议文本
  - Files: `backend/app/modules/resume_export/render.py`、`backend/tests/test_resume_export.py`
  - Steps:
    - 先写测试（用代码构造 `ResumeSnapshot`）：
      - front matter：姓名、JD 岗位、联系方式齐全；缺岗位、缺邮箱、全空（仍有两行 `---`）；需要引号的姓名；
      - 模块：顺序与快照一致，基本信息不单独输出，模块之间空一行，结尾恰好一个换行；
      - 经历：标题由组织、项目名、角色、时间组成（组织与项目名相同只写一次、组织与项目名不同、角色空、时间空），标签去重保序、没有标签不写注释，点逐条 `- 原文`，`metric` 不出现；
      - 档案：教育（含 GPA、排名、课程）、求职意向、自我评价、技能、证书（有无详情）、荣誉；
      - 不认识的模块键和形状不对的模块被跳过；
      - 净化的场景：伪造标题的多行点原文、冒充注释的角色、含 `｜` 的时间、以 `---` 开头的自我评价；
      - 一个完整的“黄金文本”：固定的快照对应逐字固定的协议文本；
      - 同一快照渲染两次结果逐字相同。
    - 实现 `render_markup(snapshot) -> str`，内部先整理成行块，再写成文本（为 1.3 共用）。
  - Verify: `pytest -q tests/test_resume_export.py -k markup` 通过；全量测试通过
  - Depends on: 1.1

- [x] 1.3 纯文本
  - Files: `backend/app/modules/resume_export/render.py`、`backend/tests/test_resume_export.py`
  - Steps:
    - 先写测试：
      - 同一快照的纯文本：第一行姓名，其后目标岗位、电话、邮箱各一行（空的跳过），空行，模块标题单独一行，项目和教育标题行没有 `###` 和标签，条目 `- `，模块之间空一行，不含 `<!--`、`-->`、`---` 行和 `#` 开头的行；
      - 与协议文本比较：模块标题、项目标题、点、档案条目的先后顺序一致（从两份文本里按顺序抽出来对比）；
      - 姓名为空时第一行不是空行；
      - 净化场景在纯文本里同样成立（伪造标题折成一行、行首反斜杠）；
      - 黄金文本：同一份固定快照对应逐字固定的纯文本。
    - 实现 `render_text(snapshot)` 和统一入口 `render(snapshot, fmt)`。
  - Verify: `pytest -q tests/test_resume_export.py -k "text"` 通过；全量测试通过
  - Depends on: 1.2

## 2. 接口与文档

- [x] 2.1 路由与 HTTP 测试
  - Files: `backend/app/routes/resume_export.py`（新建）、`backend/app/routes/__init__.py`、`backend/tests/test_resume_export.py`
  - Steps:
    - 先写测试（TestClient）：
      - 保存一份简历后，`format=markup`、`format=text` 都返回 200 和 `{"resume_id", "format", "content"}`，`content` 与直接调用渲染函数的结果相同；
      - 草稿、已投递、已淘汰都能导出；
      - 没有 `format`、`format=pdf` 返回 422；不存在的简历返回 404 `RESUME_NOT_FOUND`；非法用户 id 返回 400 `INVALID_USER_ID`；
      - 导出前后数据目录所有文件的哈希一致；
      - 导出之后修改点库和档案，再导出一次，内容逐字相同；
      - 不读点库和档案：把 `build_structure` 和点库、档案读取换成一调用就报错的假实现，导出仍成功；
      - 现有 `GET /api/resumes/{user_id}/{resume_id}` 和 `/api/resumes/{user_id}` 仍正常（路径不冲突）。
    - 新增路由（`async def`），先 `service.get` 再 `render`；在 `routes/__init__.py` 挂载，前缀 `/api`，tag `resume-export`。
  - Verify: `pytest -q tests/test_resume_export.py -k http` 通过；全量测试通过
  - Depends on: 1.3

- [ ] 2.2 真实服务试跑与 API 文档
  - Files: `backend/API.md`
  - Steps:
    - 在演示数据的副本上（不碰 `backend/data`）起真实 uvicorn：迁移、保存一份简历、导出两种格式，把渲染出来的文本读一遍（项目标题是否重复组织名、乱码、空行是否合理），核对导出前后数据目录哈希一致；用自己启动的进程号停掉服务。
    - 在 `API.md` 新增第 11 节：路径、`format` 参数、响应字段、两种格式的写法和示例、净化规则（说明是净化不是可逆编码）、错误码、不调用 LLM、不存储、`metric` 不输出。
  - Verify: 试跑输出与 API.md 示例一致，`git status --short backend/data` 为空；全量测试通过
  - No test needed: 试跑和文档任务，行为已由 2.1 的测试覆盖
  - Depends on: 2.1
