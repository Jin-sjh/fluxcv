# fluxCV 后端 API 文档

## 服务信息

- **服务地址**: http://localhost:8000
- **API 文档**: http://localhost:8000/docs (Swagger UI)
- **健康检查**: http://localhost:8000/health

## 鉴权（管理令牌）

除下表列出的开放接口外，所有 `/api` 路由都需要管理令牌。令牌由服务端环境变量 `FLUXCV_ADMIN_TOKEN` 设定（见 `.env.example`）。

- 请求头二选一：`X-Admin-Token: <令牌>` 或 `Authorization: Bearer <令牌>`。
- 缺失或错误的令牌：HTTP 401，错误码 `UNAUTHORIZED`。
- 服务端未设置（或只含空白）`FLUXCV_ADMIN_TOKEN`：受保护接口一律 HTTP 503，错误码 `ADMIN_TOKEN_NOT_CONFIGURED`，消息提示在服务端 `.env` 中配置后重启。服务启动时会输出一条警告。
- 鉴权失败只记为 WARNING 日志，日志和响应都不包含令牌。

开放接口（无需令牌）：

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 根路径健康检查 |
| GET | `/api/health` | 健康检查 |
| GET | `/api/tags/vocabulary` | 内置标签词表 |
| GET | `/api/scenarios` | 简历场景模板 |
| GET | `/docs`、`/redoc`、`/openapi.json` | 文档 |

**跨域（CORS）**：只允许 `CORS_ORIGINS` 中列出的来源，默认为本地开发来源（`localhost:3000` 至 `3005`、`127.0.0.1:3000`）。不返回 `Access-Control-Allow-Credentials`。**注意**：旧版本默认包含 `qoder.com` 和 `aicoding.aicoding-agent`，新默认值已移除；依赖它们的部署必须显式设置 `CORS_ORIGINS`。

## 核心 API 端点

### 1. AI 对话 - 经历挖掘 (Agent A)

#### POST /api/chat
进行 AI 对话，挖掘用户经历。

**请求体**:
```json
{
  "messages": [
    {"role": "user", "content": "我在学生会做过宣传工作"},
    {"role": "assistant", "content": "展开说说？这点特重要！"}
  ],
  "job_type": "operation",
  "user_id": "user_123",
  "stream": false
}
```

**响应**:
```json
{
  "message": {
    "role": "assistant",
    "content": "不错！具体负责什么活动？"
  },
  "star_extracted": null,
  "should_extract": false
}
```

#### POST /api/chat/extract-star
从对话中提取 STAR 结构化经历。

**请求体**:
```json
[
  {"role": "user", "content": "我负责社团招新，两周招募了68人"},
  {"role": "assistant", "content": "太棒了！能详细说说吗？"}
]
```

**响应**:
```json
{
  "situation": "社团需要招募新成员",
  "task": "两周内招募50名新成员",
  "action": "设计线上线下联动方案，组织3场宣讲会",
  "result": "最终招募68人，超额完成36%",
  "tags": ["活动策划", "团队协作", "执行力"]
}
```

### 2. JD 解析与匹配 (Agent B)

#### POST /api/jd/analyze
分析职位描述，识别技能匹配度和缺口。

**请求体**:
```json
{
  "jd_text": "负责社群运营，需要数据分析能力，熟练使用SQL...",
  "user_id": "user_123"
}
```

**响应**:
```json
{
  "analysis": {
    "keywords": ["数据分析", "SQL", "社群运营"],
    "hard_skills": ["SQL", "Excel", "数据分析"],
    "soft_skills": ["沟通能力", "执行力"],
    "core_responsibilities": ["社群管理", "数据分析", "活动策划"]
  },
  "matched_skills": ["数据分析", "活动策划"],
  "gaps": ["SQL", "社群运营"],
  "score": 72
}
```

### 3. 简历生成

#### POST /api/resume/generate
基于 JD 生成定制化简历。

**请求体**:
```json
{
  "user_id": "user_123",
  "jd_text": "职位描述...",
  "template": "standard"
}
```

**响应**:
```json
{
  "resume": {
    "name": "张三",
    "contact": {
      "phone": "138****8888",
      "email": "zhangsan@email.com"
    },
    "education": {
      "school": "某某大学",
      "major": "计算机科学与技术",
      "degree": "本科",
      "time": "2021.09 - 2025.06"
    },
    "experiences": [
      {
        "company": "某某科技公司",
        "role": "产品运营实习生",
        "time": "2024.06 - 2024.09",
        "bullets": [
          "负责社群运营工作，管理5个微信群共2000+用户",
          "策划并执行3场线上活动，转化率提升25%"
        ],
        "tags": ["社群运营", "活动策划", "数据分析"]
      }
    ],
    "skills": ["数据分析", "SQL", "Excel", "用户调研"],
    "match_score": 85,
    "highlights": ["命中核心技能：数据分析", "经历包含量化数据"]
  },
  "suggestions": ["建议补充SQL相关项目经历"]
}
```

#### POST /api/resume/export/pdf
导出简历为 PDF。

**请求体**: 同 `/api/resume/generate`

**响应**: PDF 文件下载

### 4. Gap 补充

#### POST /api/gap/fill
补充缺失的技能经历。

**请求体**:
```json
{
  "user_id": "user_123",
  "gap_skill": "SQL",
  "user_input": "我为了完成课程项目，自学了SQL，用Excel分析了1000条数据"
}
```

**响应**:
```json
{
  "success": true,
  "message": "成功补充 SQL 相关经历",
  "extracted_experience": {
    "situation": "课程项目需要数据分析",
    "task": "分析1000条数据",
    "action": "自学SQL，使用Excel进行数据清洗和分析",
    "result": "成功完成数据分析报告",
    "tags": ["SQL", "数据分析", "快速学习"]
  }
}
```

