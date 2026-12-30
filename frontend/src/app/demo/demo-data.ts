/**
 * 演示模式只读预置数据（变更 user-center-demo）。
 *
 * 数据蓝本来自 fluxcv-demo.html 的脱敏演示账号 user_demo_showcase，
 * 全部整理为带类型的只读常量与固定 id / 时间戳；不依赖后端，
 * 不导入 apiClient，不读写 localStorage / sessionStorage。
 */

export interface DemoUser {
  userId: string;
  username: string;
}

export const DEMO_USER: DemoUser = {
  userId: "user_demo_showcase",
  username: "demo",
};

export interface DemoEducation {
  school: string;
  major: string;
  degree: string;
  time: string;
  gpa: string;
  ranking: string;
  courses: readonly string[];
}

export interface DemoProfile {
  userId: string;
  name: string;
  phone: string;
  email: string;
  education: readonly DemoEducation[];
  skills: readonly string[];
  honors: readonly string[];
  jobIntention: {
    positions: readonly string[];
    cities: readonly string[];
  };
  certificates: readonly { name: string; detail: string }[];
  selfEvaluation: string;
}

export const DEMO_PROFILE: DemoProfile = {
  userId: DEMO_USER.userId,
  name: "张明",
  phone: "13800138001",
  email: "zhangming@nju.edu.cn",
  education: [
    {
      school: "南京大学",
      major: "计算机科学与技术",
      degree: "硕士",
      time: "2023.09-2026.06",
      gpa: "3.86/4.0",
      ranking: "前 5%",
      courses: ["机器学习", "深度学习", "自然语言处理", "凸优化"],
    },
    {
      school: "东南大学",
      major: "软件工程",
      degree: "本科",
      time: "2019.09-2023.06",
      gpa: "3.72/4.0",
      ranking: "",
      courses: [],
    },
  ],
  skills: [
    "Python",
    "C++",
    "SQL",
    "PyTorch",
    "TensorFlow",
    "Spark",
    "Airflow",
    "推荐系统",
    "图神经网络",
    "自然语言处理",
    "特征工程",
    "A/B 实验",
    "知识图谱",
  ],
  honors: [
    "2024 年国家奖学金",
    "2023 年 ACM-ICPC 亚洲区域赛银奖",
    "2022 年全国大学生数学建模竞赛一等奖",
    "优秀毕业设计",
  ],
  jobIntention: {
    positions: ["算法工程师", "推荐算法工程师", "机器学习工程师"],
    cities: ["北京", "上海", "杭州", "南京"],
  },
  certificates: [
    { name: "英语六级", detail: "612 分" },
    { name: "普通话", detail: "二级甲等" },
    { name: "CCF CSP 软件能力认证", detail: "340 分" },
  ],
  selfEvaluation:
    "自驱力强，习惯用数据与实验验证结论；两段实习均完整参与需求评审、方案设计、上线放量与复盘。团队协作中主动补位，能承担跨部门沟通与文档沉淀工作。",
};

export type DemoProjectType = "internship" | "project" | "campus";

export const DEMO_PROJECT_TYPE_LABELS: Record<DemoProjectType, string> = {
  internship: "实习",
  project: "项目",
  campus: "校园",
};

export interface DemoProject {
  id: string;
  name: string;
  organization: string;
  role: string;
  time: string;
  type: DemoProjectType;
  createdAt: string;
  updatedAt: string;
}

const DEMO_TIMESTAMP = "2026-12-21T07:52:03Z";

function project(
  id: string,
  name: string,
  organization: string,
  role: string,
  time: string,
  type: DemoProjectType
): DemoProject {
  return {
    id,
    name,
    organization,
    role,
    time,
    type,
    createdAt: DEMO_TIMESTAMP,
    updatedAt: DEMO_TIMESTAMP,
  };
}

