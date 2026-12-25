/**
 * 档案候选合并纯函数测试（node --experimental-strip-types 可直接运行）。
 * 运行：node --experimental-strip-types src/app/workspace/import-profile-merge.test.ts
 */

import assert from "node:assert/strict";
import {
  buildProfileSelection,
  countEffectiveItems,
  mergeProfileSelection,
  norm,
  type ProfileSelection,
} from "./import-profile-merge.ts";
import type { ImportProfileCandidates, UserProfile } from "../../types/index.ts";

let passed = 0;
function test(name: string, fn: () => void) {
  fn();
  passed += 1;
  console.log(`PASS ${name}`);
}

function emptyProfile(): UserProfile {
  return {
    user_id: "u1",
    basic_info: { name: "", phone: "", email: "" },
    education: [],
    honors: [],
    skills: [],
    job_intention: { positions: [], cities: [] },
    certificates: [],
    self_evaluation: "",
  };
}

const candidates: ImportProfileCandidates = {
  basic_info: { name: "张三", phone: "13800138000", email: "zhang@example.com" },
  education: [
    {
      school: "南京大学",
      major: "计算机科学",
      degree: "硕士",
      time: "2022.09 - 2025.06",
      gpa: "3.8",
      ranking: "前 10%",
    },
  ],
  skills: ["Python", "机器学习", "沟通协作"],
  honors: ["国家奖学金"],
  certificates: [{ name: "英语六级", detail: "520" }],
  self_evaluation: "踏实认真，擅长数据分析。",
};

test("归一键与后端 cleaning.norm 一致（NFKC + 去标点空白 + casefold）", () => {
  assert.equal(norm("  Ｐｙｔｈｏｎ！ "), "python");
  assert.equal(norm("英语-六级 520"), "英语六级520");
  assert.equal(norm(null), "");
  assert.equal(norm(undefined), "");
  assert.equal(norm("南京 ⼤学"), "南京大学");
});

test("默认勾选：当前为空→勾，已填→不勾，命中已存在→禁用勾选", () => {
  const profile = emptyProfile();
  profile.basic_info.name = "李四";
  profile.skills = ["python"];
  profile.certificates = [{ name: "英语六级", detail: "480" }];

  const selection = buildProfileSelection(candidates, profile);
  assert.equal(selection.basics.length, 3);
  assert.equal(selection.basics.find((b) => b.key === "name")?.checked, false);
  assert.equal(selection.basics.find((b) => b.key === "name")?.exists, true);
  assert.equal(selection.basics.find((b) => b.key === "phone")?.checked, true);
  assert.equal(selection.selfEvaluation.checked, true);

  assert.equal(selection.education.length, 1);
  assert.equal(selection.education[0].checked, true);
  assert.equal(selection.education[0].exists, false);

  assert.equal(selection.skills.length, 3);
  assert.equal(selection.skills.find((s) => s.value === "Python")?.checked, false);
  assert.equal(selection.skills.find((s) => s.value === "Python")?.exists, true);
  assert.equal(selection.skills.find((s) => s.value === "机器学习")?.checked, true);

  assert.equal(selection.honors.length, 1);
  assert.equal(selection.honors[0].checked, true);

  assert.equal(selection.certificates.length, 1);
  assert.equal(selection.certificates[0].checked, false);
  assert.equal(selection.certificates[0].exists, true);
  assert.equal(selection.certificates[0].detailDiffers, true);

  // 已存在项即使被程序强行勾选，合并时也不得写入
  const forced: ProfileSelection = {
    ...selection,
    skills: selection.skills.map((s) => ({ ...s, checked: true })),
    certificates: selection.certificates.map((c) => ({ ...c, checked: true })),
  };
  const patch = mergeProfileSelection(forced, profile);
  assert.equal(patch.skills?.includes("Python"), false);
  assert.equal(patch.certificates, undefined);
});

test("基线拉取失败：全部候选默认不勾", () => {
  const selection = buildProfileSelection(candidates, null);
  assert.equal(selection.basics.every((b) => b.checked === false), true);
  assert.equal(selection.education.every((e) => e.checked === false), true);
  assert.equal(selection.skills.every((s) => s.checked === false), true);
  assert.equal(selection.honors.every((h) => h.checked === false), true);
  assert.equal(selection.certificates.every((c) => c.checked === false), true);
  assert.equal(selection.selfEvaluation.checked, false);
  assert.equal(countEffectiveItems(selection), 0);
});