### 5. 经历优化

#### POST /api/optimize
优化经历描述。

**请求体**:
```json
{
  "original_text": "我在公司负责发传单",
  "context": "校园推广",
  "target_keywords": ["团队协作", "执行力", "数据分析"]
}
```

**响应**:
```json
{
  "improved_version": "统筹3人地推小组，制定校园分发策略，累计触达500+人次，将讲座上座率提升至100%",
  "reason": "补充了具体数据和成果，使用了更专业的表达方式",
  "added_keywords": ["统筹", "策略", "转化率"]
}
```

### 6. 用户资料管理

#### GET /api/profile/{user_id}
获取用户资料。用户不存在时返回 200 和一份空档案。数据文件里缺少或不合法的新字段按空值返回，不会报错。

**响应**:
```json
{
  "user_id": "user_123",
  "basic_info": {"name": "张三", "phone": "138****8888", "email": "zhangsan@email.com"},
  "education": [{
    "school": "某某大学", "major": "计算机科学与技术", "degree": "本科", "time": "2021.09-2025.06",
    "gpa": null, "courses": ["数据结构", "操作系统"], "ranking": "前 10%"
  }],
  "experiences": [...],
  "honors": ["国家奖学金"],
  "skills": ["数据分析", "SQL", "Excel"],
  "job_intention": {"positions": ["产品经理"], "cities": ["上海"]},
  "certificates": [{"name": "英语六级", "detail": "620"}],
  "self_evaluation": "……",
  "default_scenario": "campus_recruit",
  "created_at": null,
  "updated_at": null
}
```

- `default_scenario`：`internship`、`campus_recruit`、`social_recruit` 之一，或 `null`。
- `created_at`、`updated_at` 只存在内存里，服务重启后为 `null`。

#### POST /api/profile/{user_id}
更新用户资料。请求体格式同 GET 的响应，响应为 `{"success": true, "user_id": "..."}`。

- **只更新请求体里出现的顶层字段**，没有出现的字段保留原值。比如只发 `{"user_id": "...", "default_scenario": "internship"}`，只会改默认场景。
- 要清空一个字段，就显式发送空值（`""`、`[]`、空对象）；`default_scenario` 发 `null` 表示清除。
- `default_scenario` 取值非法时返回 422。列表或对象类型的字段发 `null` 时，也返回 422。
- 教育条目没带 `courses` 或 `ranking` 时，会沿用原档案里 school、major、degree 都相同的条目的值，按顺序一对一匹配；三项都为空的条目不参与匹配。

#### POST /api/profile/{user_id}/experiences
添加经历。

#### DELETE /api/profile/{user_id}/experiences/{experience_id}
删除经历。

### 7. 场景模板与简历结构

#### GET /api/scenarios
列出实习（`internship`）、校招（`campus_recruit`）、社招（`social_recruit`）三种场景模板。模板来自 `app/modules/resume_structure/scenarios.json`，服务启动时会校验，配置无效时服务不会启动。

**响应**（数组，每项）:
```json
{
  "key": "social_recruit",
  "name": "社招",
  "modules": [{"key": "basic_info", "title": "基本信息"}, {"key": "work_experience", "title": "工作经历"}],
  "type_mapping": {"internship": "work_experience", "work": "work_experience", "project": "project_experience",
                   "research": "project_experience", "campus": null, "other": "other_experience"},
  "education_detail": {"courses": false, "ranking": false},
  "guidance": {"work_experience": {"entries": "2-4", "bullets": "3-5", "focus": "业务结果、职责范围、量化指标"}}
}
```

#### GET /api/resume-structure/{user_id}?scenario=<场景键>
按场景把档案和点库组装成有序的简历模块。接口只读，不写任何文件，也不调用 LLM。

- 不传 `scenario` 时，使用档案里的 `default_scenario`。
- 模块按模板顺序排列，没有内容的模块不出现。
- 经历模块只取点库里状态为 `confirmed` 或 `locked` 的点；没有这样的点的项目不出现；项目按时间倒序排列。
- 点库里一个项目都没有时，`hints` 包含 `POINT_LIBRARY_EMPTY`，此时可以先调用迁移接口。

**响应**:
```json
{
  "user_id": "user_123",
  "scenario": "campus_recruit",
  "scenario_source": "request",
  "modules": [
    {"key": "basic_info", "title": "基本信息", "content": {"name": "张三", "phone": "", "email": ""}},
    {"key": "internship_experience", "title": "实习经历",
     "content": [{"project": {"id": "...", "name": "某公司", "type": "internship", "time": "2023.06-2023.09"},
                  "points": [{"id": "...", "line": "……", "status": "confirmed"}]}]}
  ],
  "hints": []
}
```

`scenario_source` 为 `request` 表示用的是请求里的场景，为 `default` 表示用的是档案的默认场景。

**错误**:

| 情况 | 状态码 | `code` |
|---|---|---|
| 用户 id 不合法（只允许字母、数字、`_`、`-`，最长 64 位） | 400 | `INVALID_USER_ID` |
| 没传场景，档案也没有默认场景 | 400 | `SCENARIO_REQUIRED` |
| `scenario` 取值非法 | 422 | FastAPI 默认格式 |

### 8. 经历点库（摘要）

接口在 `/api/points/{user_id}/...` 下，完整行为以 `.viberigor/specs/experience-point-library/spec.md` 为准。项目的 `type` 取 `internship`、`work`、`project`、`campus`、`research`、`other` 之一，其他值返回 422；社会实践和志愿者归入 `campus`。

#### POST /api/experience/structure