export const DEMO_PROJECTS: readonly DemoProject[] = [
  project("p-bytedance", "抖音电商推荐算法", "字节跳动", "算法实习生", "2025.05-2025.09", "internship"),
  project("p-meituan", "到店商家智能客服", "美团", "算法实习生", "2024.06-2024.09", "internship"),
  project(
    "p-grid",
    "电网设备缺陷知识图谱（一期）",
    "校企联合项目",
    "算法负责人",
    "2024.03-2025.01",
    "project"
  ),
  project("p-alibaba", "推荐系统召回优化", "阿里巴巴", "算法实习生", "2022.06-2022.09", "internship"),
  project(
    "p-growth",
    "电商用户增长分析平台",
    "某电商平台",
    "数据分析实习生",
    "2023.09-2024.01",
    "project"
  ),
  project(
    "p-campus",
    "算法竞赛与开源项目",
    "南京大学",
    "队长 / 个人维护",
    "2021.09-2023.06",
    "campus"
  ),
];

export type DemoPointStatus = "confirmed" | "draft" | "suggested";
export type DemoPointSource = "human" | "ai";

export interface DemoPoint {
  id: string;
  projectId: string;
  line: string;
  tags: readonly string[];
  metric: string | null;
  status: DemoPointStatus;
  source: DemoPointSource;
  createdAt: string;
  updatedAt: string;
}

function point(
  id: string,
  projectId: string,
  line: string,
  tags: readonly string[],
  metric: string | null = null,
  status: DemoPointStatus = "confirmed",
  source: DemoPointSource = "human"
): DemoPoint {
  return {
    id,
    projectId,
    line,
    tags,
    metric,
    status,
    source,
    createdAt: DEMO_TIMESTAMP,
    updatedAt: DEMO_TIMESTAMP,
  };
}

export const DEMO_POINTS: readonly DemoPoint[] = [
  point(
    "pt-01",
    "p-bytedance",
    "负责抖音电商首页猜你喜欢频道的精排特征迭代，构建用户实时兴趣序列特征",
    ["推荐系统", "Python"],
    "线上 CTR 相对提升 3.2%"
  ),
  point(
    "pt-02",
    "p-bytedance",
    "引入时间衰减注意力机制优化长序列建模，采用灰度放量上线避免全量回退风险",
    ["深度学习"],
    "人均时长提升 1.8%"
  ),
  point(
    "pt-03",
    "p-bytedance",
    "完整参与需求评审、方案设计、上线放量与复盘的算法迭代全流程",
    []
  ),
  point(
    "pt-04",
    "p-meituan",
    "基于意图识别构建知识库检索增强方案，补充 2.4 万条高频问答样本",
    ["自然语言处理"],
    "一次解决率从 61% 提升至 74%"
  ),
  point(
    "pt-05",
    "p-meituan",
    "引入难负例挖掘优化检索排序，缓解同义问法混淆问题",
    ["机器学习"],
    "人工转接率下降 13 个百分点"
  ),
  point("pt-06", "p-meituan", "与业务方协作完成客服知识库梳理与标注规范制定", ["团队协作"]),
  point(
    "pt-07",
    "p-grid",
    "设计实体关系联合抽取与图谱推理的双通道缺陷定级方案，规则与模型互补",
    [],
    "缺陷定级准确率 89.5%"
  ),
  point(
    "pt-08",
    "p-grid",
    "把非结构化巡检记录转化为结构化图谱数据，并落地在线推理服务",
    [],
    "单条记录处理耗时从 6 分钟降至 40 秒"
  ),
  point(
    "pt-09",
    "p-alibaba",
    "负责用户行为数据清洗与特征工程，处理日均千万级数据",
    [],
    "日均千万级数据处理"
  ),
  point(
    "pt-10",
    "p-alibaba",
    "参与召回模型优化，引入深度学习模型替换规则召回提升召回效果",
    ["深度学习", "推荐系统"],
    "召回率提升 15%"
  ),
  point("pt-11", "p-alibaba", "编写推荐算法技术文档与实验报告，沉淀团队实验方法论", []),
  point(
    "pt-12",
    "p-growth",
    "负责用户行为数据分析，搭建留存漏斗看板并输出周报",
    ["数据分析", "SQL"],
    "转化率提升 8%"
  ),
  point(
    "pt-13",
    "p-growth",
    "基于 Python 清洗千万级埋点数据，构建 12 个用户分群特征体系",
    ["Python"],
    "处理耗时从 2 小时降至 15 分钟"
  ),
  point(
    "pt-14",
    "p-campus",
    "带队参加 ACM-ICPC 与全国大学生数学建模竞赛并获奖",
    ["团队协作"],
    "ACM 亚洲区域赛银奖"
  ),
  point(
    "pt-15",
    "p-campus",
    "维护个人开源项目并持续迭代，积累工程化与社区协作经验",
    [],
    "GitHub 1.2k Star"
  ),
  point("pt-16", "p-campus", "参加 Kaggle 文本匹配赛题，实践文本匹配与排序模型", [], "赛题铜牌"),
  point(
    "pt-17",
    "p-bytedance",
    "整理精排特征平台的特征质量监控方案，补充特征 freshness 指标",
    ["特征工程"],
    null,
    "draft",
    "human"
  ),
  point(
    "pt-18",
    "p-bytedance",
    "针对长序列行为建模设计负采样策略，降低训练成本",
    ["深度学习"],
    "训练耗时降低 35%",
    "suggested",
    "ai"
  ),
];

