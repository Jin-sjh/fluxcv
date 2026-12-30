/**
 * 演示模式 18 步定义与纯函数派生视图（变更 user-center-demo）。
 *
 * 页面只保存 stepIndex（0..17 为第 1..18 步，18 为完成态）与提示文本，
 * 全部面板、勾选、快照、导出提示、AI 结果与对话都由 deriveDemoView 确定性派生。
 */

import {
  DEMO_AI_GREETING,
  DEMO_DRAFT_REVIEW,
  DEMO_EXPORT_PNG_MESSAGE,
  DEMO_GAP,
  DEMO_IMPORT,
  DEMO_JD_BRING_IN_MESSAGE,
  DEMO_SNAPSHOT_CREATED_MESSAGE,
} from "./demo-data.ts";

export const DEMO_TOTAL_STEPS = 18;
export const DEMO_COMPLETE_INDEX = DEMO_TOTAL_STEPS;

export interface DemoStep {
  /** 1-based 步骤号，等于数组下标 + 1。 */
  number: number;
  /** 当前步唯一高亮控件的 data-demo-target 值。 */
  targetId: string;
  title: string;
  instruction: string;
  /** 高亮控件的目标按钮/控件文案。 */
  targetLabel: string;
  /** 非高亮点击时引导提示中引用的名称：请点击高亮的「hintName」继续。 */
  hintName: string;
}

export const DEMO_STEPS: readonly DemoStep[] = [
  {
    number: 1,
    targetId: "resume-edit-bytedance",
    title: "打开预置简历",
    instruction: "浏览预置的 3 份简历，点击高亮「编辑」打开字节跳动校招简历",
    targetLabel: "编辑",
    hintName: "编辑",
  },
  {
    number: 2,
    targetId: "workspace-function-open",
    title: "打开工作区功能",
    instruction: "点击「功能」打开简历信息库与 AI 工具",
    targetLabel: "功能",
    hintName: "功能",
  },
  {
    number: 3,
    targetId: "library-point-pt-01",
    title: "勾选预置经历点",
    instruction: "浏览预置人设、项目与经历点，勾选高亮的这条经历点",
    targetLabel: "经历点 pt-01",
    hintName: "经历点 pt-01",
  },
  {
    number: 4,
    targetId: "modal-tab-snapshot",
    title: "切到快照面板",
    instruction: "点击「快照」，用已选经历点生成快照",
    targetLabel: "快照",
    hintName: "快照",
  },
  {
    number: 5,
    targetId: "snapshot-create",
    title: "创建快照",
    instruction: "点击「创建快照」，查看预置的生成结果",
    targetLabel: "创建快照",
    hintName: "创建快照",
  },
  {
    number: 6,
    targetId: "snapshot-view-created",
    title: "查看快照",
    instruction: "点击「查看快照」，在编辑页预览刚生成的简历",
    targetLabel: "查看快照",
    hintName: "查看快照",
  },
  {
    number: 7,
    targetId: "workspace-export-open",
    title: "打开导出菜单",
    instruction: "点击顶部「导出」，把这份简历导出",
    targetLabel: "导出",
    hintName: "导出",
  },
  {
    number: 8,
    targetId: "export-item-png",
    title: "导出 PNG 长图",
    instruction: "导出菜单支持四种格式，点击「PNG 长图 (.png)」体验完整长图导出",
    targetLabel: "PNG 长图 (.png)",
    hintName: "PNG 长图 (.png)",
  },
  {
    number: 9,
    targetId: "workspace-function-ai-open",
    title: "重新打开功能面板",
    instruction: "再次点击「功能」打开面板，体验 AI 增强",
    targetLabel: "功能",
    hintName: "功能",
  },
  {
    number: 10,
    targetId: "modal-tab-ai",
    title: "进入 AI 增强",
    instruction: "点击「AI 增强」，进入统一 AI 助手窗口",
    targetLabel: "AI 增强",
    hintName: "AI 增强",
  },
  {
    number: 11,
    targetId: "ai-chip-jd",
    title: "解析 JD",
    instruction: "点击「解析 JD」，查看预置 JD 的匹配选点结果",
    targetLabel: "解析 JD",
    hintName: "解析 JD",
  },
  {
    number: 12,
    targetId: "ai-jd-bring-in",
    title: "带入所选点",
    instruction: "点击「带入所选点」，把推荐点带入信息库已选（演示）",
    targetLabel: "带入所选点",
    hintName: "带入所选点",
  },
  {
    number: 13,
    targetId: "ai-chip-gap",
    title: "补充项目细节",
    instruction: "点击「补充项目细节」，查看 AI 的追问",
    targetLabel: "补充项目细节",
    hintName: "补充项目细节",
  },
  {
    number: 14,
    targetId: "ai-gap-use-preset",
    title: "使用预设回答",
    instruction: "输入已禁用；点击「使用预设回答」，查看追问补齐结果",
    targetLabel: "使用预设回答",
    hintName: "使用预设回答",
  },
  {
    number: 15,
    targetId: "ai-chip-import",
    title: "导入简历",
    instruction: "点击「导入简历」，体验导入抽取与预览",
    targetLabel: "导入简历",
    hintName: "导入简历",
  },
  {
    number: 16,
    targetId: "ai-import-use-sample",
    title: "使用示例简历导入",
    instruction: "点击「使用示例简历导入」，查看预置的简历解析预览",
    targetLabel: "使用示例简历导入",
    hintName: "使用示例简历导入",
  },
  {
    number: 17,
    targetId: "ai-chip-draft",
    title: "优化项目描述",
    instruction: "点击「优化项目描述」，查看 AI 草稿审阅",
    targetLabel: "优化项目描述",
    hintName: "优化项目描述",
  },
  {
    number: 18,
    targetId: "ai-draft-adopt",
    title: "采纳建议",
    instruction: "点击「采纳建议」，查看审阅后的效果",
    targetLabel: "采纳建议",
    hintName: "采纳建议",
  },
];