test("basic_info 未勾子字段回填；列表去重追加且现有条目原对象透传", () => {
  const existingEdu: UserProfile["education"] = [
    {
      school: "北京大学",
      major: "数学",
      degree: "本科",
      time: "2018.09 - 2022.06",
      gpa: "3.9",
      courses: ["数学分析", "高等代数"],
      ranking: "前 5%",
    },
  ];
  const profile: UserProfile = {
    ...emptyProfile(),
    basic_info: { name: "李四", phone: "13900139000", email: "" },
    education: existingEdu,
    honors: ["校级优秀学生"],
    skills: ["Java"],
    certificates: [{ name: "计算机二级", detail: "优秀" }],
    self_evaluation: "",
  };

  const selection = buildProfileSelection(candidates, profile);
  // 只勾选 email 与 education、skills 的新项、honors、certificates、self_evaluation
  const selected: ProfileSelection = {
    basics: selection.basics.map((b) => ({ ...b, checked: b.key === "email" })),
    education: selection.education.map((e) => ({ ...e, checked: true })),
    skills: selection.skills.map((s) => ({ ...s, checked: s.exists ? false : true })),
    honors: selection.honors.map((h) => ({ ...h, checked: true })),
    certificates: selection.certificates.map((c) => ({ ...c, checked: c.exists ? false : true })),
    selfEvaluation: { ...selection.selfEvaluation, checked: true },
  };

  const patch = mergeProfileSelection(selected, profile);
  assert.deepEqual(patch.basic_info, {
    name: "李四",
    phone: "13900139000",
    email: "zhang@example.com",
  });
  assert.equal(patch.education?.length, 2);
  assert.equal(patch.education?.[0], existingEdu[0]);
  assert.deepEqual(patch.education?.[1], {
    school: "南京大学",
    major: "计算机科学",
    degree: "硕士",
    time: "2022.09 - 2025.06",
    gpa: "3.8",
    ranking: "前 10%",
    courses: [],
  });
  assert.deepEqual(patch.skills, ["Java", "Python", "机器学习", "沟通协作"]);
  assert.deepEqual(patch.honors, ["校级优秀学生", "国家奖学金"]);
  assert.deepEqual(patch.certificates, [
    { name: "计算机二级", detail: "优秀" },
    { name: "英语六级", detail: "520" },
  ]);
  assert.equal(patch.self_evaluation, "踏实认真，擅长数据分析。");
  assert.equal(patch.job_intention, undefined);
  assert.equal(patch.default_scenario, undefined);
});

test("候选教育显式 courses: [] 与 ranking 空串，避免旧条目课程/排名回填", () => {
  const profile: UserProfile = {
    ...emptyProfile(),
    education: [
      {
        school: "南京大学",
        major: "计算机科学",
        degree: "硕士",
        time: "2022.09 - 2025.06",
        gpa: "3.5",
        courses: ["旧课程"],
        ranking: "前 20%",
      },
    ],
  };
  const eduCandidate: ImportProfileCandidates = {
    ...candidates,
    education: [
      {
        school: "南京大学",
        major: "计算机科学",
        degree: "硕士",
        time: "2022.09 - 2025.06",
        gpa: "3.8",
      },
      { school: "清华大学", major: "软件工程", degree: "本科", time: "2018 - 2022" },
    ],
  };
  const selection = buildProfileSelection(eduCandidate, profile);
  assert.equal(selection.education[0].checked, false);
  assert.equal(selection.education[0].exists, true);
  assert.equal(selection.education[1].checked, true);

  const patch = mergeProfileSelection(selection, profile);
  assert.equal(patch.education?.length, 2);
  assert.equal(patch.education?.[0], profile.education[0]);
  assert.deepEqual(patch.education?.[1], {
    school: "清华大学",
    major: "软件工程",
    degree: "本科",
    time: "2018 - 2022",
    gpa: null,
    ranking: "",
    courses: [],
  });
});

test("有效项计数 N=0 时返回空载荷，不发请求", () => {
  const profile = emptyProfile();
  const selection = buildProfileSelection(candidates, profile);
  const empty: ProfileSelection = {
    basics: selection.basics.map((b) => ({ ...b, checked: false })),
    education: selection.education.map((e) => ({ ...e, checked: false })),
    skills: selection.skills.map((s) => ({ ...s, checked: false })),
    honors: selection.honors.map((h) => ({ ...h, checked: false })),
    certificates: selection.certificates.map((c) => ({ ...c, checked: false })),
    selfEvaluation: { ...selection.selfEvaluation, checked: false },
  };
  assert.equal(countEffectiveItems(empty), 0);
  assert.deepEqual(mergeProfileSelection(empty, profile), { user_id: "u1" });

  const noCandidates = buildProfileSelection(
    {
      basic_info: {},
      education: [],
      skills: [],
      honors: [],
      certificates: [],
      self_evaluation: null,
    },
    profile
  );
  assert.equal(countEffectiveItems(noCandidates), 0);
  assert.equal(selection.basics.length, 3);
});

console.log(`\n${passed} tests passed`);
