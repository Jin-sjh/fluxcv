/**
 * 演示模式步骤定义与派生视图纯函数测试：
 *   node --experimental-strip-types src/app/demo/demo-steps.test.ts
 */

import assert from "node:assert/strict";
import {
  DEMO_COMPLETE_INDEX,
  DEMO_STEPS,
  DEMO_TOTAL_STEPS,
  clampDemoStep,
  demoStepAt,
  deriveDemoView,
  nextStepIndex,
  prevStepIndex,
} from "./demo-steps.ts";
import {
  DEMO_CREATED_SNAPSHOT,
  DEMO_DRAFT_REVIEW,
  DEMO_EXPORT_PNG_MESSAGE,
  DEMO_GAP,
  DEMO_IMPORT,
  DEMO_JD,
  DEMO_JD_BRING_IN_MESSAGE,
  DEMO_JD_RECOMMENDED_POINT_IDS,
  DEMO_POINTS,
  DEMO_PROFILE,
  DEMO_PROJECTS,
  DEMO_RESUMES,
  DEMO_SNAPSHOT_CREATED_MESSAGE,
} from "./demo-data.ts";

let passed = 0;
function test(name: string, fn: () => void): void {
  fn();
  passed += 1;
  console.log(`PASS ${name}`);
}

test("预置数据为张明档案、6 个项目、18 个经历点与 3 份简历", () => {
  assert.equal(DEMO_PROFILE.name, "张明");
  assert.equal(DEMO_PROFILE.education[0]?.school, "南京大学");
  assert.equal(DEMO_PROFILE.education[1]?.school, "东南大学");
  assert.equal(DEMO_PROJECTS.length, 6);
  assert.equal(DEMO_POINTS.length, 18);
  assert.equal(DEMO_RESUMES.length, 3);
  assert.ok(DEMO_POINTS.some((item) => item.id === "pt-01"));
  assert.ok(DEMO_POINTS.some((item) => item.id === "pt-02"));
  assert.equal(DEMO_CREATED_SNAPSHOT.title, "2026 届校招-算法工程师-字节跳动");
  assert.ok(DEMO_CREATED_SNAPSHOT.markup.includes("@[name](姓名: 张明)"));
  assert.equal(DEMO_JD.company, "字节跳动");
  assert.deepEqual([...DEMO_JD_RECOMMENDED_POINT_IDS], ["pt-01", "pt-02"]);
  assert.equal(DEMO_IMPORT.filename, "李雷 · 算法工程师.pdf");
});

test("演示步骤共 18 步且每步 targetId 唯一非空", () => {
  assert.equal(DEMO_STEPS.length, 18);
  assert.equal(DEMO_TOTAL_STEPS, 18);
  assert.equal(DEMO_COMPLETE_INDEX, 18);
  const ids = new Set<string>();
  DEMO_STEPS.forEach((step, index) => {
    assert.equal(step.number, index + 1);
    assert.ok(step.targetId.trim().length > 0);
    assert.ok(step.title.trim().length > 0);
    assert.ok(step.instruction.trim().length > 0);
    assert.ok(step.hintName.trim().length > 0);
    assert.ok(!ids.has(step.targetId), `重复 targetId: ${step.targetId}`);
    ids.add(step.targetId);
  });
  assert.equal(ids.size, 18);
});

test("上一步与下一步边界：第 1 步不可回退，完成态保持", () => {
  assert.equal(prevStepIndex(0), 0);
  assert.equal(prevStepIndex(1), 0);
  assert.equal(prevStepIndex(6), 5);
  assert.equal(nextStepIndex(0), 1);
  assert.equal(nextStepIndex(17), 18);
  assert.equal(nextStepIndex(18), 18);
  assert.equal(clampDemoStep(-5), 0);
  assert.equal(clampDemoStep(99), 18);
  assert.equal(demoStepAt(0)?.targetId, "resume-edit-bytedance");
  assert.equal(demoStepAt(17)?.targetId, "ai-draft-adopt");
  assert.equal(demoStepAt(18), null);
});

