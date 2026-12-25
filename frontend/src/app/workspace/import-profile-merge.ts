/**
 * 档案候选合并与默认勾选纯函数（变更 import-profile-candidates）。
 *
 * 唯一归一键与后端 `cleaning.norm` 一致：NFKC、去标点与空白、casefold。
 * 无 I/O、无状态，供 hook 与单测复用。
 */

import type {
  BasicInfo,
  Certificate,
  Education,
  ImportCertificateCandidate,
  ImportEducationCandidate,
  ImportProfileCandidates,
  ProfilePatch,
  UserProfile,
} from "../../types/index.ts";

// 与后端 cleaning.norm 一致：NFKC、去标点与空白、casefold
// 逐码点按大小写可分性判断字母（数字用 ASCII 与全角/常见数字区），兼容 ES5 target
function isLetter(cp: number): boolean {
  return cp >= 0x4e00 && cp <= 0x9fff; // CJK 统一表意文字（简历主要中文场景）
}

function isWordCodePoint(cp: number): boolean {
  const ch = String.fromCodePoint(cp);
  if (ch.toLocaleLowerCase() !== ch.toLocaleUpperCase()) return true; // 有大小写的字母
  if (isLetter(cp)) return true;
  if (cp >= 48 && cp <= 57) return true; // ASCII 数字
  if (cp >= 0x0660 && cp <= 0x0669) return true; // 阿拉伯-印度数字
  if (cp >= 0x06f0 && cp <= 0x06f9) return true; // 扩展阿拉伯-印度数字
  return false;
}

export function norm(value: unknown): string {
  if (value === null || value === undefined) return "";
  return Array.from(String(value).normalize("NFKC"))
    .filter((ch) => isWordCodePoint(ch.codePointAt(0)!))
    .join("")
    .toLocaleLowerCase();
}

export interface BasicCandidateRow {
  key: keyof BasicInfo;
  label: string;
  value: string;
  checked: boolean;
  exists: boolean;
}

export interface ListCandidateRow<T = string> {
  value: T;
  checked: boolean;
  exists: boolean;
  detailDiffers?: boolean;
}

export interface EducationCandidateRow {
  candidate: ImportEducationCandidate;
  checked: boolean;
  exists: boolean;
}

export interface CertificateCandidateRow {
  candidate: ImportCertificateCandidate;
  checked: boolean;
  exists: boolean;
  detailDiffers: boolean;
}

export interface ProfileSelection {
  basics: BasicCandidateRow[];
  education: EducationCandidateRow[];
  skills: ListCandidateRow[];
  honors: ListCandidateRow[];
  certificates: CertificateCandidateRow[];
  selfEvaluation: { value: string; checked: boolean; exists: boolean };
}

const BASIC_LABELS: Record<keyof BasicInfo, string> = {
  name: "姓名",
  phone: "电话",
  email: "邮箱",
};
const BASIC_KEYS: Array<keyof BasicInfo> = ["name", "phone", "email"];

export function educationKey(item: {
  school?: string | null;
  major?: string | null;
  degree?: string | null;
  time?: string | null;
} | null | undefined): string {
  if (!item) return "|||";
  return [
    norm(item.school),
    norm(item.major),
    norm(item.degree),
    norm(item.time),
  ].join("|");
}

export function certificateKey(name: unknown): string {
  return norm(name);
}

function findEducation(profile: UserProfile | null, key: string): Education | undefined {
  if (!profile) return undefined;
  return profile.education.find((item) => educationKey(item) === key);
}

function findCertificate(profile: UserProfile | null, key: string): Certificate | undefined {
  if (!profile) return undefined;
  return profile.certificates.find((item) => certificateKey(item.name) === key);
}

/**
 * 从候选与当前档案（null 表示基线未取到）构造逐项勾选状态：
 * 空档案且候选非空→勾选；已填→不勾；命中已存在→禁用勾选（checked=false、exists=true）。
 */
export function buildProfileSelection(
  candidates: ImportProfileCandidates,
  profile: UserProfile | null
): ProfileSelection {
  const hasProfile = profile !== null;
  const basics: BasicCandidateRow[] = BASIC_KEYS.map((key) => {
    const value = candidates.basic_info?.[key]?.trim() || "";
    const exists = hasProfile ? Boolean(profile.basic_info?.[key]?.trim()) : false;
    return {
      key,
      label: BASIC_LABELS[key],
      value,
      checked: Boolean(value) && hasProfile && !exists,
      exists,
    };
  });

  const skillSet = new Set((profile?.skills ?? []).map(norm));
  const honorSet = new Set((profile?.honors ?? []).map(norm));

  const education: EducationCandidateRow[] = (candidates.education ?? []).map((candidate) => {
    const key = educationKey(candidate);
    const exists = hasProfile && findEducation(profile, key) !== undefined;
    return { candidate, checked: hasProfile && !exists, exists, detailDiffers: false };
  });

  const skills: ListCandidateRow[] = (candidates.skills ?? []).map((value) => {
    const exists = skillSet.has(norm(value));
    return { value, checked: hasProfile && !exists, exists };
  });

  const honors: ListCandidateRow[] = (candidates.honors ?? []).map((value) => {
    const exists = honorSet.has(norm(value));
    return { value, checked: hasProfile && !exists, exists };
  });

  const certificates: CertificateCandidateRow[] = (candidates.certificates ?? []).map((candidate) => {
    const key = certificateKey(candidate.name);
    const existing = findCertificate(profile, key);
    const exists = existing !== undefined;
    const detailDiffers = exists && norm(candidate.detail) !== norm(existing?.detail);
    return { candidate, checked: hasProfile && !exists, exists, detailDiffers };
  });

  const selfValue = candidates.self_evaluation?.trim() || "";
  const selfExists = hasProfile ? Boolean(profile.self_evaluation?.trim()) : false;
  return {
    basics,
    education,
    skills,
    honors,
    certificates,
    selfEvaluation: {
      value: selfValue,
      checked: Boolean(selfValue) && hasProfile && !selfExists,
      exists: selfExists,
    },
  };
}