export type DemoScene = "resumes" | "workspace" | "complete";
export type DemoModalTab = "overview" | "snapshot" | "ai";
export type DemoAiSection = "jd" | "gap" | "import" | "draft" | null;

export interface DemoConversationMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  tag?: string;
}

export interface DemoView {
  stepIndex: number;
  scene: DemoScene;
  modalOpen: boolean;
  activeTab: DemoModalTab | null;
  selectedPointIds: readonly string[];
  snapshotCreated: boolean;
  snapshotMessage: string | null;
  viewingSnapshot: boolean;
  exportMenuOpen: boolean;
  exportMessage: string | null;
  aiSection: DemoAiSection;
  aiWelcome: boolean;
  jdBringIn: boolean;
  gapAnswered: boolean;
  importParsed: boolean;
  draftAdopted: boolean;
  conversation: readonly DemoConversationMessage[];
}

export function clampDemoStep(stepIndex: number): number {
  if (!Number.isFinite(stepIndex)) return 0;
  return Math.min(DEMO_COMPLETE_INDEX, Math.max(0, Math.trunc(stepIndex)));
}

export function prevStepIndex(stepIndex: number): number {
  return Math.max(0, clampDemoStep(stepIndex) - 1);
}

export function nextStepIndex(stepIndex: number): number {
  return Math.min(DEMO_COMPLETE_INDEX, clampDemoStep(stepIndex) + 1);
}

export function demoStepAt(stepIndex: number): DemoStep | null {
  if (stepIndex < 0 || stepIndex >= DEMO_TOTAL_STEPS) return null;
  return DEMO_STEPS[stepIndex] ?? null;
}

