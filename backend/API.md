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
获取用户资料。

**响应**:
```json
{
  "user_id": "user_123",
  "name": "张三",
  "phone": "138****8888",
  "email": "zhangsan@email.com",
  "education": {
    "school": "某某大学",
    "major": "计算机科学与技术",
    "degree": "本科",
    "time": "2021.09 - 2025.06"
  },
  "experiences": [...],
  "skills": ["数据分析", "SQL", "Excel"]
}
```

#### POST /api/profile/{user_id}
更新用户资料。

#### POST /api/profile/{user_id}/experiences
添加经历。

#### DELETE /api/profile/{user_id}/experiences/{experience_id}
删除经历。

## 环境变量配置

创建 `.env` 文件：

```env
# OpenAI API Configuration
<<<<<<< HEAD
OPENAI_KEY=your_openai_api_key_here
=======
OPENAI_API_KEY=your_openai_api_key_here
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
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