test("第 1 步场景为预置简历列表，其余步骤进入工作区", () => {
  const initial = deriveDemoView(0);
  assert.equal(initial.scene, "resumes");
  assert.equal(initial.modalOpen, false);
  assert.equal(initial.activeTab, null);
  assert.deepEqual(initial.selectedPointIds, []);
  assert.equal(initial.snapshotCreated, false);
  assert.equal(initial.viewingSnapshot, false);
  assert.equal(initial.exportMenuOpen, false);
  assert.equal(initial.exportMessage, null);
  assert.equal(initial.aiSection, null);
  assert.deepEqual(initial.conversation, []);

  const workspace = deriveDemoView(1);
  assert.equal(workspace.scene, "workspace");
  assert.equal(workspace.modalOpen, false);
  assert.deepEqual(workspace.selectedPointIds, []);
});

test("步骤 2 阈值：模态框展开且停在信息库", () => {
  const view = deriveDemoView(2);
  assert.equal(view.scene, "workspace");
  assert.equal(view.modalOpen, true);
  assert.equal(view.activeTab, "overview");
  assert.deepEqual(view.selectedPointIds, []);
  assert.equal(view.snapshotCreated, false);
});

test("步骤 3 阈值：pt-01 勾选，后续带入推荐点加入 pt-02", () => {
  const checked = deriveDemoView(3);
  assert.equal(checked.activeTab, "overview");
  assert.deepEqual(checked.selectedPointIds, ["pt-01"]);

  const broughtIn = deriveDemoView(12);
  assert.deepEqual(broughtIn.selectedPointIds, ["pt-01", "pt-02"]);
  assert.equal(broughtIn.jdBringIn, true);
});

test("步骤 4 阈值：切到快照面板并保留已选 1 条", () => {
  const view = deriveDemoView(4);
  assert.equal(view.modalOpen, true);
  assert.equal(view.activeTab, "snapshot");
  assert.deepEqual(view.selectedPointIds, ["pt-01"]);
  assert.equal(view.snapshotCreated, false);
});

test("步骤 5 阈值：创建快照出现卡片与成功提示", () => {
  const view = deriveDemoView(5);
  assert.equal(view.modalOpen, true);
  assert.equal(view.activeTab, "snapshot");
  assert.equal(view.snapshotCreated, true);
  assert.equal(view.snapshotMessage, DEMO_SNAPSHOT_CREATED_MESSAGE);
  assert.equal(view.viewingSnapshot, false);
});

test("步骤 6 阈值：查看快照后模态框收起并显示快照预览", () => {
  const view = deriveDemoView(6);
  assert.equal(view.modalOpen, false);
  assert.equal(view.activeTab, null);
  assert.equal(view.viewingSnapshot, true);
  assert.equal(view.snapshotCreated, true);
  assert.equal(view.exportMenuOpen, false);
});

test("步骤 7-8 阈值：导出菜单展开、PNG 结果提示与菜单收起", () => {
  const menuOpen = deriveDemoView(7);
  assert.equal(menuOpen.exportMenuOpen, true);
  assert.equal(menuOpen.exportMessage, null);
  assert.equal(menuOpen.viewingSnapshot, true);

  const exported = deriveDemoView(8);
  assert.equal(exported.exportMenuOpen, false);
  assert.equal(exported.exportMessage, DEMO_EXPORT_PNG_MESSAGE);
});

test("步骤 9-10 阈值：重新展开模态框保留快照入口，再切到 AI 主窗口", () => {
  const reopened = deriveDemoView(9);
  assert.equal(reopened.modalOpen, true);
  assert.equal(reopened.activeTab, "snapshot");
  assert.equal(reopened.snapshotCreated, true);

  const aiHome = deriveDemoView(10);
  assert.equal(aiHome.modalOpen, true);
  assert.equal(aiHome.activeTab, "ai");
  assert.equal(aiHome.aiSection, null);
  assert.equal(aiHome.aiWelcome, true);
  assert.equal(aiHome.conversation.length, 1);
});