/** 实际生效项数：新增条目数 + 覆盖的单值字段数；已存在项不计入。 */
export function countEffectiveItems(selection: ProfileSelection): number {
  return (
    selection.basics.filter((row) => row.checked && row.value && !row.exists).length +
    selection.education.filter((row) => row.checked && !row.exists).length +
    selection.skills.filter((row) => row.checked && !row.exists).length +
    selection.honors.filter((row) => row.checked && !row.exists).length +
    selection.certificates.filter((row) => row.checked && !row.exists).length +
    (selection.selfEvaluation.checked &&
    selection.selfEvaluation.value &&
    !selection.selfEvaluation.exists
      ? 1
      : 0)
  );
}

/** 按最终载荷与当前档案统计实际生效项数（新增条目数 + 覆盖的单值字段数）。 */
export function countPatchItems(patch: ProfilePatch, current: UserProfile): number {
  let count = 0;
  if (patch.basic_info) {
    for (const key of BASIC_KEYS) {
      if (patch.basic_info[key] !== (current.basic_info?.[key] ?? "")) count += 1;
    }
  }
  if (patch.education) count += patch.education.length - (current.education?.length ?? 0);
  if (patch.skills) count += patch.skills.length - (current.skills?.length ?? 0);
  if (patch.honors) count += patch.honors.length - (current.honors?.length ?? 0);
  if (patch.certificates) count += patch.certificates.length - (current.certificates?.length ?? 0);
  if (patch.self_evaluation !== undefined && patch.self_evaluation !== (current.self_evaluation ?? "")) {
    count += 1;
  }
  return count;
}

/** 构造只含实际改动顶层字段的部分更新载荷；现有列表原对象透传、候选去重追加。 */
export function mergeProfileSelection(
  selection: ProfileSelection,
  current: UserProfile
): ProfilePatch {
  const patch: ProfilePatch = { user_id: current.user_id };

  const chosenBasics = selection.basics.filter((row) => row.checked && row.value && !row.exists);
  if (chosenBasics.length > 0) {
    const basic: BasicInfo = {
      name: current.basic_info?.name ?? "",
      phone: current.basic_info?.phone ?? "",
      email: current.basic_info?.email ?? "",
    };
    for (const row of chosenBasics) {
      basic[row.key] = row.value;
    }
    patch.basic_info = basic;
  }

  const existingEducation = Array.isArray(current.education) ? current.education : [];
  const existingEduKeys = new Set(existingEducation.map(educationKey));
  const appendedEducation: Education[] = [];
  for (const row of selection.education) {
    if (!row.checked || row.exists || existingEduKeys.has(educationKey(row.candidate))) continue;
    const c = row.candidate;
    appendedEducation.push({
      school: c.school ?? "",
      major: c.major ?? "",
      degree: c.degree ?? "",
      time: c.time ?? "",
      gpa: c.gpa ?? null,
      ranking: c.ranking ?? "",
      courses: [],
    });
  }
  if (appendedEducation.length > 0) {
    patch.education = [...existingEducation, ...appendedEducation];
  }

  const existingSkills = Array.isArray(current.skills) ? current.skills : [];
  const skillSet = new Set(existingSkills.map(norm));
  const appendedSkills: string[] = [];
  for (const row of selection.skills) {
    const key = norm(row.value);
    if (!row.checked || row.exists || !key || skillSet.has(key)) continue;
    skillSet.add(key);
    appendedSkills.push(row.value);
  }
  if (appendedSkills.length > 0) {
    patch.skills = [...existingSkills, ...appendedSkills];
  }

  const existingHonors = Array.isArray(current.honors) ? current.honors : [];
  const honorSet = new Set(existingHonors.map(norm));
  const appendedHonors: string[] = [];
  for (const row of selection.honors) {
    const key = norm(row.value);
    if (!row.checked || row.exists || !key || honorSet.has(key)) continue;
    honorSet.add(key);
    appendedHonors.push(row.value);
  }
  if (appendedHonors.length > 0) {
    patch.honors = [...existingHonors, ...appendedHonors];
  }

  const existingCertificates = Array.isArray(current.certificates) ? current.certificates : [];
  const certSet = new Set(existingCertificates.map((c) => certificateKey(c.name)));
  const appendedCertificates: Certificate[] = [];
  for (const row of selection.certificates) {
    const key = certificateKey(row.candidate.name);
    if (!row.checked || row.exists || !key || certSet.has(key)) continue;
    certSet.add(key);
    appendedCertificates.push({
      name: row.candidate.name,
      detail: row.candidate.detail ?? "",
    });
  }
  if (appendedCertificates.length > 0) {
    patch.certificates = [...existingCertificates, ...appendedCertificates];
  }

  if (
    selection.selfEvaluation.checked &&
    selection.selfEvaluation.value &&
    !selection.selfEvaluation.exists
  ) {
    patch.self_evaluation = selection.selfEvaluation.value;
  }

  return patch;
}