export const DEMO_JD = {
  company: "字节跳动",
  position: "算法工程师（推荐方向）",
  text:
    "负责抖音电商推荐算法研发：用户行为建模、精排召回模型迭代、特征工程与线上 A/B 实验。要求熟悉机器学习与深度学习基础，熟练使用 Python 与主流深度学习框架，有大规模推荐系统或 NLP 落地经验者优先，具备良好的数据敏感度与工程实现能力。",
} as const;

export const DEMO_JD_RECOMMENDED_POINT_IDS = ["pt-01", "pt-02"] as const;

export const DEMO_JD_MATCH = {
  requirements: [
    { id: "req-1", text: "用户行为建模与精排召回模型迭代" },
    { id: "req-2", text: "特征工程与线上 A/B 实验" },
    { id: "req-3", text: "熟练使用 Python 与主流深度学习框架" },
    { id: "req-4", text: "大规模推荐系统或 NLP 落地经验" },
  ],
  recommended: [
    {
      pointId: "pt-01",
      reason: "直接命中「抖音电商精排特征迭代」与「用户行为建模」要求，且有 CTR 量化结果。",
      matchedRequirements: ["req-1", "req-2"],
    },
    {
      pointId: "pt-02",
      reason: "命中「长序列建模」与「深度学习框架」，灰度放量体现线上 A/B 实验能力。",
      matchedRequirements: ["req-1", "req-3"],
    },
  ],
} as const;

export const DEMO_JD_BRING_IN_MESSAGE = "已带入 2 条推荐点（演示，不写入点库）";

export const DEMO_GAP = {
  projectId: "p-bytedance",
  requirement: "抖音电商精排特征迭代的细节",
  question:
    "你在抖音电商首页猜你喜欢频道做精排特征迭代时，具体构建了哪些实时特征？上线前后 CTR 和人均时长变化多少？",
  sampleAnswer:
    "构建了用户实时兴趣序列特征，替换原有多路召回拼接方案，引入时间衰减注意力机制，灰度放量上线；线上 CTR 相对提升 3.2%，人均时长提升 1.8%。",
  completedPoint: {
    id: "pt-demo-gap",
    line:
      "构建用户实时兴趣序列特征并引入时间衰减注意力机制优化长序列建模，灰度放量上线后线上 CTR 相对提升 3.2%，人均时长提升 1.8%",
    tags: ["推荐系统", "深度学习"],
    metric: "线上 CTR 相对提升 3.2%，人均时长提升 1.8%",
  },
  createdMessage: "已生成 1 条补全经历点（演示）",
} as const;

