"use client";

import { useState, useEffect } from "react";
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
import { SecretInput } from "@/components/ui/secret-input";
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

export interface ModelConfig {
  apiKey: string;
  baseUrl: string;
  defaultModel: string;
  instructorModel: string;
}

interface ModelConfigModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  config: ModelConfig;
  onConfigChange: (config: ModelConfig) => void;
  onSave: (config: ModelConfig) => Promise<void>;
}

export function ModelConfigModal({
  open,
  onOpenChange,
  config,
  onConfigChange,
  onSave,
}: ModelConfigModalProps) {
  const [localConfig, setLocalConfig] = useState<ModelConfig>(config);
  const [isTesting, setIsTesting] = useState(false);
  const [testResult, setTestResult] = useState<"success" | "error" | null>(null);
  const [testMessage, setTestMessage] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [hasChanges, setHasChanges] = useState(false);

  useEffect(() => {
    setLocalConfig(config);
    setHasChanges(false);
    setTestResult(null);
    setTestMessage("");
  }, [config, open]);

  const handleFieldChange = (field: keyof ModelConfig, value: string) => {
    let finalValue = value;
    
    if (field === "apiKey" && value === "********") {
      finalValue = "";
    }
    
    const newConfig = { ...localConfig, [field]: finalValue };
    setLocalConfig(newConfig);
    setHasChanges(true);
    setTestResult(null);
    onConfigChange(newConfig);
  };

  const handleTestConnection = async () => {
    setIsTesting(true);
    setTestResult(null);
    setTestMessage("");

    try {
      const testConfig = localConfig.apiKey === "********" 
        ? {
            base_url: localConfig.baseUrl,
            model: localConfig.defaultModel,
          }
        : {
            api_key: localConfig.apiKey,
            base_url: localConfig.baseUrl,
            model: localConfig.defaultModel,
          };

      const data = await apiClient.testConnection(testConfig as any);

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
    try {
      if (localConfig.apiKey === "********") {
        const backendConfig = await apiClient.getModelConfig();
        if (backendConfig && backendConfig.success && backendConfig.config) {
          const configToSave = {
            ...localConfig,
            apiKey: "",
          };
          await onSave(configToSave);
          onOpenChange(false);
        }
      } else {
        await onSave(localConfig);
        onOpenChange(false);
      }
    } catch (error) {
      setTestResult("error");
      setTestMessage(`保存失败: ${error instanceof Error ? error.message : "未知错误"}`);
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-[600px] max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Settings className="w-5 h-5 text-blue-600" />
            模型 API 配置
          </DialogTitle>
          <DialogDescription>
            配置 AI 模型的 API 密钥和端点，支持 OpenAI 兼容的 API 服务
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
                  <li>配置优先从后端读取，也可手动填写</li>
                  <li>API 密钥仅保存在本地，不会上传到服务器</li>
                </ul>
              </div>
            </div>
          </Card>

          <div className="space-y-4">
            <div className="space-y-2">
              <label className="text-sm font-medium flex items-center gap-1">
                <Key className="w-4 h-4" />
                API 密钥
              </label>
              <SecretInput
                placeholder="sk-..."
                value={localConfig.apiKey}
                onChange={(value) => handleFieldChange("apiKey", value)}
                showCopyButton
              />
            </div>

            <div className="space-y-2">
              <label className="text-sm font-medium flex items-center gap-1">
                <Globe className="w-4 h-4" />
                API 端点 (Base URL)
              </label>
              <Input
                placeholder="https://api.openai.com/v1"
                value={localConfig.baseUrl}
                onChange={(e) => handleFieldChange("baseUrl", e.target.value)}
              />
              <p className="text-xs text-slate-500">
                例如: https://api.openai.com/v1, https://api.minimaxi.com/v1
              </p>
            </div>

            <div className="space-y-2">
              <label className="text-sm font-medium flex items-center gap-1">
                <Cpu className="w-4 h-4" />
                默认模型
              </label>
              <Input
                placeholder="gpt-4o-mini"
                value={localConfig.defaultModel}
                onChange={(e) => handleFieldChange("defaultModel", e.target.value)}
              />
              <p className="text-xs text-slate-500">
                例如: gpt-4o, MiniMax-M2.5, moonshot-v1-8k
              </p>
            </div>

            <div className="space-y-2">
              <label className="text-sm font-medium flex items-center gap-1">
                <Cpu className="w-4 h-4" />
                结构化输出模型
                <Badge variant="secondary" className="text-xs">可选</Badge>
              </label>
              <p className="text-xs text-slate-500">
                用于需要结构化输出的场景（如 STAR 提取），留空则使用默认模型
              </p>
              <Input
                placeholder="留空则使用默认模型"
                value={localConfig.instructorModel}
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
        </div>

        <DialogFooter className="gap-2 sm:gap-0">
          <Button
            variant="outline"
            onClick={handleTestConnection}
            disabled={isTesting || !localConfig.baseUrl}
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
          <Button variant="outline" onClick={() => onOpenChange(false)}>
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