把一段经历原文经 AI 整理成项目信息和若干条经历点草稿，供导入预览编辑后保存。**调用 LLM（产生费用）**，需要配置 `FLUXCV_API_KEY`；受管理令牌保护，只做整理，不写点库或旧经历档案。

**请求体**（JSON，不允许多余字段）:
```json
{
  "raw_input": "主导校园二手平台重构……"
}
```

- `raw_input` 必填，去掉首尾空白后非空，最长 10000 字；空白、超长、缺字段、多余字段或畸形 JSON 返回 422，且不会调用 LLM。

**响应 200**:
```json
{
  "project": {
    "name": "校园二手平台",
    "organization": "某大学",
    "role": "开发者",
    "time": "2024",
    "type": "project"
  },
  "points": [
    {"line": "主导平台重构", "tags": ["Python"], "metric": "性能提升 30%"},
    {"line": "设计推荐模块", "tags": ["推荐系统"], "metric": null}
  ]
}
```

- `project.name` 非空；`type` 取 `internship`、`work`、`project`、`campus`、`research`、`other` 之一，其他值归为 `other`。
- `points` 最多 10 条，`line` 非空且不超过 2000 字；`tags` 最多 5 个、每个最多 20 字；`metric` 为空或不超过 100 字时为 `null`。空白、重复或格式不合格的单条点会被丢弃；没有有效项目或没有有效点按 `invalid_output` 失败。
- 文本中的换行和制表符折成空格，其他控制字符去掉。

**错误**:

| 情况 | 状态码 | `code` / 说明 |
|---|---|---|
| 未配置或缺少/错误管理令牌 | 503 / 401 | `ADMIN_TOKEN_NOT_CONFIGURED` / `UNAUTHORIZED` |
| 请求体校验失败 | 422 | FastAPI 默认格式，不调用 LLM |
| 没有配置 API Key | 503 | `LLM_NOT_CONFIGURED`，消息提示设置 `FLUXCV_API_KEY` |
| LLM 超时、上游出错、输出格式不对或清洗后无有效内容 | 502 | `LLM_FAILED`，`details.reason` 为 `timeout`、`upstream_error` 或 `invalid_output` |

响应和错误详情不包含 API Key 或上游原始文字；用量记录的 purpose 为 `experience_structuring`。

### 9. 按 JD 选择（简历选择）

#### POST /api/resume-selection/{user_id}
按职位描述（JD）先选经历、再在入选经历里选描述，每一项都带命中理由，并列出没被覆盖的 JD 要求。候选只来自简历结构（点库里 `confirmed` 或 `locked` 的点，且场景没有隐藏它的项目类型）。接口只读，不保存结果，不改点库。

**会调用 LLM，产生费用**：每次请求约 3 次调用（提取要求、选经历、选描述），单次调用超时 45 秒，最多尝试 2 次。需要配置 `FLUXCV_API_KEY`。

**请求体**（不允许多余字段）:
```json
{"jd_text": "职位描述原文", "scenario": "campus_recruit"}
```
- `jd_text`：必填，去掉首尾空白后不能为空，最长 10000 字符。
- `scenario`：可选；不传时用档案的 `default_scenario`。

**响应**:
```json
{
  "user_id": "user_123",
  "scenario": "campus_recruit",
  "scenario_source": "request",
  "jd_requirements": [{"id": "R1", "text": "熟练使用 SQL 做数据分析"}],
  "modules": [
    {"key": "internship_experience", "title": "实习经历",
     "projects": [{
       "project": {"id": "...", "name": "某公司", "organization": "", "role": "", "time": "2023.06-2023.09", "type": "internship"},
       "reason": "选这段经历的理由",
       "points": [{"id": "...", "line": "……", "tags": [], "metric": null,
                   "reason": "选这条描述的理由", "matched_requirements": ["R1"]}]
     }]}
  ],
  "uncovered_requirements": [{"id": "R2", "text": "……"}],
  "hints": [],
  "warnings": [{"code": "UNKNOWN_PROJECT", "message": "……"}]
}
```
- `modules` 只含经历类模块，按模板顺序；模块里的项目按时间倒序；项目内的点按与 JD 的相关性从高到低（LLM 给出的顺序）。
- `line`、`tags`、`metric` 取自点库原文，不由 LLM 改写；`id` 是点库里的真实 id。
- `reason` 和 `jd_requirements[].text` 是 LLM 生成的纯文本，最长 300 字符的理由会被截断，前端按文本渲染，不要当 HTML 或 Markdown。
- `uncovered_requirements` 由后端按最终保留的点计算，没有任何点对应的要求都在这里；后端不追问用户。
- 结果以“宁少勿多”为准：可以为空，不会为了凑数补点。

**`hints`**（不影响结果可用）:

| 码 | 含义 |
|---|---|
| `LOW_POINT_COVERAGE` | 当前场景下候选点不超过 4 条，可先补充经历点 |
| `NOTHING_SELECTED` | 没有选中任何经历，`modules` 为空，所有要求都未覆盖 |

**`warnings`**（LLM 输出里被后端丢弃的项，其余结果照常返回）:

| 码 | 含义 |
|---|---|
| `UNKNOWN_PROJECT` | 引用了不存在或未入选的项目 |
| `DUPLICATE_PROJECT` | 项目重复，保留第一次 |
| `MALFORMED_ITEM` | 条目格式不对 |
| `UNKNOWN_POINT` | 引用了不存在的点 |
| `POINT_NOT_IN_PROJECT` | 点不属于所列项目 |
| `DUPLICATE_POINT` | 点重复，保留第一次 |
| `UNKNOWN_REQUIREMENT` | 点引用了不存在的要求编号，已忽略该编号 |
| `PROJECT_WITHOUT_POINTS` | 入选项目没有可用的点，已不出现 |
| `REQUIREMENTS_TRUNCATED` | 提取的要求超过 12 条，只保留前 12 条 |

