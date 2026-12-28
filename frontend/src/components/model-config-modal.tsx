"use client";

import { useState, useEffect, useRef } from "react";
import Link from "next/link";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Settings,
  Key,
  Globe,
  Cpu,
  CheckCircle,
  Loader2,
  AlertCircle,
  Info,
} from "lucide-react";
import { apiClient } from "@/lib/api-client";

import type { ModelConfig, ProviderId, TestConnectionResult } from "@/types";
import type { ModelConfigSaveInput } from "@/hooks/useModelConfig";

export type { ModelConfig };

interface ModelConfigModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  config: ModelConfig;
  isLoaded: boolean;
  onSave: (config: ModelConfigSaveInput) => Promise<void>;
  onClearKey: () => Promise<void>;
}

interface ProviderOption {
  value: ProviderId;
  label: string;
  suggestedBaseUrl: string;
  local?: boolean;
}

const PROVIDER_OPTIONS: ProviderOption[] = [
  {
    value: "auto",
    label: "自动识别",
    suggestedBaseUrl: "https://api.openai.com/v1",
  },
  { value: "openai", label: "OpenAI", suggestedBaseUrl: "https://api.openai.com/v1" },
  { value: "moonshot", label: "Moonshot", suggestedBaseUrl: "https://api.moonshot.cn/v1" },
  { value: "deepseek", label: "DeepSeek", suggestedBaseUrl: "https://api.deepseek.com/v1" },
  {
    value: "ollama",
    label: "Ollama",
    suggestedBaseUrl: "http://localhost:11434/v1",
    local: true,
  },
  {
    value: "vllm",
    label: "vLLM",
    suggestedBaseUrl: "http://localhost:8000/v1",
    local: true,
  },
  { value: "custom", label: "自定义", suggestedBaseUrl: "" },
];

function normalizeProvider(value: string): ProviderId {
  return PROVIDER_OPTIONS.some((option) => option.value === value)
    ? (value as ProviderId)
    : "auto";
}

function isLoopbackBaseUrl(value: string): boolean {
  try {
    const hostname = new URL(value.trim()).hostname.toLowerCase();
    return hostname === "localhost" || hostname === "127.0.0.1" || hostname === "::1" || hostname === "[::1]";
  } catch {
    return false;
  }
}

function roleLabel(role: TestConnectionResult["role"]): string {
  return role === "instructor" ? "结构化输出模型" : "默认模型";
}

interface TestOutcome {
  success: boolean;
  message: string;
  results: TestConnectionResult[];
}

interface ConfigDraft {
  provider: ProviderId;
  baseUrl: string;
  defaultModel: string;
  instructorModel: string;
}

function draftFromConfig(config: ModelConfig): ConfigDraft {
  return {
    provider: config.provider,
    baseUrl: config.baseUrl,
    defaultModel: config.defaultModel,
    instructorModel: config.instructorModel,
  };
}

