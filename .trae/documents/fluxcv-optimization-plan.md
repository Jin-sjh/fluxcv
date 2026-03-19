# fluxCV 项目优化整合计划

## 概述

本计划旨在整合前端和后端的优化内容，简化项目结构，提升用户体验和匹配准确度。

---

## 一、前端优化

### 1.1 信息库整合

**目标**：将分散的信息录入整合为统一入口，用户可在同一页面完成"填信息 + 输JD + 生成简历"。

**已完成**：
- ✅ 创建 `ProfilePanel` 组件 (`frontend/src/components/profile-panel.tsx`)
- ✅ 将 `ProfilePanel` 整合到 `/resume` 页面

**待优化**：
- [ ] 添加自动保存功能，数据变化时自动同步到后端
- [ ] 优化表单验证逻辑，提供更友好的错误提示
- [ ] 添加从现有简历导入功能

### 1.2 页面流程简化

**当前流程**：
```
/onboarding (4步录入) → /resume (输入JD) → 生成简历
```

**优化后流程**：
```
/resume (展开信息库填写 + 输入JD) → 生成简历
```

**待优化**：
- [ ] 将 `/onboarding` 页面重定向到 `/resume`，或简化为引导页
- [ ] 更新首页的"开始体验"按钮链接

---

## 二、后端优化

### 2.1 匹配算法增强

**目标**：实现混合匹配策略，提高JD与经历的匹配准确度。

**已完成**：
- ✅ 创建 `enhanced_matcher.py` 增强版匹配器
- ✅ 更新 `matcher.py` 支持增强模式

**匹配策略**：
```
综合得分 = 关键词匹配(40%) + 语义相似度(40%) + 经历相关性(20%)
```

**权重机制**：
| 关键词类型 | 权重 |
|-----------|------|
| 硬技能 | 1.5x |
| 软素质 | 1.2x |
| 普通关键词 | 1.0x |

**待优化**：
- [ ] 添加匹配结果缓存，避免重复计算
- [ ] 优化语义相似度计算的 prompt 设计
- [ ] 添加匹配解释功能，告诉用户为什么推荐这段经历

### 2.2 路由结构精简

**已完成**：
- ✅ 删除重复的路由文件 (`routes/jd.py`, `routes/profile.py`, `routes/resume.py`)
- ✅ 更新 `routes/__init__.py` 使用模块化路由

**当前结构**：
```
backend/app/routes/
├── __init__.py          # 主路由入口
├── chat.py              # 聊天API
├── config.py            # 配置API
├── optimization.py      # 优化API
├── data_entry/          # 数据录入模块
│   ├── profile.py
│   └── experience.py
└── resume_gen/          # 简历生成模块
    ├── jd.py
    ├── match.py
    ├── resume.py
    └── gap.py
```

---

## 三、实施步骤

### 阶段一：前端完善（优先级：高）

1. **添加自动保存功能**
   - 在 `ProfilePanel` 组件中添加防抖保存
   - 数据变化后 500ms 自动保存到后端
   - 显示保存状态指示器

2. **优化表单验证**
   - 添加字段级别的验证提示
   - 必填字段标记
   - 实时验证反馈

3. **简化 onboarding 页面**
   - 选项A：重定向到 `/resume`
   - 选项B：简化为引导页，引导用户到 `/resume`

### 阶段二：后端完善（优先级：高）

1. **匹配结果缓存**
   - 添加 Redis 或内存缓存
   - 缓存 JD 分析结果
   - 缓存匹配得分

2. **优化语义匹配 Prompt**
   - 精简 prompt 内容
   - 提高响应速度
   - 降低 token 消耗

3. **添加匹配解释**
   - 在匹配结果中返回解释文本
   - 前端展示匹配原因

### 阶段三：测试验证（优先级：中）

1. **前端测试**
   - 测试 ProfilePanel 各项功能
   - 测试数据保存和加载
   - 测试页面跳转流程

2. **后端测试**
   - 测试增强匹配算法
   - 测试路由接口
   - 测试边界情况

---

## 四、预期效果

| 指标 | 优化前 | 优化后 |
|------|--------|--------|
| 信息录入步骤 | 4步 | 1步（单页） |
| 页面跳转次数 | 3次+ | 1次 |
| JD-经历匹配方式 | 简单关键词 | 混合智能匹配 |
| 匹配准确度 | 基础 | 显著提升 |
| 用户操作效率 | 较低 | 显著提升 |
| 代码重复度 | 较高 | 已清理 |

---

## 五、文件变更清单

### 新增文件
- `frontend/src/components/profile-panel.tsx` - 个人信息库组件
- `backend/app/modules/resume_gen/enhanced_matcher.py` - 增强版匹配器

### 修改文件
- `frontend/src/app/resume/page.tsx` - 整合 ProfilePanel
- `backend/app/modules/resume_gen/matcher.py` - 支持增强模式
- `backend/app/routes/__init__.py` - 更新路由引用

### 删除文件
- `backend/app/routes/jd.py` - 重复路由
- `backend/app/routes/profile.py` - 重复路由
- `backend/app/routes/resume.py` - 重复路由