export const DEMO_IMPORT = {
  filename: "李雷 · 算法工程师.pdf",
  fileHint: "支持 .md / .txt / .pdf / .docx，最大 5 MB；演示中文件选择已禁用",
  parsed: {
    basicInfo: {
      name: "李雷",
      phone: "13900139002",
      email: "lilei@example.com",
    },
    education: [
      {
        school: "浙江大学",
        major: "软件工程",
        degree: "硕士",
        time: "2022.09-2025.06",
      },
    ],
    projects: [
      {
        name: "推荐系统排序优化",
        organization: "网易",
        role: "算法实习生",
        time: "2024.06-2024.09",
        points: [
          "基于多目标排序模型优化首页推荐流，线上人均点击提升 4.1%",
          "搭建离线特征回放与在线 A/B 实验看板，缩短迭代周期 30%",
        ],
      },
    ],
    skills: ["Python", "PyTorch", "推荐系统", "A/B 实验", "SQL"],
  },
  parsedMessage: "已解析示例简历（演示，不保存）",
} as const;

export const DEMO_DRAFT_REVIEW = {
  pointId: "pt-17",
  projectName: "抖音电商推荐算法",
  original: "整理精排特征平台的特征质量监控方案，补充特征 freshness 指标",
  suggestion:
    "补充动作范围与量化结果：说明监控覆盖哪些环节、补充了哪些指标，以及上线后带来的具体改善。",
  revised:
    "搭建精排特征平台特征质量监控方案，补充 freshness 等 5 项监控指标，及时发现 3 类特征延迟问题，保障线上特征可用率稳定在 99.9%",
  adoptMessage: "已采纳建议并更新草稿（演示，未写入真实数据）",
} as const;

export type DemoResumeStatus = "draft" | "submitted" | "archived";
export type DemoScenarioKey = "campus_recruit" | "internship" | "social_recruit";

export interface DemoResume {
  id: string;
  title: string;
  status: DemoResumeStatus;
  scenario: DemoScenarioKey;
  jd: { company: string; position: string; text: string };
  appliedTo: {
    company: string;
    position: string;
    appliedAt: string;
    channel: string;
  } | null;
  createdAt: string;
  updatedAt: string;
  markup: string;
}

