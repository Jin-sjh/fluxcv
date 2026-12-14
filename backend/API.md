# fluxCV 后端 API 文档

## 服务信息

- **服务地址**: http://localhost:8000
- **API 文档**: http://localhost:8000/docs (Swagger UI)
- **健康检查**: http://localhost:8000/health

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