function buildConversation(step: number): DemoConversationMessage[] {
  if (step < 10) return [];
  const messages: DemoConversationMessage[] = [
    { id: "assistant-greeting", role: "assistant", text: DEMO_AI_GREETING },
  ];
  if (step >= 11) {
    messages.push(
      {
        id: "user-jd",
        role: "user",
        text: "帮我解析这份字节跳动的算法 JD",
      },
      {
        id: "assistant-jd",
        role: "assistant",
        text: "已解析 JD，推荐 2 条经历点（pt-01、pt-02）。",
        tag: "JD 匹配",
      }
    );
  }
  if (step >= 12) {
    messages.push({
      id: "assistant-jd-bring-in",
      role: "assistant",
      text: DEMO_JD_BRING_IN_MESSAGE,
      tag: "JD 匹配",
    });
  }
  if (step >= 13) {
    messages.push(
      {
        id: "user-gap",
        role: "user",
        text: "补充项目细节：抖音电商精排特征迭代的细节",
      },
      {
        id: "assistant-gap-question",
        role: "assistant",
        text: "已生成追问，请在右侧使用预设回答继续。",
        tag: "补充项目细节",
      }
    );
  }
  if (step >= 14) {
    messages.push(
      {
        id: "user-gap-answer",
        role: "user",
        text: "使用预设回答",
      },
      {
        id: "assistant-gap-result",
        role: "assistant",
        text: DEMO_GAP.createdMessage,
        tag: "补充项目细节",
      }
    );
  }
  if (step >= 15) {
    messages.push(
      {
        id: "user-import",
        role: "user",
        text: "导入简历：上传一份简历并抽取经历",
      },
      {
        id: "assistant-import-hint",
        role: "assistant",
        text: "请在右侧使用示例简历导入。",
        tag: "导入简历",
      }
    );
  }
  if (step >= 16) {
    messages.push(
      {
        id: "user-import-sample",
        role: "user",
        text: "使用示例简历导入",
      },
      {
        id: "assistant-import-result",
        role: "assistant",
        text: DEMO_IMPORT.parsedMessage,
        tag: "导入简历",
      }
    );
  }
  if (step >= 17) {
    messages.push(
      {
        id: "user-draft",
        role: "user",
        text: "优化项目描述",
      },
      {
        id: "assistant-draft-result",
        role: "assistant",
        text: "已生成草稿审阅建议，请在右侧查看并采纳。",
        tag: "草稿审阅",
      }
    );
  }
  if (step >= 18) {
    messages.push({
      id: "assistant-draft-adopted",
      role: "assistant",
      text: DEMO_DRAFT_REVIEW.adoptMessage,
      tag: "草稿审阅",
    });
  }
  return messages;
}

/** 按步骤序号派生全部演示视图状态；返回新对象，不修改任何输入或全局状态。 */
export function deriveDemoView(stepIndex: number): DemoView {
  const step = clampDemoStep(stepIndex);
  const scene: DemoScene =
    step === 0 ? "resumes" : step >= DEMO_COMPLETE_INDEX ? "complete" : "workspace";
  const modalOpen = (step >= 2 && step <= 5) || (step >= 9 && step <= 17);
  let activeTab: DemoModalTab | null = null;
  if (step >= 2 && step <= 3) activeTab = "overview";
  else if ((step >= 4 && step <= 5) || step === 9) activeTab = "snapshot";
  else if (step >= 10 && step <= 17) activeTab = "ai";

  const selectedPointIds: readonly string[] =
    step < 3 ? [] : step < 12 ? ["pt-01"] : ["pt-01", "pt-02"];

  const snapshotCreated = step >= 5;
  const snapshotMessage = snapshotCreated ? DEMO_SNAPSHOT_CREATED_MESSAGE : null;
  const viewingSnapshot = step >= 6;
  const exportMenuOpen = step === 7;
  const exportMessage = step >= 8 ? DEMO_EXPORT_PNG_MESSAGE : null;

  let aiSection: DemoAiSection = null;
  if (step >= 11 && step <= 12) aiSection = "jd";
  else if (step >= 13 && step <= 14) aiSection = "gap";
  else if (step >= 15 && step <= 16) aiSection = "import";
  else if (step >= 17) aiSection = "draft";

  const aiWelcome = modalOpen && activeTab === "ai" && aiSection === null;
  const jdBringIn = step >= 12;
  const gapAnswered = step >= 14;
  const importParsed = step >= 16;
  const draftAdopted = step >= DEMO_COMPLETE_INDEX;

  return {
    stepIndex: step,
    scene,
    modalOpen,
    activeTab,
    selectedPointIds,
    snapshotCreated,
    snapshotMessage,
    viewingSnapshot,
    exportMenuOpen,
    exportMessage,
    aiSection,
    aiWelcome,
    jdBringIn,
    gapAnswered,
    importParsed,
    draftAdopted,
    conversation: buildConversation(step),
  };
}
