"use client";

import { useEffect, useState, type MouseEvent } from "react";
import Link from "next/link";
import {
  ArrowRight,
  Building2,
  CheckCircle2,
  ClipboardCheck,
  Database,
  Download,
  FilePenLine,
  FileText,
  History,
  KeyRound,
  LayoutTemplate,
  LibraryBig,
  ListChecks,
  Loader2,
  LockKeyhole,
  LogIn,
  MessageCircle,
  MousePointerClick,
  Settings,
  ShieldCheck,
  Sparkles,
  Target,
  Upload,
  type LucideIcon,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ModelConfigModal } from "@/components/model-config-modal";
import { useModelConfig, type ModelConfigSaveInput } from "@/hooks/useModelConfig";

type Highlight = {
  icon: LucideIcon;
  value: string;
  label: string;
  description: string;
};

type CoreFeature = {
  icon: LucideIcon;
  title: string;
  tag: string;
  description: string;
  points: string[];
};

type AiFeature = {
  icon: LucideIcon;
  title: string;
  tag: string;
  description: string;
};

type WorkflowStep = {
  icon: LucideIcon;
  title: string;
  description: string;
};

type TrustItem = {
  icon: LucideIcon;
  title: string;
  description: string;
};

const highlights: Highlight[] = [
  {
    icon: Database,
    value: "免 AI",
    label: "核心流程不依赖模型",
    description: "录入、选点、快照、编辑与导出都能在无模型下完成",
  },
  {
    icon: LayoutTemplate,
    value: "3 种",
    label: "投递场景模板",
    description: "实习、校招、社招各自的模块顺序与选点建议",
  },
  {
    icon: Sparkles,
    value: "4 项",
    label: "AI 增强能力",
    description: "简历导入、JD 匹配、缺口补点、草稿审阅",
  },
  {
    icon: Download,
    value: "3 种",
    label: "导出方式",
    description: "Markdown 源码稿、纯文本、浏览器打印 PDF",
  },
];

const painPoints = [
  {
    title: "一段经历，投十个岗位",
    description: "每投一个岗位就复制一份简历手动删改，经历没有沉淀，版本越改越乱。",
    tag: "重复改简历",
  },
  {
    title: "投了什么，记不清了",
    description: "哪一版发给了哪家公司、岗位要求是什么，全靠文件夹和聊天记录回忆。",
    tag: "版本失联",
  },
  {
    title: "不知道简历还缺什么",
    description: "对照 JD 改了又改，却说不清哪些要求已经覆盖、哪些经历应该重点放。",
    tag: "盲目对岗",
  },
];

const coreFeatures: CoreFeature[] = [
  {
    icon: LibraryBig,
    title: "经历点库",
    tag: "素材资产",
    description:
      "把经历拆成项目与经历点，一条经历点就是一句可复用的事实；标签自动归一、版本可回溯，素材越用越顺。",
    points: ["项目 → 经历点两级管理", "草稿 / 已确认 / 已锁定 / 已归档", "标签归一、待归位与版本回滚"],
  },
  {
    icon: LayoutTemplate,
    title: "三种场景模板",
    tag: "按场景组装",
    description:
      "实习、校招、社招各有模块顺序、项目类型映射与选点建议；简历只取已确认或已锁定的经历点，按时间倒序排列。",
    points: ["实习 / 校招 / 社招", "模块顺序与项目类型映射", "只取已确认 / 已锁定的点"],
  },
  {
    icon: MousePointerClick,
    title: "手动选点",
    tag: "零门槛",
    description: "在项目卡里直接勾选经历点，不依赖 JD 和 AI，也不规定固定操作顺序——想先做哪一步都可以。",
    points: ["项目卡内直接勾选", "不依赖 JD 与 AI", "选择随时可调整"],
  },
  {
    icon: FilePenLine,
    title: "编辑与实时预览",
    tag: "所见即所得",
    description:
      "左侧表单 / 源码双视图，右侧 A4 实时预览；字体、字号、行距、主题色可调，学校标签自动识别，公司 Logo 可选内置库或本地图片。",
    points: [
      "表单 / 源码双向同步",
      "A4 实时预览与样式工具栏",
      "985 / 211 / 双一流 / QS 标签",
      "内置参考案例，可查看、复制或载入",
    ],
  },
  {
    icon: History,
    title: "快照与投递管理",
    tag: "可追溯",
    description:
      "保存即冻结所选项目、经历点与档案模块；在「我的简历」页集中管理全部简历，记录投递或淘汰，草稿可同步点库最新内容。",
    points: ["冻结快照，不受后续修改影响", "记录投递公司、岗位、时间与渠道", "重命名、复制、删除与草稿同步"],
  },
  {
    icon: Download,
    title: "多格式导出",
    tag: "投递即用",
    description:
      "从简历快照导出 Markdown 源码稿或纯文本（ATS 友好），也可以在编辑页用浏览器打印另存为 PDF。",
    points: ["Markdown 源码稿（.md）", "纯文本（.txt）", "浏览器打印另存为 PDF"],
  },
];