**错误**:

| 情况 | 状态码 | `code` |
|---|---|---|
| 用户 id 不合法 | 400 | `INVALID_USER_ID` |
| 没传场景，档案也没有默认场景 | 400 | `SCENARIO_REQUIRED` |
| 当前场景下没有可选的点（含点只在被场景隐藏的类型里） | 400 | `NO_CANDIDATE_POINTS` |
| `jd_text` 为空或过长、多余字段、`scenario` 取值非法 | 422 | FastAPI 默认格式 |
| 没配置 `FLUXCV_API_KEY` | 503 | `LLM_NOT_CONFIGURED` |
| LLM 调用失败 | 502 | `LLM_FAILED`，`details.reason` 为 `timeout`、`upstream_error` 或 `invalid_output` |

LLM 失败时没有降级结果，也不返回部分结果；上游的原始错误只写日志，不在响应里。

### 10. 简历快照与投递记录

把用户最终选定的点和档案模块冻结成一份简历；之后改点库或档案，不影响已保存的简历。**这组接口不调用 LLM**，也不读写点库和档案（只有"同步"会读取）。所有路径带 `user_id`，没有登录鉴权（与其他接口一致）。

状态：`draft`（草稿）→ `submitted`（已投递）；`draft` 或 `submitted` → `archived`（已淘汰/归档）。`archived` 是终点，要继续用就复制。

| 方法与路径 | 说明 | 成功状态码 |
|---|---|---|
| `POST /api/resumes/{user_id}` | 保存一份草稿 | **201** |
| `GET /api/resumes/{user_id}?status=` | 摘要列表（无 `modules`），最新保存的在前；`status` 取 `draft`/`submitted`/`archived` | 200 |
| `GET /api/resumes/{user_id}/{resume_id}` | 读取完整快照 | 200 |
| `PATCH /api/resumes/{user_id}/{resume_id}` | 只改 `title` 和 `jd`，只限草稿；只改给出的字段，不重算标题 | 200 |
| `POST /api/resumes/{user_id}/{resume_id}/submit` | 标记已投递，只限草稿；请求体可省略 | 200 |
| `POST /api/resumes/{user_id}/{resume_id}/archive` | 标记已淘汰，草稿或已投递可用；保留投递记录 | 200 |
| `POST /api/resumes/{user_id}/{resume_id}/sync` | 把草稿里已选的点同步成点库最新，只限草稿 | 200 |
| `POST /api/resumes/{user_id}/{resume_id}/copy` | 复制成一份新草稿，任何状态都可以；标题加"（副本）"，总长不超过 100 | **201** |
| `DELETE /api/resumes/{user_id}/{resume_id}` | 删除，不可恢复；返回 `{"success": true, "id": ...}` | 200 |

保存和复制返回 201（现有接口大多返回 200，这里有意不同）。

**保存请求**（`extra` 不允许）：

```json
{
  "title": "可选，默认“公司 · 岗位”，都没有则为“未命名简历”",
  "scenario": "internship | campus_recruit | social_recruit，可省略，省略时取档案的默认场景",
  "jd": {"company": "可选", "position": "可选", "text": "提供 jd 时必填，去掉首尾空白后非空，最长 10000"},
  "selection": [{"project_id": "...", "point_ids": ["...", "..."]}]
}
```

`jd` 可省略；省略时快照的 `jd.company`、`jd.position`、`jd.text` 均为空字符串。

`selection` 是前端传来的最终选择（1–50 个项目，每个 1–200 个点），后端不再自己选。`title`、`company`、`position`、`channel` 最长 100，各 id 最长 64。选中的点必须是已确认或已锁定、且属于所给项目、在该场景下可见。

**快照**：`id`、`title`、`status`、`scenario`、`jd{company,position,text}`、`modules`、`applied_to`（`{company, position, applied_at, channel}` 或 `null`）、`created_at`、`updated_at`。`modules` 的形状与简历结构接口一致：档案模块原样拷贝；经历模块里只有选中的项目和点，点只保留 `id`、`line`、`tags`、`metric`、`version`，项目只保留 `id`、`name`、`organization`、`role`、`time`、`type`。同一模块里项目和点按请求里的顺序，模块按场景模板的顺序，没有选中项目的经历模块不出现。

**标记已投递**请求体（都可省略）：`company`、`position`（默认取自 JD；两者合起来仍缺任何一个时返回 422 `APPLICATION_INCOMPLETE`）、`applied_at`（默认当前 UTC 时间；不带时区的时间按 UTC；不校验是否在未来）、`channel`。

**同步**响应：`{"resume": 快照, "unsynced_points": [...], "dropped_modules": [...]}`。只刷新已选的点：仍可用且仍属于同一项目的点，刷新 `line`、`tags`、`metric`、`version`；点被归档、删除或挪到别的项目时保留原文，列入 `unsynced_points`（`point_id`、`project_id`、`line`、`reason` 为 `moved` 或 `unavailable`）。项目的 `name`、`organization`、`role`、`time` 取最新，`type` 保持冻结。档案模块以当前档案为准，之前有、现在为空的列入 `dropped_modules`。选择、顺序和所在模块不变，点库里新增的点不会加进来。

**错误**:

| 情况 | 状态码 | `code` |
|---|---|---|
| 用户 id 不合法 | 400 | `INVALID_USER_ID` |
| 没传场景，档案也没有默认场景 | 400 | `SCENARIO_REQUIRED` |
| 选择不合法 | 400 | `INVALID_SELECTION`，`details.reason` 为 `duplicate_project`、`unknown_project`、`duplicate_point`、`unknown_point`、`point_not_in_project` |
| 简历不存在 | 404 | `RESUME_NOT_FOUND` |
| 当前状态不允许这个操作 | 409 | `RESUME_STATUS_CONFLICT`，`details` 含当前 `status` 和被拒绝的 `action` |
| 标记已投递时公司或岗位缺失 | 422 | `APPLICATION_INCOMPLETE` |
| 请求体或 `status` 筛选取值非法、多余字段 | 422 | FastAPI 默认格式 |

错误里回显的 id 最多 64 个字符。简历存放在 `DATA_DIR/resumes/{user_id}.json`；**删除用户（`DELETE /api/profile/{user_id}`）会连带删除该用户的全部简历**，点库的删除失败不会跳过简历的删除。单进程部署的假设与点库相同；没有数量上限和分页。

### 11. 简历导出（协议文本与纯文本）

#### GET /api/resumes/{user_id}/{resume_id}/export?format=markup|text

由已保存的简历快照现生成一份文本。**只读，不存储，不调用 LLM，不需要 API Key**；只依据快照里冻结的内容，不读点库和档案，所以同一份简历每次导出的结果逐字相同，点库和档案之后怎么改都不影响。任何状态（草稿、已投递、已淘汰）的简历都可以导出。

**响应**: `{"resume_id": "...", "format": "markup", "content": "..."}`

**协议文本（`format=markup`）**：类 Markdown，内容与排版解耦，可交给渲染或编辑。

```markdown
---
name: 张明
target: 数据分析实习生
contact: { phone: "13800138001", email: "zhangming@pku.edu.cn" }
---

## 教育背景

### 北京大学 · 计算机科学与技术（硕士）｜2021.09-2024.06
- GPA：3.9/4.0

## 实习经历

### 阿里巴巴 · 算法实习生｜2023.06-2023.09  <!-- tags: #机器学习 #Python -->
- 负责用户行为数据的清洗和特征工程，处理日均千万级数据
- 参与推荐系统算法优化项目

## 专业技能

SQL、Python
```

- front matter：`name` 取基本信息的姓名，`target` 取简历 JD 的岗位，`contact` 是电话和邮箱；没有值的不写。`name`、`target` 只含字母数字、汉字、空格和 `.·()（）/+-_` 时写裸值，否则写成双引号字符串。
- 每个模块是一个二级标题，顺序与快照一致；基本信息只进 front matter，不单独成段。
- 经历项目是三级标题，`标题｜时间`，标题是去重后的组织和项目名再加角色；标题行末尾的注释里是该项目下各点标签（去重、按首次出现的顺序）。点逐条列出，文字就是冻结的原文，**不拼接量化结果 `metric`**。
- 教育、求职意向、自我评价、技能（一行，用“、”连接）、证书、荣誉各有固定写法，没有的模块不出现。

**纯文本（`format=text`，便于机器解析）**：内容和顺序与协议文本一致，但没有 `#`、`---`、`<!-- -->` 和标签；第一行是姓名，其后是目标岗位、电话、邮箱，模块标题和项目标题各占一行，条目用 `- `。

