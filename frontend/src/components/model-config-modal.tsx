"use client";

import { useState, useEffect, useRef } from "react";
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

import type { ModelConfig } from "@/types";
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

interface ConfigDraft {
  baseUrl: string;
  defaultModel: string;
  instructorModel: string;
}

function draftFromConfig(config: ModelConfig): ConfigDraft {
  return {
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
  const [testResult, setTestResult] = useState<"success" | "error" | null>(null);
  const [testMessage, setTestMessage] = useState("");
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
    setTestResult(null);
    setTestMessage("");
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
    setTestResult(null);
    setTestMessage("");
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

  const handleApiKeyChange = (value: string) => {
    setApiKeyInput(value);
    markEdited();
  };

  const closeModal = () => {
    setApiKeyInput("");
    setHasChanges(false);
    setTestResult(null);
    setTestMessage("");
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
      const data = await apiClient.testConnection({
        ...(apiKey ? { api_key: apiKey } : {}),
        base_url: draft.baseUrl,
        model: draft.defaultModel,
      });

      if (data.success) {
        setTestResult("success");
        setTestMessage(`连接成功！模型响应: ${data.response || "OK"}`);
      } else {
        setTestResult("error");
        setTestMessage(data.error || "连接失败，请检查配置");
      }
    } catch (error) {
      setTestResult("error");
      setTestMessage(`连接错误: ${error instanceof Error ? error.message : "未知错误"}`);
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

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="sm:max-w-[600px] max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Settings className="w-5 h-5 text-blue-600" />
            模型 API 配置
          </DialogTitle>
          <DialogDescription>
            配置 AI 模型名称、API 密钥与端点，支持 OpenAI 兼容的 API 服务
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-6 py-4">
          <Card className="p-4 bg-blue-50 border-blue-200">
            <div className="flex items-start gap-2">
              <Info className="w-4 h-4 text-blue-600 mt-0.5" />
              <div className="text-sm text-blue-700">
                <p className="font-medium mb-1">配置说明</p>
                <ul className="list-disc list-inside space-y-1 text-xs">
                  <li>支持任意 OpenAI 兼容格式的 API 服务</li>
                  <li>配置写入服务器 .env，保存后立即生效，页面不回显已保存的 API 密钥</li>
                  <li>保存时 API 密钥留空不会覆盖已保存的密钥</li>
                </ul>
              </div>
            </div>
          </Card>

          <div className="space-y-4">
            <div className="space-y-2">
              <label htmlFor="model-api-key" className="text-sm font-medium flex items-center gap-1">
                <Key className="w-4 h-4" />
                API 密钥
              </label>
              <p className="text-sm">
                {config.hasApiKey ? "服务器已配置" : "服务器未配置"}
              </p>
              <Input
                id="model-api-key"
                type="password"
                autoComplete="new-password"
                placeholder={config.hasApiKey ? "留空则保持已保存的密钥" : "请输入 API 密钥"}
                value={apiKeyInput}
                onChange={(e) => handleApiKeyChange(e.target.value)}
              />
              <p className="text-xs text-slate-500">
                输入的新密钥只保存到服务器 .env，保存或测试后不在页面保留
              </p>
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
                        确认清除服务器上已保存的 API 密钥？清除后将无法调用模型，需要重新填写密钥。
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

          {testResult && (
            <Card
              className={`p-4 ${
                testResult === "success"
                  ? "bg-green-50 border-green-200"
                  : "bg-red-50 border-red-200"
              }`}
            >
              <div className="flex items-start gap-2">
                {testResult === "success" ? (
                  <CheckCircle className="w-4 h-4 text-green-600 mt-0.5" />
                ) : (
                  <AlertCircle className="w-4 h-4 text-red-600 mt-0.5" />
                )}
                <div className="text-sm">
                  <p
                    className={`font-medium ${
                      testResult === "success" ? "text-green-700" : "text-red-700"
                    }`}
                  >
                    {testResult === "success" ? "连接成功" : "连接失败"}
                  </p>
                  <p
                    className={`${
                      testResult === "success" ? "text-green-600" : "text-red-600"
                    }`}
                  >
                    {testMessage}
                  </p>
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
            className="bg-blue-600 hover:bg-blue-700"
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