const aiFeatures: AiFeature[] = [
  {
    icon: Upload,
    title: "完整简历导入",
    tag: "经历 + 档案候选",
    description:
      "粘贴文本或上传 .md / .txt / .pdf / .docx（≤ 5 MB），原文逐字保存为草稿快照。一次抽取同时返回经历点候选与六类档案字段候选，逐项确认后才写入，不静默覆盖已有内容。",
  },
  {
    icon: Target,
    title: "JD 匹配选点",
    tag: "两层选择",
    description:
      "粘贴岗位 JD，AI 提取要求并先选项目、再选点，给出命中理由与未覆盖要求清单；诊断概览展示覆盖率，推荐结果可一键带入当前选点。",
  },
  {
    icon: MessageCircle,
    title: "缺口追问补点",
    tag: "防编造校验",
    description:
      "针对未覆盖的 JD 要求生成 2–3 个追问，把你的回答整理成建议点；草稿中的数字必须能在回答中找到，经防编造校验后进入点库。",
  },
  {
    icon: ClipboardCheck,
    title: "AI 草稿审阅",
    tag: "人工确认",
    description:
      "集中列出草稿与建议点，可编辑、确认、锁定或归档；只有经你确认的点才会进入简历选点，AI 不能跳过人工确认。",
  },
];

const workflowSteps: WorkflowStep[] = [
  {
    icon: LogIn,
    title: "登录工作台",
    description: "注册或登录账号，个人档案、点库与简历按用户隔离。",
  },
  {
    icon: LibraryBig,
    title: "整理经历与档案",
    description: "按项目 → 经历点录入，或导入旧简历，经历与六类档案候选逐项确认入库。",
  },
  {
    icon: ListChecks,
    title: "按场景选点",
    description: "选实习 / 校招 / 社招模板，手动勾选或按 JD 匹配选点，未覆盖要求可追问补点。",
  },
  {
    icon: Building2,
    title: "快照与投递管理",
    description: "把所选点冻结为简历快照，记录公司、岗位、时间与渠道，标记已投递或已淘汰。",
  },
  {
    icon: FileText,
    title: "编辑预览与导出",
    description: "表单 / 源码修改并实时预览 A4 排版，导出 Markdown、纯文本或打印另存为 PDF。",
  },
];