const BYTEDANCE_MARKUP = String.raw`@[name](姓名: 张明)
@[phone](电话: 13800138001)
@[email](邮箱: zhangming@nju.edu.cn)
@[age](年龄: 24)
@[political_status](政治面貌: 中共党员)
@[native_place](籍贯: 江苏南京)

# 算法工程师（2026 届校招）

3 年算法竞赛与 2 段互联网实习经历，主攻推荐系统与自然语言处理；熟悉 **Python / PyTorch** 工程化流程，具备从数据清洗、特征工程到线上 A/B 实验的完整落地经验。

::education
@[school](南京大学) @[major](计算机科学与技术) @[degree](硕士) @[time](2023.09-2026.06)
- GPA：3.86/4.0，专业排名前 5%
- 主修课程：机器学习、深度学习、自然语言处理、凸优化
- 研究方向：图神经网络与推荐系统，发表 CCF-B 类论文 1 篇

@[school](东南大学) @[major](软件工程) @[degree](本科) @[time](2019.09-2023.06)
- GPA：3.72/4.0
- 荣誉：国家奖学金、校三好学生标兵

::internship_experience
@[organization](字节跳动) @[project](抖音电商推荐) @[role](算法实习) @[time](2025.05-2025.09)
- 背景：负责首页猜你喜欢频道的精排特征迭代
- 方案：构建用户实时兴趣序列特征，替换原有多路召回拼接方案
  - 引入时间衰减注意力机制，缓解长序列噪声
  - 特征上线采用灰度放量，避免全量回退风险
- 成果：线上 CTR 相对提升 **3.2%**，人均时长提升 **1.8%**

@[organization](美团) @[project](到店商家智能客服) @[role](算法实习) @[time](2024.06-2024.09)
- 背景：商家客服问答命中率偏低，人工转接率高
- 方案：基于意图识别做知识库检索增强，补充 **2.4 万** 条高频问答样本
  - 引入难负例挖掘，缓解同义问法混淆
- 成果：一次解决率从 61% 提升至 74%，人工转接率下降 **13 个百分点**

::project_experience
@[organization](校企联合项目) @[project](电网设备缺陷知识图谱 \(一期\)) @[role](算法负责人) @[time](2024.03-2025.01)
- 背景：巡检记录为非结构化文本，缺陷定级依赖人工经验
- 方案：实体关系联合抽取加图谱推理，落地规则与模型双通道
- 成果：缺陷定级准确率 89.5%，单条记录处理耗时从 6 分钟降至 40 秒

::skills
- 编程语言：Python、C++、SQL
- 框架工具：PyTorch、TensorFlow、Spark、Airflow
- 模型方向：推荐系统、图神经网络、文本分类与意图识别
- 工程能力：特征平台、在线推理服务、A/B 实验分析

::honors
- 2024 年国家奖学金
- 2023 年 ACM-ICPC 亚洲区域赛银奖
- 2022 年全国大学生数学建模竞赛一等奖

::certificates
- 英语六级：612 分
- 普通话二级甲等
- CCF CSP 软件能力认证：340 分

::self_evaluation
自驱力强，习惯用数据与实验验证结论；两段实习均完整参与需求评审、方案设计、上线放量与复盘。团队协作中主动补位，能承担跨部门沟通与文档沉淀工作。
`;

const MEITUAN_MARKUP = String.raw`@[name](姓名: 张明)
@[phone](电话: 13800138001)
@[email](邮箱: zhangming@nju.edu.cn)

# 推荐算法工程师（2026 届校招）

::education
@[school](南京大学) @[major](计算机科学与技术) @[degree](硕士) @[time](2023.09-2026.06)
- GPA：3.86/4.0，专业排名前 5%

::internship_experience
@[organization](美团) @[project](到店商家智能客服) @[role](算法实习) @[time](2024.06-2024.09)
- 基于意图识别构建知识库检索增强方案，补充 2.4 万条高频问答样本
- 引入难负例挖掘优化检索排序，一次解决率从 61% 提升至 74%
`;

const ALIBABA_MARKUP = String.raw`@[name](姓名: 张明)
@[phone](电话: 13800138001)
@[email](邮箱: zhangming@nju.edu.cn)

# 算法工程师（2026 届校招）

::education
@[school](南京大学) @[major](计算机科学与技术) @[degree](硕士) @[time](2023.09-2026.06)
- GPA：3.86/4.0

::internship_experience
@[organization](阿里巴巴) @[project](推荐系统召回优化) @[role](算法实习) @[time](2022.06-2022.09)
- 负责用户行为数据清洗与特征工程，处理日均千万级数据
- 参与召回模型优化，引入深度学习模型替换规则召回，召回率提升 15%

::campus_experience
@[organization](南京大学学生会) @[role](学术部部长) @[time](2018.09-2019.06)
- 策划并组织 6 场学术讲座与 2 届编程竞赛，累计参与 1200+ 人次
`;