export function ModelConfigModal({
  open,
  onOpenChange,
  config,
  isLoaded,
  onSave,
  onClearKey,
}: ModelConfigModalProps) {
  const [draft, setDraft] = useState<ConfigDraft>(() => draftFromConfig(config));
  const [apiKeyInput, setApiKeyInput] = useState("");
  const [isTesting, setIsTesting] = useState(false);
  const [testOutcome, setTestOutcome] = useState<TestOutcome | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [actionError, setActionError] = useState("");
  const [hasChanges, setHasChanges] = useState(false);
  const [showClearConfirm, setShowClearConfirm] = useState(false);
  const [isClearing, setIsClearing] = useState(false);

  const configRef = useRef(config);
  configRef.current = config;
  const isLoadedRef = useRef(isLoaded);
  isLoadedRef.current = isLoaded;
  const userEditedRef = useRef(false);
  const lateSyncDoneRef = useRef(false);

  useEffect(() => {
    if (open) {
      setDraft(draftFromConfig(configRef.current));
      userEditedRef.current = false;
      lateSyncDoneRef.current = isLoadedRef.current;
    } else {
      userEditedRef.current = false;
      lateSyncDoneRef.current = false;
    }
    setApiKeyInput("");
    setHasChanges(false);
    setTestOutcome(null);
    setActionError("");
    setShowClearConfirm(false);
    setIsClearing(false);
  }, [open]);

  useEffect(() => {
    if (!open || !isLoaded || userEditedRef.current || lateSyncDoneRef.current) {
      return;
    }
    setDraft(draftFromConfig(config));
    lateSyncDoneRef.current = true;
  }, [open, isLoaded, config]);

  const clearTransientFeedback = () => {
    setTestOutcome(null);
    setActionError("");
  };

  const markEdited = () => {
    userEditedRef.current = true;
    setHasChanges(true);
    clearTransientFeedback();
  };

  const handleFieldChange = (field: keyof ConfigDraft, value: string) => {
    setDraft((prev) => ({ ...prev, [field]: value }));
    markEdited();
  };

  const handleProviderChange = (value: string) => {
    const provider = normalizeProvider(value);
    setDraft((prev) => {
      const previous = PROVIDER_OPTIONS.find((option) => option.value === prev.provider);
      const next = PROVIDER_OPTIONS.find((option) => option.value === provider);
      const previousSuggested = previous?.suggestedBaseUrl || "";
      const nextSuggested = next?.suggestedBaseUrl || "";
      const currentBase = prev.baseUrl.trim();
      const replaceBase =
        currentBase === "" ||
        (previousSuggested !== "" && currentBase === previousSuggested);
      return {
        ...prev,
        provider,
        baseUrl: replaceBase && nextSuggested ? nextSuggested : prev.baseUrl,
      };
    });
    markEdited();
  };

  const handleApiKeyChange = (value: string) => {
    setApiKeyInput(value);
    markEdited();
  };

  const closeModal = () => {
    setApiKeyInput("");
    setHasChanges(false);
    setTestOutcome(null);
    setActionError("");
    setShowClearConfirm(false);
    setIsClearing(false);
    userEditedRef.current = false;
    onOpenChange(false);
  };

  const handleOpenChange = (nextOpen: boolean) => {
    if (!nextOpen) {
      closeModal();
      return;
    }
    onOpenChange(true);
  };

  const handleTestConnection = async () => {
    setIsTesting(true);
    clearTransientFeedback();

    try {
      const apiKey = apiKeyInput.trim();
      const instructorModel = draft.instructorModel.trim();
      const data = await apiClient.testConnection({
        provider: draft.provider,
        ...(apiKey ? { api_key: apiKey } : {}),
        base_url: draft.baseUrl,
        model: draft.defaultModel,
        ...(instructorModel ? { instructor_model: instructorModel } : {}),
      });

      const fallbackResult: TestConnectionResult = {
        role: "default",
        model: data.model_used || draft.defaultModel,
        success: data.success,
        response: data.success ? data.response || "连接成功" : null,
        error: data.success ? null : data.error || "连接失败，请检查配置",
        error_type: data.error_type || null,
        latency_ms: 0,
      };
      const results = data.results?.length ? data.results : [fallbackResult];
      setTestOutcome({
        success: data.success,
        message: data.success
          ? data.response || "连接成功"
          : data.error || "连接失败，请检查配置",
        results,
      });
    } catch (error) {
      setTestOutcome({
        success: false,
        message: `连接错误: ${error instanceof Error ? error.message : "未知错误"}`,
        results: [],
      });
    } finally {
      setIsTesting(false);
    }
  };

  const handleSave = async () => {
    setIsSaving(true);
    setActionError("");
    try {
      const apiKey = apiKeyInput.trim();
      await onSave({
        provider: draft.provider,
        baseUrl: draft.baseUrl,
        defaultModel: draft.defaultModel,
        instructorModel: draft.instructorModel,
        ...(apiKey ? { apiKey } : {}),
      });
      closeModal();
    } catch (error) {
      setActionError(`保存失败: ${error instanceof Error ? error.message : "未知错误"}`);
    } finally {
      setIsSaving(false);
    }
  };

  const handleClearKey = async () => {
    setIsClearing(true);
    clearTransientFeedback();

    try {
      await onClearKey();
      setApiKeyInput("");
      setShowClearConfirm(false);
      const current = configRef.current;
      setHasChanges(
        draft.provider !== current.provider ||
          draft.baseUrl !== current.baseUrl ||
          draft.defaultModel !== current.defaultModel ||
          draft.instructorModel !== current.instructorModel
      );
    } catch {
      setActionError("清除 API 密钥失败，请稍后重试");
    } finally {
      setIsClearing(false);
    }
  };

  const selectedProvider =
    PROVIDER_OPTIONS.find((option) => option.value === draft.provider) || PROVIDER_OPTIONS[0];
  const localProviderHint =
    selectedProvider.local === true || isLoopbackBaseUrl(draft.baseUrl);
  const keyStatusText = config.hasApiKey
    ? "服务器已配置"
    : config.requiresApiKey
      ? "服务器未配置"
      : "服务器未配置密钥（本地服务无需密钥，AI 功能仍可使用）";

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="sm:max-w-[600px] max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Settings className="w-5 h-5 text-ink" />
            模型 API 配置
          </DialogTitle>
          <DialogDescription>
            配置 AI 模型名称、API 密钥与端点，支持 OpenAI 兼容的 API 服务
          </DialogDescription>
          <Link
            href="/admin/accounts"
            className="inline-flex w-fit items-center gap-1.5 text-sm font-medium text-link underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-link focus-visible:ring-offset-2"
          >
            账号管理
          </Link>
        </DialogHeader>

        <div className="space-y-6 py-4">
          <Card className="p-4 border-hairline bg-hairline-soft">
            <div className="flex items-start gap-2">
              <Info className="w-4 h-4 text-link mt-0.5 shrink-0" />
              <div className="text-sm text-body">
                <p className="font-medium mb-1">配置说明</p>
                <ul className="list-disc list-inside space-y-1 text-xs">
                  <li>支持任意 OpenAI 兼容格式的 API 服务</li>
                  <li>配置写入服务器 .env，保存后立即生效，页面不回显已保存的 API 密钥</li>
                  <li>保存时 API 密钥留空不会覆盖已保存的密钥</li>
                  <li>Ollama、vLLM 或回环地址等本地服务可不填密钥</li>
                </ul>
              </div>
            </div>
          </Card>

          <div className="space-y-4">
            <div className="space-y-2">
              <label htmlFor="model-provider" className="text-sm font-medium flex items-center gap-1">
                <Globe className="w-4 h-4" />
                服务提供商
              </label>
              <Select value={draft.provider} onValueChange={handleProviderChange}>
                <SelectTrigger id="model-provider">
                  <SelectValue placeholder="自动识别" />
                </SelectTrigger>
                <SelectContent>
                  {PROVIDER_OPTIONS.map((option) => (
                    <SelectItem key={option.value} value={option.value}>
                      {option.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <p className="text-xs text-slate-500">
                写入服务器 .env 的 FLUXCV_PROVIDER；自动识别会按 Base URL 判断服务商
              </p>
            </div>

            <div className="space-y-2">
              <label htmlFor="model-api-key" className="text-sm font-medium flex items-center gap-1">
                <Key className="w-4 h-4" />
                API 密钥
              </label>
              <p className="text-sm break-words">
                {keyStatusText}
              </p>
              <Input
                id="model-api-key"
                type="password"
                autoComplete="new-password"
                placeholder={config.hasApiKey ? "留空则保持已保存的密钥" : "请输入 API 密钥"}
                value={apiKeyInput}
                onChange={(e) => handleApiKeyChange(e.target.value)}
              />
              <p className="text-xs text-body">
                输入的新密钥只保存到服务器 .env，保存或测试后不在页面保留
              </p>
              {localProviderHint && (
                <p className="text-xs text-link-deep">
                  本地服务（Ollama、vLLM 或回环地址）可不填密钥，服务端会使用占位密钥
                </p>
              )}
              {config.hasApiKey && (
                <div className="space-y-2">
                  {!showClearConfirm ? (
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      className="text-red-600 border-red-200 hover:text-red-700"
                      onClick={() => {
                        setActionError("");
                        setShowClearConfirm(true);
                      }}
                      disabled={isClearing}
                    >
                      清除 API 密钥
                    </Button>
                  ) : (
                    <div className="rounded-md border border-red-200 bg-red-50 p-3 space-y-2">
                      <p className="text-sm text-red-700">
                        确认清除服务器上已保存的 API 密钥？需要密钥的服务商清除后将无法调用模型，需重新填写密钥；本地免 Key 服务不受影响。
                      </p>
                      <div className="flex gap-2">
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          onClick={() => setShowClearConfirm(false)}
                          disabled={isClearing}
                        >
                          取消
                        </Button>
                        <Button
                          type="button"
                          variant="destructive"
                          size="sm"
                          onClick={handleClearKey}
                          disabled={isClearing}
                        >
                          {isClearing ? (
                            <>
                              <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                              清除中...
                            </>
                          ) : (
                            "确认清除"
                          )}
                        </Button>
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>

            <div className="space-y-2">
              <label htmlFor="model-base-url" className="text-sm font-medium flex items-center gap-1">
                <Globe className="w-4 h-4" />
                API 端点 (Base URL)
              </label>
              <Input
                id="model-base-url"
                placeholder="https://api.openai.com/v1"
                value={draft.baseUrl}
                onChange={(e) => handleFieldChange("baseUrl", e.target.value)}
              />
              <p className="text-xs text-slate-500">
                写入服务器 .env 的 FLUXCV_BASE_URL，例如 https://api.openai.com/v1
              </p>
            </div>

            <div className="space-y-2">
              <label htmlFor="model-default-model" className="text-sm font-medium flex items-center gap-1">
                <Cpu className="w-4 h-4" />
                默认模型
              </label>
              <Input
                id="model-default-model"
                placeholder="gpt-4o-mini"
                value={draft.defaultModel}
                onChange={(e) => handleFieldChange("defaultModel", e.target.value)}
              />
              <p className="text-xs text-slate-500">
                例如: gpt-4o, MiniMax-M2.5, moonshot-v1-8k
              </p>
            </div>

            <div className="space-y-2">
              <label
                htmlFor="model-instructor-model"
                className="text-sm font-medium flex items-center gap-1"
              >
                <Cpu className="w-4 h-4" />
                结构化输出模型
                <Badge variant="secondary" className="text-xs">可选</Badge>
              </label>
              <p className="text-xs text-slate-500">
                用于需要结构化输出的场景（如 STAR 提取），留空则使用默认模型
              </p>
              <Input
                id="model-instructor-model"
                placeholder="留空则使用默认模型"
                value={draft.instructorModel}
                onChange={(e) => handleFieldChange("instructorModel", e.target.value)}
              />
            </div>
          </div>

          {testOutcome && (
            <Card
              className={`p-4 ${
                testOutcome.success
                  ? "bg-green-50 border-green-200"
                  : "bg-red-50 border-red-200"
              }`}
            >
              <div className="flex items-start gap-2">
                {testOutcome.success ? (
                  <CheckCircle className="w-4 h-4 text-green-600 mt-0.5 shrink-0" />
                ) : (
                  <AlertCircle className="w-4 h-4 text-red-600 mt-0.5 shrink-0" />
                )}
                <div className="text-sm min-w-0 flex-1">
                  <p
                    className={`font-medium ${
                      testOutcome.success ? "text-green-700" : "text-red-700"
                    }`}
                  >
                    {testOutcome.success ? "连接成功" : "连接失败"}
                  </p>
                  <p
                    className={`break-words ${
                      testOutcome.success ? "text-green-600" : "text-red-600"
                    }`}
                  >
                    {testOutcome.message}
                  </p>
                  {testOutcome.results.length > 0 && (
                    <ul className="mt-2 space-y-1.5">
                      {testOutcome.results.map((item, index) => (
                        <li
                          key={`${item.role}-${item.model}-${index}`}
                          className="flex items-start gap-1.5 min-w-0"
                        >
                          {item.success ? (
                            <CheckCircle className="w-3.5 h-3.5 text-green-600 mt-0.5 shrink-0" />
                          ) : (
                            <AlertCircle className="w-3.5 h-3.5 text-red-600 mt-0.5 shrink-0" />
                          )}
                          <div className="min-w-0">
                            <p
                              className={`font-medium break-words ${
                                item.success ? "text-green-700" : "text-red-700"
                              }`}
                            >
                              {roleLabel(item.role)}：{item.model}
                            </p>
                            <p
                              className={`break-words ${
                                item.success ? "text-green-600" : "text-red-600"
                              }`}
                            >
                              {item.success
                                ? item.response || "连接成功"
                                : item.error || "连接失败，请检查配置"}
                              {typeof item.latency_ms === "number" && item.latency_ms > 0
                                ? `（${item.latency_ms} ms）`
                                : ""}
                            </p>
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            </Card>
          )}

          {actionError && (
            <Card className="p-4 bg-red-50 border-red-200">
              <div className="flex items-start gap-2">
                <AlertCircle className="w-4 h-4 text-red-600 mt-0.5" />
                <div className="text-sm">
                  <p className="font-medium text-red-700">操作失败</p>
                  <p className="text-red-600">{actionError}</p>
                </div>
              </div>
            </Card>
          )}
        </div>

        <DialogFooter className="gap-2 sm:gap-0">
          <Button
            variant="outline"
            onClick={handleTestConnection}
            disabled={isTesting}
          >
            {isTesting ? (
              <>
                <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                测试中...
              </>
            ) : (
              <>
                <CheckCircle className="w-4 h-4 mr-2" />
                测试连接
              </>
            )}
          </Button>
          <Button variant="outline" onClick={closeModal}>
            取消
          </Button>
          <Button
            onClick={handleSave}
            disabled={isSaving || !hasChanges}
            className="bg-ink text-white hover:bg-ink/85"
          >
            {isSaving ? (
              <>
                <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                保存中...
              </>
            ) : (
              <>
                <Settings className="w-4 h-4 mr-2" />
                保存配置
              </>
            )}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
