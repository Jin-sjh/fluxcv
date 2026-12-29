/**
 * 积分错误映射与建议任务错误提示单元测试（node --experimental-strip-types 可直接运行）。
 * 运行：node --experimental-strip-types src/app/workspace/ai-errors.test.ts
 */

import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

interface ResolveContext {
  parentURL?: string;
}

type NextResolve = (specifier: string, context: ResolveContext) => unknown;

interface ModuleHooksApi {
  registerHooks: (hooks: {
    resolve: (specifier: string, context: ResolveContext, nextResolve: NextResolve) => unknown;
  }) => void;
}

const { registerHooks } = (await import("node:module")) as unknown as ModuleHooksApi;

const workspaceDir = path.dirname(fileURLToPath(import.meta.url));
const srcDir = path.resolve(workspaceDir, "../..");

function resolveTypescript(base: string): string | null {
  for (const suffix of [".ts", ".tsx", "/index.ts"]) {
    const candidate = base + suffix;
    if (existsSync(candidate)) return candidate;
  }
  return null;
}

// 生产代码使用 Next.js 的 `@/` 别名和无扩展名相对导入；Node 原生 strip-types 不解析它们。
registerHooks({
  resolve(specifier, context, nextResolve) {
    if (specifier.startsWith("@/")) {
      const target = resolveTypescript(path.resolve(srcDir, specifier.slice(2)));
      if (target) return nextResolve(pathToFileURL(target).href, context);
    } else if (
      (specifier.startsWith("./") || specifier.startsWith("../")) &&
      !path.extname(specifier) &&
      context.parentURL?.startsWith("file:")
    ) {
      const target = resolveTypescript(
        path.resolve(path.dirname(fileURLToPath(context.parentURL)), specifier)
      );
      if (target) return nextResolve(pathToFileURL(target).href, context);
    }
    return nextResolve(specifier, context);
  },
});

const { APIError } = await import("../../lib/api-client.ts");
const {
  IMPORT_INPUT_INVALID_MESSAGE,
  INSUFFICIENT_CREDITS_MESSAGE,
  SUGGESTION_FAILED_MESSAGE,
  SUGGESTION_INTERRUPTED_MESSAGE,
  aiErrorMessage,
  fixedLlmReasonMessage,
  suggestionTaskErrorMessage,
} = await import("./ai-errors.ts");

let passed = 0;
function test(name: string, fn: () => void): void {
  fn();
  passed += 1;
  console.log(`PASS ${name}`);
}

function apiError(status: number, message: string, code?: string, details?: Record<string, unknown>) {
  return new APIError(status, message, details, code);
}

test("402 INSUFFICIENT_CREDITS 显示统一积分不足提示", () => {
  assert.equal(INSUFFICIENT_CREDITS_MESSAGE, "积分不足，请联系管理员调整后再试");
  const error = apiError(402, "后端原始文本", "INSUFFICIENT_CREDITS", {
    balance: 0,
    required: 1,
  });
  assert.equal(aiErrorMessage(error), INSUFFICIENT_CREDITS_MESSAGE);
  assert.equal(suggestionTaskErrorMessage(error), INSUFFICIENT_CREDITS_MESSAGE);
});

test("非积分不足的 402 保留原有错误消息", () => {
  const error = apiError(402, "其他支付错误", "OTHER_PAYMENT_ERROR");
  assert.equal(aiErrorMessage(error), "其他支付错误");
  assert.equal(suggestionTaskErrorMessage(error), SUGGESTION_FAILED_MESSAGE);
});

test("建议任务 insufficient_credits 原因映射固定提示", () => {
  assert.equal(fixedLlmReasonMessage("insufficient_credits"), INSUFFICIENT_CREDITS_MESSAGE);
});

test("既有 AI 422/503/502 固定提示不变", () => {
  assert.equal(aiErrorMessage(apiError(422, "原始校验错误")), IMPORT_INPUT_INVALID_MESSAGE);
  assert.equal(
    aiErrorMessage(apiError(503, "原始未配置错误", "LLM_NOT_CONFIGURED")),
    fixedLlmReasonMessage("not_configured")
  );
  assert.equal(
    aiErrorMessage(
      apiError(502, "原始上游错误", "LLM_FAILED", { reason: "timeout" })
    ),
    "AI 服务响应超时，请稍后重试"
  );
  assert.equal(
    aiErrorMessage(
      apiError(502, "原始上游错误", "LLM_FAILED", { reason: "invalid_output" })
    ),
    "AI 返回内容格式无效，请调整输入后重试"
  );
  assert.equal(
    aiErrorMessage(
      apiError(502, "原始上游错误", "LLM_FAILED", { reason: "unknown_reason" })
    ),
    "AI 服务调用失败，请稍后重试"
  );
  assert.equal(
    aiErrorMessage(apiError(502, "原始上游错误", "OTHER_UPSTREAM")),
    "原始上游错误"
  );
});

test("建议任务 404 与 SUGGESTION_TASK_NOT_FOUND 中断文案不变", () => {
  assert.equal(
    suggestionTaskErrorMessage(apiError(404, "任务不存在")),
    SUGGESTION_INTERRUPTED_MESSAGE
  );
  assert.equal(
    suggestionTaskErrorMessage(apiError(400, "任务不存在", "SUGGESTION_TASK_NOT_FOUND")),
    SUGGESTION_INTERRUPTED_MESSAGE
  );
  assert.equal(
    suggestionTaskErrorMessage(apiError(500, "内部错误")),
    SUGGESTION_FAILED_MESSAGE
  );
  assert.equal(suggestionTaskErrorMessage(new Error("网络错误")), SUGGESTION_FAILED_MESSAGE);
});

test("既有 fixedLlmReasonMessage 映射与未知原因兜底不变", () => {
  assert.equal(
    fixedLlmReasonMessage("not_configured"),
    "服务端尚未配置模型密钥（FLUXCV_API_KEY），请配置后重试"
  );
  assert.equal(fixedLlmReasonMessage("timeout"), "AI 服务响应超时，请稍后重试");
  assert.equal(fixedLlmReasonMessage("upstream_error"), "AI 服务调用失败，请稍后重试");
  assert.equal(
    fixedLlmReasonMessage("invalid_output"),
    "AI 返回内容格式无效，请调整输入后重试"
  );
  assert.equal(fixedLlmReasonMessage("something_else"), "AI 服务调用失败，请稍后重试");
  assert.equal(fixedLlmReasonMessage(null), "AI 服务调用失败，请稍后重试");
});

console.log(`\n${passed} tests passed`);