test("步骤 11-12 阈值：JD 匹配结果与带入所选点提示", () => {
  const jd = deriveDemoView(11);
  assert.equal(jd.aiSection, "jd");
  assert.equal(jd.aiWelcome, false);
  assert.ok(jd.conversation.some((message) => message.text.includes("推荐 2 条经历点")));

  const broughtIn = deriveDemoView(12);
  assert.equal(broughtIn.aiSection, "jd");
  assert.equal(broughtIn.jdBringIn, true);
  assert.ok(
    broughtIn.conversation.some((message) => message.text === DEMO_JD_BRING_IN_MESSAGE)
  );
});

test("步骤 13-14 阈值：追问与补全经历点结果", () => {
  const asking = deriveDemoView(13);
  assert.equal(asking.aiSection, "gap");
  assert.equal(asking.gapAnswered, false);

  const answered = deriveDemoView(14);
  assert.equal(answered.aiSection, "gap");
  assert.equal(answered.gapAnswered, true);
  assert.ok(
    answered.conversation.some((message) => message.text === DEMO_GAP.createdMessage)
  );
});

test("步骤 15-16 阈值：导入文件区与示例简历解析预览", () => {
  const fileArea = deriveDemoView(15);
  assert.equal(fileArea.aiSection, "import");
  assert.equal(fileArea.importParsed, false);

  const parsed = deriveDemoView(16);
  assert.equal(parsed.aiSection, "import");
  assert.equal(parsed.importParsed, true);
  assert.ok(
    parsed.conversation.some((message) => message.text === DEMO_IMPORT.parsedMessage)
  );
});

test("步骤 17-18 阈值：草稿审阅与完成态", () => {
  const review = deriveDemoView(17);
  assert.equal(review.modalOpen, true);
  assert.equal(review.activeTab, "ai");
  assert.equal(review.aiSection, "draft");
  assert.equal(review.draftAdopted, false);

  const complete = deriveDemoView(18);
  assert.equal(complete.scene, "complete");
  assert.equal(complete.modalOpen, false);
  assert.equal(complete.activeTab, null);
  assert.equal(complete.draftAdopted, true);
  assert.ok(
    complete.conversation.some((message) => message.text === DEMO_DRAFT_REVIEW.adoptMessage)
  );
});

test("上一步与重新开始按步数回退并清空之前派生结果", () => {
  // 第 6 步回退到第 5 步：完整快照查看态消失，仍停留在快照面板
  const back = deriveDemoView(prevStepIndex(6));
  assert.equal(back.modalOpen, true);
  assert.equal(back.activeTab, "snapshot");
  assert.equal(back.viewingSnapshot, false);
  // 继续回退到第 2 步：勾选与已选计数消失
  const backToTwo = deriveDemoView(2);
  assert.deepEqual(backToTwo.selectedPointIds, []);
  assert.equal(backToTwo.snapshotCreated, false);

  // 第 10 步或第 16 步重新开始：全部派生结果清空
  for (const step of [10, 16]) {
    const restarted = deriveDemoView(0);
    assert.deepEqual(restarted, deriveDemoView(0));
    assert.notDeepEqual(deriveDemoView(step), restarted);
    assert.equal(restarted.exportMessage, null);
    assert.equal(restarted.aiSection, null);
    assert.deepEqual(restarted.conversation, []);
    assert.equal(restarted.snapshotCreated, false);
    assert.deepEqual(restarted.selectedPointIds, []);
  }

  // 完成态上一步回到第 18 步
  assert.equal(prevStepIndex(18), 17);
  assert.equal(deriveDemoView(17).scene, "workspace");
  assert.equal(deriveDemoView(prevStepIndex(18)).draftAdopted, false);
});

test("deriveDemoView 为纯函数且越界步骤被钳制", () => {
  const first = deriveDemoView(7);
  const second = deriveDemoView(7);
  assert.deepEqual(first, second);
  assert.notEqual(first, second);
  assert.deepEqual(deriveDemoView(-3), deriveDemoView(0));
  assert.deepEqual(deriveDemoView(30), deriveDemoView(18));
});

console.log(`\n${passed} tests passed`);