**用户内容的净化**：为了保证协议结构不被用户内容破坏或伪造，输出前会净化所有来自快照的文字：换行折成一个空格；`<!--` 换成 `&lt;!--`；标题里的全角分隔符 `｜` 在内容中换成半角 `|`；单独成行的文字若以 `#`、`-`、`+`、`*`、`>`、`\` 开头，行首加一个反斜杠；标签里的空白折成 `-`，`--` 压成 `-`。**这是净化，不是可逆编码**：极少见字符会被改动，不承诺字节还原。

**错误**:

| 情况 | 状态码 | `code` |
|---|---|---|
| 用户 id 不合法 | 400 | `INVALID_USER_ID` |
| 简历不存在 | 404 | `RESUME_NOT_FOUND` |
| 没有 `format` 或取值不是 `markup`、`text` | 422 | FastAPI 默认格式 |

### 12. Gap 补点追问

对简历选点（第 9 节）返回的 `uncovered_requirements`（没被点库覆盖的 JD 要求），由 AI 追问用户，再把回答整理成补点草稿，**存进点库作为建议（`suggested`、来源 `ai`）**。两个接口都**调用 LLM（每次一次，产生费用）**，需要配置 API Key；**服务端不保存对话**，多轮由前端把之前的问答放进 `history` 再调。

#### POST /api/gap-fill/{user_id}/questions

针对一条要求，给出 2 到 3 个追问（AI 给得更多时取前 3 个；合格的不足 2 个，或 `answer` 里信息不够却没有追问，都返回 502 `LLM_FAILED`，`details.reason` 为 `invalid_output`）。只读，不写任何文件。

**请求**: `{"requirement": "有数据分析经验", "project_id": "...", "jd_text": "（可选）"}`

**响应 200**: `{"requirement": "...", "project_id": "...", "questions": ["...", "..."]}`

#### POST /api/gap-fill/{user_id}/answer

**请求**: `{"requirement", "project_id", "jd_text?", "answer": "我带了 3 个人，转化率提升 30%", "history": [{"question": "...", "answer": "..."}]}`，`history` 最多 6 轮，可省略。

**响应 200**，`status` 有两种：

- `proposed`：信息够了，`points` 是**刚存进点库**的 1 到 3 条点（`status` 为 `suggested`、`source` 为 `ai`、属于请求里的项目、`metric` 为空）。
- `need_more`：`follow_up` 是下一个追问，**什么都没存**。

两种都带 `warnings: [{"code", "message"}]`，说明哪些草稿被丢弃。

| `warnings.code` | 含义 |
|---|---|
| `UNGROUNDED_NUMBER` | 草稿里有你没说过的数字，整条丢弃 |
| `DUPLICATE_LINE` | 与前面的草稿，或与该项目已有的点（任何状态）重复，已跳过 |
| `EMPTY_LINE`、`LINE_TOO_LONG`、`MALFORMED_DRAFT` | 草稿是空的、超过 200 字、或不是预期的格式 |
| `TOO_MANY_DRAFTS` | 草稿多于 3 条，只保留前 3 条 |
| `NO_DRAFTS` | AI 说信息够了却没给草稿 |
| `MORE_WARNINGS` | 告警最多列 10 条，其余合并成这一条 |

草稿全部不合格时返回 `need_more`，`follow_up` 是后端固定的追问文字。

**建议点要用户确认才生效**：新点是 `suggested`，不参与简历结构、选点、快照和导出；用点库的确认接口（`POST /api/points/{user_id}/{point_id}/status`，`action: confirm`）确认后才会出现在简历里，不要的可以归档或删除。已有的点不会被修改。

**防编造规则**（后端检查，不依赖 AI 的自觉）：

- 草稿和标签里出现的每个数字，必须出现在你自己的话里——本轮的 `answer` 和 `history` 里的 `answer`；AI 的追问、要求、JD、项目信息里的数字不算。比较前会把全角数字转成半角、去掉零宽字符、去掉千分位逗号（`1,200` 等于 `1200`）、忽略前导零和小数末尾的零（`1.50` 等于 `1.5`）；`2024.06-2024.09` 这样的"年.月"写法，两段也各算一个数，普通小数（如 `12.5`）的小数部分不单独算。
- 草稿里的小数（如 `2024.06`）在你的话里没写成小数时会被丢弃；非 ASCII 的数字（如阿拉伯-印度数字）无法核对，也会被丢弃。
- 标签含不在你话里的数字时只丢该标签，草稿保留。
- **已知限制**：不检查中文数字（"三个人"，草稿写"3 人"会被当成编造，补一句阿拉伯数字即可），也检查不了非数字的编造（例如"主导了某某项目"）——这靠提示词和"建议点要你确认"兜底；单词里的数字（如 `B2B` 的 2）也算数字。

草稿的 `line` 换行和制表符折成空格、其他控制字符去掉，不超过 200 字；标签最多 5 个、每个最多 20 字；重复的比较时折叠空白、忽略大小写。

**请求校验**：`requirement` 不超过 200 字，`answer` 和 `history[].answer` 不超过 2000 字，`history[].question` 不超过 500 字，`jd_text` 不超过 10000 字；都不能是空白；`jd_text` 不传或为 `null` 表示没有，传空白字符串报错；多余字段报错。

**错误**（均在调用 LLM 之前，除 LLM 相关的）:

| 情况 | 状态码 | `code` |
|---|---|---|
| 请求体不合格（空白、超长、多余字段、`history` 超过 6 轮） | 422 | FastAPI 默认格式 |
| 用户 id 不合法（请求体合法时） | 400 | `INVALID_USER_ID` |
| 项目不存在（包括 LLM 调用期间被删除） | 404 | `PROJECT_NOT_FOUND` |
| 没有配置 API Key | 503 | `LLM_NOT_CONFIGURED` |
| LLM 超时、上游出错、输出格式不对 | 502 | `LLM_FAILED`（`details.reason` 是失败类别，不回显上游的原始文字） |

注意：请求体校验（422）在用户 id 校验（400）之前，所以用户 id 和请求体都不合法时返回 422。任何失败都不写点库。

## 13. 模型配置与大模型调用

所有大模型调用经过统一网关 `app/services/llm_gateway.py`。API 密钥和端点保存在服务端 `.env`（路径可用进程环境变量 `FLUXCV_ENV_FILE` 覆盖，默认 `backend/.env`），接口响应、错误详情、日志和用量记录不返回或记录密钥。

以下配置接口受管理令牌保护（见“鉴权（管理令牌）”）：未配置令牌返回 503 `ADMIN_TOKEN_NOT_CONFIGURED`，缺失或错误令牌返回 401 `UNAUTHORIZED`。

#### GET /api/config

返回 `{success, config: {base_url, default_model, instructor_model, has_api_key}}`。`has_api_key` 只是布尔值，不返回密钥。

#### POST /api/config

保存模型配置，写入 `.env`（只更新对应变量行，其他行与注释保留）并同步运行时设置、重置已缓存的 LLM 客户端，立即生效，无需重启。

请求体字段：

| 字段 | 必填 | 说明 |
|---|---|---|
| `default_model` | 是 | 模型名，需匹配 `^[A-Za-z0-9._:/\-]{1,100}$` |
| `instructor_model` | 否 | 模型名，规则同上；省略或 `null` 时不改写 `.env` 的 `INSTRUCTOR_MODEL` 行，运行时回退 `default_model`；空串非法 |
| `api_key` | 否 | 去除首尾空白后保存；空白或 `null` 视为未提供，不覆盖也不清除已有密钥；仅允许单行、无内部空白、长度不超过 4096 |
| `base_url` | 否 | 省略或 `null` 保持原值；显式值须为 `http`/`https`、含主机、无用户名密码、无空白/控制字符、长度不超过 2048 |

成功响应：`{success: true, message: "配置已保存，立即生效", config: {...}}`（`config` 与 `GET /api/config` 同形）。
保存失败（如写盘错误）返回 HTTP 200 与 `{success: false, message: "保存配置失败"}`，不返回异常原文，原 `.env` 与运行时保持不变。

#### DELETE /api/config/api-key

无请求体，幂等清除已保存的密钥。有效（键名允许两侧空白、重复行全部处理）及注释的 `FLUXCV_API_KEY=` 行改写为空值（注释行保留 `#`）；不存在时追加 `FLUXCV_API_KEY=`。同时清空运行时 `settings` 与进程环境变量中的密钥并重置客户端缓存；`base_url`、模型名与其他 `.env` 行保留。