const comparisons = [
  {
    scenario: "一段经历投多个岗位",
    traditional: "复制多份 Word，逐份手动删改",
    fluxcv: "拆成经历点，按岗位和场景重新组合",
  },
  {
    scenario: "投递版本管理",
    traditional: "文件名 + 文件夹，容易记混",
    fluxcv: "冻结为简历快照，投递信息留痕",
  },
  {
    scenario: "挑选简历亮点",
    traditional: "凭感觉挑，不知道对不对岗",
    fluxcv: "按 JD 匹配选点，标出命中理由与未覆盖要求",
  },
  {
    scenario: "编辑与排版",
    traditional: "在文档里反复调格式、对间距",
    fluxcv: "表单 / 源码双视图 + A4 实时预览",
  },
  {
    scenario: "AI 的使用方式",
    traditional: "把简历交给 AI，结果不可控",
    fluxcv: "核心流程不依赖 AI；AI 结果经确认后才入库",
  },
  {
    scenario: "数据与密钥",
    traditional: "数据托管在第三方，配置不透明",
    fluxcv: "本地 JSON 存储按用户隔离，API Key 只保存在服务端",
  },
];

const trustItems: TrustItem[] = [
  {
    icon: ShieldCheck,
    title: "账号数据隔离",
    description: "登录会话用 JWT 签名，每个账号的点库、档案与简历快照独立存储。",
  },
  {
    icon: KeyRound,
    title: "密钥只留在服务端",
    description: "模型 API Key 只保存在服务端 .env，接口不回显、不进入浏览器、不写日志。",
  },
  {
    icon: Sparkles,
    title: "AI 是增强，不是门槛",
    description: "不配置模型也能完成录入、选点、快照、编辑与导出；配置后按需解锁四项 AI 能力。",
  },
];