export const DEMO_RESUMES: readonly DemoResume[] = [
  {
    id: "snap-bytedance",
    title: "2026 届校招-算法工程师-字节跳动",
    status: "draft",
    scenario: "campus_recruit",
    jd: {
      company: DEMO_JD.company,
      position: DEMO_JD.position,
      text: DEMO_JD.text,
    },
    appliedTo: null,
    createdAt: "2026-12-21T07:52:03.897968Z",
    updatedAt: "2026-12-21T07:52:03.984072Z",
    markup: BYTEDANCE_MARKUP,
  },
  {
    id: "snap-meituan",
    title: "校招-推荐算法-美团",
    status: "draft",
    scenario: "campus_recruit",
    jd: { company: "", position: "", text: "" },
    appliedTo: null,
    createdAt: "2026-12-21T07:52:03.997208Z",
    updatedAt: "2026-12-21T07:52:03.997208Z",
    markup: MEITUAN_MARKUP,
  },
  {
    id: "snap-alibaba",
    title: "2026 届校招-算法工程师-阿里巴巴",
    status: "submitted",
    scenario: "campus_recruit",
    jd: { company: "", position: "", text: "" },
    appliedTo: {
      company: "阿里巴巴",
      position: "算法工程师",
      appliedAt: "2026-12-21T07:52:04.025084Z",
      channel: "官网投递",
    },
    createdAt: "2026-12-21T07:52:04.011464Z",
    updatedAt: "2026-12-21T07:52:04.025084Z",
    markup: ALIBABA_MARKUP,
  },
];

/** 进入工作区时初始显示的预置简历源码（精简版，尚未生成完整快照）。 */
export const DEMO_INITIAL_MARKUP = String.raw`@[name](姓名: 张明)
@[phone](电话: 13800138001)
@[email](邮箱: zhangming@nju.edu.cn)

# 算法工程师（2026 届校招）

主攻推荐系统与自然语言处理，具备从数据清洗、特征工程到线上 A/B 实验的完整落地经验。

::education
@[school](南京大学) @[major](计算机科学与技术) @[degree](硕士) @[time](2023.09-2026.06)
- GPA：3.86/4.0，专业排名前 5%

::internship_experience
@[organization](字节跳动) @[project](抖音电商推荐) @[role](算法实习) @[time](2025.05-2025.09)
- 负责抖音电商首页猜你喜欢频道的精排特征迭代，构建用户实时兴趣序列特征

::skills
- 编程语言：Python、C++、SQL
- 框架工具：PyTorch、TensorFlow、Spark、Airflow
`;

/** 第 5 步「创建快照」后出现的预置快照卡片与完整源码。 */
export const DEMO_CREATED_SNAPSHOT = {
  id: "snap-demo-created",
  title: "2026 届校招-算法工程师-字节跳动",
  status: "draft" as DemoResumeStatus,
  scenario: "campus_recruit" as DemoScenarioKey,
  markup: BYTEDANCE_MARKUP,
} as const;

export const DEMO_SNAPSHOT_CREATED_MESSAGE = "快照已生成（演示：未写入真实数据）";
export const DEMO_VIEWING_SNAPSHOT_NOTICE = "正在查看演示快照";
export const DEMO_EXPORT_PNG_MESSAGE =
  "已导出“2026 届校招-算法工程师-字节跳动.png”（演示：不产生真实文件）";

export const DEMO_EXPORT_MENU_ITEMS = [
  { action: "markdown", label: "Markdown (.md)" },
  { action: "text", label: "Markdown (.txt)" },
  { action: "pdf", label: "PDF（打印另存）" },
  { action: "png", label: "PNG 长图 (.png)" },
] as const;

export const DEMO_SCENARIO_LABELS: Record<DemoScenarioKey, string> = {
  campus_recruit: "校招",
  internship: "实习",
  social_recruit: "社招",
};

export const DEMO_STATUS_LABELS: Record<DemoResumeStatus, string> = {
  draft: "草稿",
  submitted: "已投递",
  archived: "已淘汰",
};

export const DEMO_AI_QUICK_CHIPS = [
  { section: "jd", label: "解析 JD" },
  { section: "gap", label: "补充项目细节" },
  { section: "import", label: "导入简历" },
  { section: "draft", label: "优化项目描述" },
] as const;

export const DEMO_AI_GREETING =
  "告诉我你想做什么：粘贴一段 JD、补充经历细节、导入简历或审阅草稿，我会判断要用的功能并请你确认。也可以直接点下方按钮。";