成功响应：`{success: true, message: "API 密钥已清除", config: {...}}`。清除失败返回 HTTP 200 与 `{success: false, message: "清除 API 密钥失败"}`，不返回异常原文。

#### POST /api/test-connection

请求体可省略（兼容旧的空请求体调用）；提供时接受以下可选字段：

| 字段 | 说明 |
|---|---|
| `api_key` | 可选；空白视为未提供；非空时去除首尾空白，校验规则同保存接口 |
| `base_url` | 可选；校验规则同保存接口；显式 `""` 或空白非法 |
| `model` | 可选；模型名规则同上；显式空串非法 |

未提供或为 `null` 的字段回退服务器当前配置。任一字段提供有效临时值时，本次使用一次性客户端（不重试、30 秒超时、连接测试用途），不修改 `.env`、`settings` 或客户端缓存，测试后关闭客户端；临时密钥及非 `sk-` 形态的任意密钥不会出现在响应、错误详情、日志或用量记录中。

响应为 `{success, timestamp, config: {base_url, model}, error, response?, model_used?, error_type?}`。未配置密钥时 `success` 为 `false`，`error` 为“未提供 API 密钥”；失败提示为固定中文文案（如“API 密钥无效或已过期”“连接超时，请检查 API 端点是否正确”等），不回显密钥。

#### 请求校验错误

`POST /api/config` 与 `POST /api/test-connection` 的请求校验失败（包括畸形 JSON、缺少必填字段、非法字段）统一返回 422，响应体为：

```json
{"status": "error", "code": "HTTP_ERROR", "message": "..."}
```

`message` 为固定中文消息，不包含 `detail` 或提交的输入值：密钥非法为“API 密钥格式无效”，Base URL 非法为“API 端点格式无效”，模型名非法或缺少 `default_model` 为“模型名称格式无效”，其余校验错误为“请求参数无效”。

#### 用途表与用量

每次调用声明一个用途，超时、最多尝试次数和温度取自用途表。可用环境变量覆盖：`LLM_PURPOSE_<用途>_TIMEOUT`、`LLM_PURPOSE_<用途>_MAX_ATTEMPTS`、`LLM_PURPOSE_<用途>_TEMPERATURE`（用途名大写，如 `LLM_PURPOSE_RESUME_SELECTION_TIMEOUT`）。非法值启动时拒绝。

| 用途 | 模型 | 超时 | 最多尝试 | 温度 |
|---|---|---|---|---|
| resume_selection | INSTRUCTOR_MODEL | 45 秒 | 2 | 0.2 |
| gap_fill | INSTRUCTOR_MODEL | 45 秒 | 2 | 0.2 |
| point_tagging | INSTRUCTOR_MODEL | 120 秒 | 2 | 0.2 |
| experience_structuring | INSTRUCTOR_MODEL | 120 秒 | 3 | 0.2 |
| jd_analysis | INSTRUCTOR_MODEL | 120 秒 | 3 | 0.2 |
| gap_star | INSTRUCTOR_MODEL | 120 秒 | 3 | 0.2 |
| semantic_match | DEFAULT_MODEL | 45 秒 | 1 | 0.1 |
| resume_tailor | DEFAULT_MODEL | 120 秒 | 1 | 0.3 |
| optimization | DEFAULT_MODEL | 120 秒 | 1 | 0.3 |
| connection_test | DEFAULT_MODEL | 30 秒 | 1 | 0 |

每次调用追加一行到 `DATA_DIR/llm_usage.jsonl`：时间、用途、模型、尝试次数、结果（`ok`、`timeout`、`cancelled`、`upstream_error`、`invalid_output`、`not_configured`）、token 数，以及 token 数是否为估算。文件不含提示词、回答或密钥，已加入 `.gitignore`。

## 14. 标签词表

标签词表是随代码发布的产品数据：能力域按企业招聘的职能大类划分（11 类），每个标签（技能或工具）挂在一个能力域下，并可有别名。点库的标签写入经过归一：别名和大小写、空白变体归为标准标签；词表外的标签不保存到点上，记入该用户的**待归位**清单，由用户处理。

所有接口在 `/api/tags` 下。用户 id 规则同点库（`INVALID_USER_ID`，400）。

### 14.1 查询内置词表

`GET /api/tags/vocabulary`

```json
{
  "version": 2,
  "domains": [{"id": "tech", "name": "技术研发"}],
  "tags": [{"name": "数据分析", "domain": "data", "kind": "skill", "aliases": ["数据驱动"]}]
}
```

`kind` 为 `skill`（技能）或 `tool`（工具）。

### 14.2 查询用户的自定义标签与待归位清单

`GET /api/tags/{user_id}`

```json
{
  "custom": [{"name": "内部工具", "domain": "tech"}],
  "pending": [{"raw": "区块链", "point_count": 2}]
}
```

`pending.point_count` 为仍关联该原始标签的点数。用户从未写入过点库时返回空列表（200）。

### 14.3 新增自定义标签

`POST /api/tags/{user_id}/custom`，请求体 `{"name": "内部工具", "domain": "tech"}`