export default function Home() {
  const [configModalOpen, setConfigModalOpen] = useState(false);
  const [enteringWorkspace, setEnteringWorkspace] = useState(false);
  const [showWorkspaceOverlay, setShowWorkspaceOverlay] = useState(false);
  const { config, isLoaded, saveConfig, clearApiKey } = useModelConfig();

  useEffect(() => {
    if (!enteringWorkspace) {
      setShowWorkspaceOverlay(false);
      return;
    }
    // 路由切换很快时不闪烁遮罩；加载较久时立即给出图标反馈。
    const timer = window.setTimeout(() => setShowWorkspaceOverlay(true), 150);
    return () => window.clearTimeout(timer);
  }, [enteringWorkspace]);

  const handleWorkspaceClick = (event: MouseEvent<HTMLAnchorElement>) => {
    if (
      event.defaultPrevented ||
      event.button !== 0 ||
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey
    ) {
      return;
    }
    setEnteringWorkspace(true);
  };

  const handleConfigSave = async (newConfig: ModelConfigSaveInput) => {
    await saveConfig(newConfig);
  };

  return (
    <main className="min-h-screen bg-slate-50 text-slate-900">
      <header className="sticky top-0 z-50 border-b border-slate-200/80 bg-white/85 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-2 px-4">
          <Link href="/" className="flex shrink-0 items-center gap-2" aria-label="fluxCV 首页">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-600">
              <Sparkles className="h-5 w-5 text-white" aria-hidden="true" />
            </span>
            <span className="text-xl font-bold text-slate-900">fluxCV</span>
            <Badge variant="secondary" className="ml-1 hidden text-xs sm:inline-flex">
              千面CV
            </Badge>
          </Link>
          <nav className="flex items-center gap-0.5 sm:gap-1" aria-label="主导航">
            <a
              href="#features"
              className="hidden rounded-md px-3 py-2 text-sm text-slate-600 transition-colors hover:text-slate-900 md:inline-block"
            >
              核心能力
            </a>
            <a
              href="#ai"
              className="hidden rounded-md px-3 py-2 text-sm text-slate-600 transition-colors hover:text-slate-900 md:inline-block"
            >
              AI 增强
            </a>
            <a
              href="#workflow"
              className="hidden rounded-md px-3 py-2 text-sm text-slate-600 transition-colors hover:text-slate-900 md:inline-block"
            >
              使用流程
            </a>
            <Link
              href="/resumes"
              className="rounded-md px-2 py-2 text-sm text-slate-600 transition-colors hover:text-slate-900 sm:px-3"
            >
              我的简历
            </Link>
            <Link
              href="/workspace"
              onClick={handleWorkspaceClick}
              className="rounded-md px-2 py-2 text-sm text-slate-600 transition-colors hover:text-slate-900 sm:px-3"
            >
              进入工作区
            </Link>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              onClick={() => setConfigModalOpen(true)}
              title="模型配置"
              aria-label="模型配置"
            >
              <Settings className="h-5 w-5" aria-hidden="true" />
            </Button>
          </nav>
        </div>
      </header>

      {/* Hero */}
      <section className="relative overflow-hidden border-b border-slate-200 bg-gradient-to-br from-slate-50 via-white to-blue-100/60">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full bg-blue-200/40 blur-3xl"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -bottom-32 -left-16 h-80 w-80 rounded-full bg-indigo-200/30 blur-3xl"
        />
        <div className="relative mx-auto max-w-4xl px-4 py-20 text-center sm:py-24">
          <Badge className="mb-6 bg-blue-100 text-blue-700 hover:bg-blue-100">
            AI 简历工作台 · 核心流程不依赖 AI
          </Badge>
          <h1 className="mb-6 text-4xl font-bold leading-tight tracking-tight text-slate-900 sm:text-6xl">
            千面千变
            <span className="text-blue-600">精准命中</span>
            <br />
            每一份机会
          </h1>
          <p className="mx-auto mb-10 max-w-2xl text-lg leading-relaxed text-slate-600 sm:text-xl">
            把散落的经历整理成可复用的经历点库，按目标岗位选点、冻结、编辑与导出。
            实习、校招、社招各有模板；不配置模型也能完整使用，配置 LLM 后再解锁 AI 增强。
          </p>
          <div className="flex flex-col justify-center gap-3 sm:flex-row sm:gap-4">
            <Button size="lg" className="bg-blue-600 hover:bg-blue-700" asChild>
              <Link href="/workspace" onClick={handleWorkspaceClick}>
                <Database className="mr-2 h-5 w-5" aria-hidden="true" />
                进入工作区
              </Link>
            </Button>
            <Button size="lg" variant="outline" className="bg-white/70" asChild>
              <a href="#features">
                <FileText className="mr-2 h-5 w-5" aria-hidden="true" />
                查看核心能力
              </a>
            </Button>
          </div>
          <p className="mt-6 text-sm text-slate-500">
            已有账号直接进入；新用户可先{" "}
            <Link href="/register" className="font-medium text-blue-600 underline-offset-4 hover:underline">
              注册
            </Link>
            ，或{" "}
            <Link href="/login" className="font-medium text-blue-600 underline-offset-4 hover:underline">
              登录
            </Link>
          </p>
        </div>
      </section>

      {/* Product facts */}
      <section className="border-b border-slate-200 bg-white py-10">
        <div className="mx-auto max-w-6xl px-4">
          <dl className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {highlights.map((item) => (
              <div key={item.label} className="flex gap-3">
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-blue-50 text-blue-600">
                  <item.icon className="h-5 w-5" aria-hidden="true" />
                </span>
                <div>
                  <dt className="flex flex-wrap items-baseline gap-x-2">
                    <span className="text-2xl font-bold text-slate-900">{item.value}</span>
                    <span className="text-sm font-medium text-slate-700">{item.label}</span>
                  </dt>
                  <dd className="mt-1 text-sm leading-relaxed text-slate-500">{item.description}</dd>
                </div>
              </div>
            ))}
          </dl>
        </div>
      </section>

      {/* Pain points */}
      <section className="bg-slate-50 px-4 py-20">
        <div className="mx-auto max-w-5xl">
          <div className="mb-12 text-center">
            <Badge variant="outline" className="mb-4 border-red-200 text-red-600">
              求职中的真实麻烦
            </Badge>
            <h2 className="mb-4 text-3xl font-bold text-slate-900">你是否也在重复改简历？</h2>
            <p className="mx-auto max-w-2xl text-slate-600">
              同一段经历，投不同岗位要换不同说法；改到后面，自己都记不清哪一版发给了谁。
            </p>
          </div>
          <div className="grid gap-6 md:grid-cols-3">
            {painPoints.map((point) => (
              <Card
                key={point.title}
                className="border-red-100 bg-red-50/40 p-6 transition-shadow hover:shadow-md"
              >
                <div className="mb-4 flex items-center justify-between gap-3">
                  <h3 className="text-lg font-semibold text-slate-900">{point.title}</h3>
                  <Badge variant="destructive" className="shrink-0 text-xs">
                    {point.tag}
                  </Badge>
                </div>
                <p className="text-sm leading-relaxed text-slate-600">{point.description}</p>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* Core workspace */}
      <section id="features" className="scroll-mt-16 bg-white px-4 py-20">
        <div className="mx-auto max-w-6xl">
          <div className="mb-12 text-center">
            <Badge className="mb-4 bg-blue-100 text-blue-700 hover:bg-blue-100">
              核心工作区 · 无需 AI
            </Badge>
            <h2 className="mb-4 text-3xl font-bold text-slate-900">从素材到投递的完整工作流</h2>
            <p className="mx-auto max-w-2xl text-slate-600">
              经历点库、场景模板、手动选点、快照管理、编辑预览与导出——不配置模型也能完整走通。
            </p>
          </div>
          <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
            {coreFeatures.map((feature) => (
              <Card
                key={feature.title}
                className="flex flex-col border-slate-200 p-6 transition-shadow hover:shadow-lg"
              >
                <div className="mb-4 flex items-start justify-between gap-3">
                  <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-blue-50 text-blue-600">
                    <feature.icon className="h-6 w-6" aria-hidden="true" />
                  </span>
                  <Badge variant="secondary" className="text-xs">
                    {feature.tag}
                  </Badge>
                </div>
                <h3 className="mb-2 text-xl font-semibold text-slate-900">{feature.title}</h3>
                <p className="mb-4 text-sm leading-relaxed text-slate-600">{feature.description}</p>
                <ul className="mt-auto space-y-2">
                  {feature.points.map((point) => (
                    <li key={point} className="flex items-start gap-2 text-sm text-slate-500">
                      <CheckCircle2
                        className="mt-0.5 h-4 w-4 shrink-0 text-blue-500"
                        aria-hidden="true"
                      />
                      <span>{point}</span>
                    </li>
                  ))}
                </ul>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* AI enhancement */}
      <section id="ai" className="relative scroll-mt-16 overflow-hidden bg-slate-900 px-4 py-20 text-white">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-24 top-10 h-72 w-72 rounded-full bg-blue-600/20 blur-3xl"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -left-20 bottom-0 h-72 w-72 rounded-full bg-indigo-500/15 blur-3xl"
        />
        <div className="relative mx-auto max-w-6xl">
          <div className="mb-12 text-center">
            <Badge className="mb-4 border border-blue-400/30 bg-blue-500/15 text-blue-200 hover:bg-blue-500/15">
              AI 增强 · 配置模型后解锁
            </Badge>
            <h2 className="mb-4 text-3xl font-bold text-white">对话式单窗口，四件事一次说清</h2>
            <p className="mx-auto max-w-2xl text-slate-300">
              一个输入框，粘贴 JD、上传旧简历或描述要补充的经历；确认意图后进入对应能力面板。
              AI 结果经你确认才入库，不会静默改动已有内容。
            </p>
          </div>
          <div className="grid gap-5 md:grid-cols-2">
            {aiFeatures.map((feature) => (
              <div
                key={feature.title}
                className="rounded-xl border border-white/10 bg-white/5 p-6 backdrop-blur-sm transition-colors hover:bg-white/10"
              >
                <div className="mb-3 flex items-start justify-between gap-3">
                  <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-500/20 text-blue-200">
                    <feature.icon className="h-5 w-5" aria-hidden="true" />
                  </span>
                  <Badge className="border border-blue-400/30 bg-blue-500/15 text-blue-200 hover:bg-blue-500/15">
                    {feature.tag}
                  </Badge>
                </div>
                <h3 className="mb-2 text-lg font-semibold text-white">{feature.title}</h3>
                <p className="text-sm leading-relaxed text-slate-300">{feature.description}</p>
              </div>
            ))}
          </div>
          <div className="mt-8 flex flex-col items-start gap-2 rounded-xl border border-white/10 bg-white/5 px-5 py-4 text-sm text-slate-300 sm:flex-row sm:items-center">
            <LockKeyhole className="h-4 w-4 shrink-0 text-blue-300" aria-hidden="true" />
            <p>
              对话记录只保存在当前浏览器（localStorage），可随时清空；AI 结果需要你逐项确认后才会写入点库或档案。
            </p>
          </div>
        </div>
      </section>

      {/* Workflow */}
      <section id="workflow" className="scroll-mt-16 bg-slate-50 px-4 py-20">
        <div className="mx-auto max-w-6xl">
          <div className="mb-12 text-center">
            <Badge className="mb-4 bg-orange-100 text-orange-700 hover:bg-orange-100">使用流程</Badge>
            <h2 className="mb-4 text-3xl font-bold text-slate-900">五步完成一份针对性简历</h2>
            <p className="mx-auto max-w-2xl text-slate-600">
              每一步都可以单独进入，不强制按顺序操作；未配置模型时第 2–5 步同样可用。
            </p>
          </div>
          <ol className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            {workflowSteps.map((step, index) => (
              <li key={step.title} className="rounded-xl border border-slate-200 bg-white p-5">
                <div className="mb-3 flex items-center gap-2">
                  <span className="flex h-8 w-8 items-center justify-center rounded-full bg-blue-600 text-sm font-bold text-white">
                    {String(index + 1).padStart(2, "0")}
                  </span>
                  <step.icon className="h-5 w-5 text-blue-600" aria-hidden="true" />
                </div>
                <h3 className="mb-2 font-semibold text-slate-900">{step.title}</h3>
                <p className="text-sm leading-relaxed text-slate-600">{step.description}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      {/* Comparison */}
      <section className="bg-white px-4 py-20">
        <div className="mx-auto max-w-5xl">
          <div className="mb-12 text-center">
            <Badge className="mb-4 bg-green-100 text-green-700 hover:bg-green-100">方式对比</Badge>
            <h2 className="mb-4 text-3xl font-bold text-slate-900">为什么选择 fluxCV？</h2>
            <p className="mx-auto max-w-2xl text-slate-600">
              把一次性的简历制作，变成可复用、可回溯、可验证的工作流。
            </p>
          </div>
          <Card className="overflow-hidden">
            <div className="hidden grid-cols-[1.1fr_1fr_1.4fr] gap-4 border-b bg-slate-50 px-5 py-4 text-sm font-semibold md:grid">
              <span className="text-slate-600">场景</span>
              <span className="text-slate-500">常见做法</span>
              <span className="text-blue-700">fluxCV 的做法</span>
            </div>
            <ul>
              {comparisons.map((row) => (
                <li
                  key={row.scenario}
                  className="grid gap-2 border-b px-5 py-4 last:border-b-0 md:grid-cols-[1.1fr_1fr_1.4fr] md:gap-4"
                >
                  <span className="text-sm font-medium text-slate-900">{row.scenario}</span>
                  <span className="text-sm text-slate-500">
                    <span className="mr-1 md:hidden">常见做法：</span>
                    {row.traditional}
                  </span>
                  <span className="text-sm font-medium text-slate-800">
                    <span className="mr-1 text-blue-600 md:hidden">fluxCV：</span>
                    {row.fluxcv}
                  </span>
                </li>
              ))}
            </ul>
          </Card>
        </div>
      </section>

      {/* Trust */}
      <section className="bg-slate-50 px-4 py-20">
        <div className="mx-auto max-w-6xl">
          <div className="mb-12 text-center">
            <Badge className="mb-4 bg-indigo-100 text-indigo-700 hover:bg-indigo-100">
              可控与安心
            </Badge>
            <h2 className="mb-4 text-3xl font-bold text-slate-900">AI 增强，但不交出控制权</h2>
            <p className="mx-auto max-w-2xl text-slate-600">
              每一步写入都经过你的确认；密钥、数据与登录身份都有明确边界。
            </p>
          </div>
          <div className="grid gap-6 md:grid-cols-3">
            {trustItems.map((item) => (
              <Card key={item.title} className="border-slate-200 p-6">
                <span className="mb-4 flex h-10 w-10 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
                  <item.icon className="h-5 w-5" aria-hidden="true" />
                </span>
                <h3 className="mb-2 font-semibold text-slate-900">{item.title}</h3>
                <p className="text-sm leading-relaxed text-slate-600">{item.description}</p>
              </Card>
            ))}
          </div>
          <div className="mt-8 flex flex-col items-start gap-3 rounded-xl border border-blue-200 bg-blue-50/60 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-sm leading-relaxed text-slate-600">
              页面右上角的齿轮可测试连接、保存或清除服务端模型配置；API Key 只保存在服务端{" "}
              <code className="rounded bg-white px-1 py-0.5 text-xs text-slate-700">.env</code>
              ，未配置时核心工作区照常可用。
            </p>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="shrink-0 bg-white"
              onClick={() => setConfigModalOpen(true)}
            >
              <Settings className="mr-2 h-4 w-4" aria-hidden="true" />
              打开模型配置
            </Button>
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="bg-gradient-to-r from-blue-600 to-blue-700 px-4 py-20">
        <div className="mx-auto max-w-4xl text-center">
          <h2 className="mb-4 text-3xl font-bold text-white">准备好打造你的专属简历了吗？</h2>
          <p className="mx-auto mb-8 max-w-2xl text-blue-100">
            从整理经历点开始，把每一段经历用到合适的岗位上。核心流程不依赖 AI，随时可以开始。
          </p>
          <div className="flex flex-col justify-center gap-3 sm:flex-row sm:gap-4">
            <Button size="lg" className="bg-white text-blue-600 hover:bg-blue-50" asChild>
              <Link href="/workspace" onClick={handleWorkspaceClick}>
                进入工作区
                <ArrowRight className="ml-2 h-5 w-5" aria-hidden="true" />
              </Link>
            </Button>
            <Button
              size="lg"
              className="border-2 border-white bg-blue-500 text-white hover:bg-blue-400"
              asChild
            >
              <Link href="/register">
                <LogIn className="mr-2 h-5 w-5" aria-hidden="true" />
                注册新账号
              </Link>
            </Button>
          </div>
        </div>
      </section>

      <footer className="border-t border-slate-200 bg-white px-4 py-8">
        <div className="mx-auto max-w-6xl text-center text-slate-500">
          <p>fluxCV（千面CV）· 千面千变，让每一份投递都精准命中招聘需求</p>
          <p className="mt-2 text-sm">经历点库 · 简历快照 · AI 增强 | 核心流程不依赖 AI，配置模型后按需解锁</p>
        </div>
      </footer>

      <ModelConfigModal
        open={configModalOpen}
        onOpenChange={setConfigModalOpen}
        config={config}
        isLoaded={isLoaded}
        onSave={handleConfigSave}
        onClearKey={clearApiKey}
      />

      {showWorkspaceOverlay && (
        <div
          role="status"
          aria-live="polite"
          className="fixed inset-0 z-[100] flex flex-col items-center justify-center gap-3 bg-slate-50/90 backdrop-blur-sm"
        >
          <Loader2 className="h-8 w-8 animate-spin text-blue-600" aria-hidden="true" />
          <p className="text-sm font-medium text-slate-600">正在进入工作区…</p>
        </div>
      )}
    </main>
  );
}