- `domain` 必须是内置能力域 id，否则 422 `UNKNOWN_DOMAIN`。
- `name` 归一后与标准标签或别名相同，409 `TAG_CONFLICT`。
- 同名、同能力域的重复提交返回 200（幂等）；同名、不同能力域返回 409 `TAG_CONFLICT`。

响应：`{"name": "内部工具", "domain": "tech"}`。自定义标签参与归一和检索，不进入内置词表。

### 14.4 处理待归位标签

`POST /api/tags/{user_id}/pending/{raw}/resolve`，请求体 `{"target": "Python"}`

`raw` 可以含斜杠（如 `CI/CD`），调用时需要做 URL 编码，斜杠编码为 `%2F`。

- `target` 必须是标准标签、别名（解析为标准标签）或该用户的自定义标签，否则 422 `UNKNOWN_TAG`。
- `raw` 不在待归位清单中：404 `PENDING_NOT_FOUND`。
- 对关联的每个点：加入 `target`（去重），版本号加 1，历史操作为 `tag_resolve`。已归档的点跳过。之后该原始标签从清单中移除。

响应：`{"success": true}`

### 14.5 标签迁移：预览

`POST /api/tags/{user_id}/migration/preview`

只计算计划，不写任何文件。归档点不参与迁移。

```json
{
  "fingerprint": "sha256 十六进制串",
  "tags": [
    {"raw": "数据驱动", "result": "mapped", "to": "数据分析", "point_count": 1},
    {"raw": "Python", "result": "standard", "to": "Python", "point_count": 9},
    {"raw": "区块链", "result": "pending", "to": null, "point_count": 1}
  ],
  "mapped": [{"point_id": "…", "from": ["数据驱动", "区块链"], "to": ["数据分析"]}],
  "pending": [{"raw": "区块链", "point_ids": ["…"]}],
  "unchanged": 9
}
```

`tags` 按原始标签给出结果：`standard`（已是标准标签或自定义标签）、`mapped`（映射到标准标签）、`pending`（进入待归位），并统计受影响的点数。`mapped` 列出标签有变化的点（包括因未知标签被移走的点）；`pending` 按原始标签汇总。`fingerprint` 由点的内容、自定义标签和待归位清单计算，不含时间戳和历史。

### 14.6 标签迁移：确认

`POST /api/tags/{user_id}/migration/confirm`，请求体 `{"fingerprint": "…"}`

- 指纹与当前数据不一致：409 `STALE_PLAN`，不写入，需重新预览。
- 没有需要迁移的内容：返回 `{"migrated_points": 0, "pending_tags": 0, "backup": null}`，不写入。
- 有内容需要迁移：先把点库文件复制到 `DATA_DIR/point_library/backups/{user_id}-{UTC 时间}.json`。备份失败返回 500 `BACKUP_FAILED`，不写入任何内容。备份成功后，被映射的点版本号加 1，历史操作为 `tag_migration`，历史保留迁移前的标签；待归位写入清单。

响应：`{"migrated_points": 1, "pending_tags": 1, "backup": "user_demo_001-20261215T024459701964Z.json"}`

回滚某个用户的迁移：把备份文件覆盖回 `DATA_DIR/point_library/{user_id}.json`。

### 有意的行为变化（相对点库接口）

- 点库写入（新建、修改、AI 建议、回滚、旧经历迁移）时，词表外的标签不再保存在点的 `tags` 中，而是进入待归位清单。接口的请求和响应结构不变。
- 点库的标签过滤（`tag` 参数）先经过归一，别名可以命中标准标签。
- 旧数据文件不会被改动，直到用户确认迁移。

### 错误码汇总

| 错误码 | HTTP | 场景 |
|---|---|---|
| `INVALID_USER_ID` | 400 | 用户 id 不合法 |
| `UNKNOWN_DOMAIN` | 422 | 自定义标签的能力域不存在 |
| `UNKNOWN_TAG` | 422 | 待归位处理的目标不是已知标签 |
| `TAG_CONFLICT` | 409 | 自定义标签与标准标签、别名或其他能力域的自定义标签冲突 |
| `PENDING_NOT_FOUND` | 404 | 原始标签不在待归位清单中 |
| `STALE_PLAN` | 409 | 迁移指纹与当前数据不一致 |
| `BACKUP_FAILED` | 500 | 迁移前备份失败 |

## 环境变量配置

创建 `.env` 文件：

```env
# OpenAI API Configuration
OPENAI_KEY=your_openai_api_key_here
OPENAI_BASE_URL=https://api.openai.com/v1

# Supabase Configuration (可选)
SUPABASE_URL=your_supabase_url
SUPABASE_KEY=your_supabase_anon_key
SUPABASE_SERVICE_KEY=your_supabase_service_key

# Application Settings
APP_ENV=development
DEBUG=true
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
PORT=8000
```

## 启动服务

```bash
# 使用默认端口 8000
python main.py

# 使用自定义端口
set PORT=8001
python main.py
```

## 技术栈

- **框架**: FastAPI
- **AI**: OpenAI GPT-4o / GPT-4o-mini
- **结构化输出**: Instructor (Pydantic)
- **数据库**: Supabase (PostgreSQL) - 可选，默认使用内存存储
- **PDF 生成**: Playwright

## 数据模型

### STAR 经历结构
```json
{
  "situation": "背景/情境",
  "task": "任务/目标",
  "action": "行动/措施",
  "result": "结果/成果",
  "tags": ["技能标签1", "技能标签2"]
}
```

### 经历条目
```json
{
  "id": "uuid",
  "type": "internship|project|campus|other",
  "company": "公司名称",
  "role": "职位",
  "time": "2024.06 - 2024.09",
  "raw_input": "用户原始输入",
  "refined_content": { /* STAR结构 */ },
  "tags": ["标签1", "标签2"]
}
```
