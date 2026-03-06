"use client";

import { useState, useEffect, useCallback } from "react";
import { apiClient } from "@/lib/api-client";
import { encryptString, decryptString, maskString, isEncrypted } from "@/lib/crypto";

export interface ModelConfig {
  apiKey: string;
  baseUrl: string;
  defaultModel: string;
  instructorModel: string;
}

const STORAGE_KEY = "fluxcv_model_config";

const DEFAULT_CONFIG: ModelConfig = {
  apiKey: "",
  baseUrl: "https://api.openai.com/v1",
  defaultModel: "gpt-4o-mini",
  instructorModel: "",
};

export function useModelConfig() {
  const [config, setConfig] = useState<ModelConfig>(DEFAULT_CONFIG);
  const [isLoaded, setIsLoaded] = useState(false);

  const loadConfig = useCallback(async () => {
    try {
      let currentConfig = { ...DEFAULT_CONFIG };
      let backendHasApiKey = false;
      let storedApiKey = "";
      
      console.log("[useModelConfig] Loading config...");
      
      // 1. 首先尝试从后端获取配置（优先级最高）
      const backendConfig = await apiClient.getModelConfig();
      console.log("[useModelConfig] Backend config:", backendConfig);
      
      if (backendConfig && backendConfig.success && backendConfig.config) {
        // 后端配置优先级最高，完全覆盖默认值
        currentConfig = {
          ...currentConfig,
          baseUrl: backendConfig.config.base_url || currentConfig.baseUrl,
          defaultModel: backendConfig.config.default_model || currentConfig.defaultModel,
          instructorModel: backendConfig.config.instructor_model || currentConfig.instructorModel,
        };
        
        backendHasApiKey = backendConfig.config.has_api_key;
        console.log("[useModelConfig] Backend has API key:", backendHasApiKey);
      }
      
      // 2. 从 localStorage 获取配置（仅用于 API 密钥，不覆盖后端配置）
      const stored = localStorage.getItem(STORAGE_KEY);
      console.log("[useModelConfig] Stored in localStorage:", stored);
      
      if (stored) {
        const parsed = JSON.parse(stored);
        storedApiKey = parsed.apiKey || "";
        
        // 检查是否为加密格式
        if (storedApiKey && isEncrypted(storedApiKey)) {
          try {
            // 解密后显示为混淆格式
            const decrypted = await decryptString(storedApiKey);
            storedApiKey = decrypted ? maskString(decrypted) : "";
          } catch (error) {
            console.error("Failed to decrypt API key:", error);
            storedApiKey = "";
          }
        }
        
        // 只使用 localStorage 中的 API 密钥，不覆盖 baseUrl 和 model
        // 因为后端配置优先级更高
        currentConfig = {
          ...currentConfig,
          apiKey: storedApiKey || currentConfig.apiKey,
        };
        console.log("[useModelConfig] After merging stored API key:", currentConfig);
      }
      
      // 3. 如果后端有 API 密钥但本地没有，显示占位符
      if (backendHasApiKey) {
        if (!storedApiKey || storedApiKey === "" || storedApiKey === "********") {
          currentConfig.apiKey = "********";
          console.log("[useModelConfig] Set apiKey to ******** because backend has key and stored key is empty");
        }
      }
      
      console.log("[useModelConfig] Final config:", currentConfig);
      setConfig(currentConfig);
    } catch (error) {
      console.error("Failed to load model config:", error);
      
      // 出错时回退到 localStorage
      try {
        const stored = localStorage.getItem(STORAGE_KEY);
        if (stored) {
          const parsed = JSON.parse(stored);
          setConfig({
            ...DEFAULT_CONFIG,
            ...parsed,
          });
        }
      } catch (localError) {
        console.error("Failed to load local config:", localError);
      }
    } finally {
      setIsLoaded(true);
    }
  }, []);

  useEffect(() => {
    loadConfig();
  }, [loadConfig]);

  const saveConfig = useCallback(async (newConfig: ModelConfig) => {
    try {
      let actualApiKey = newConfig.apiKey;
      let configToStore = { ...newConfig };
      
      // 如果API密钥不是混淆格式，则加密存储
      if (actualApiKey && !actualApiKey.includes("*")) {
        const encrypted = await encryptString(actualApiKey);
        configToStore.apiKey = encrypted;
        // 保存加密版本到localStorage
        localStorage.setItem(STORAGE_KEY, JSON.stringify(configToStore));
        // UI中显示混淆版本
        newConfig.apiKey = maskString(actualApiKey);
      } else if (actualApiKey && actualApiKey.includes("*")) {
        // 如果是混淆格式，从localStorage读取加密的原始密钥
        const stored = localStorage.getItem(STORAGE_KEY);
        if (stored) {
          const storedConfig = JSON.parse(stored);
          if (storedConfig.apiKey && isEncrypted(storedConfig.apiKey)) {
            actualApiKey = await decryptString(storedConfig.apiKey);
            configToStore = storedConfig;
          }
        }
        // 保持原有的加密存储
        localStorage.setItem(STORAGE_KEY, JSON.stringify(configToStore));
      } else {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(configToStore));
      }
      
      setConfig(newConfig);
      
      const response = await apiClient.updateModelConfig({
        api_key: actualApiKey,
        base_url: newConfig.baseUrl,
        default_model: newConfig.defaultModel,
        instructor_model: newConfig.instructorModel || newConfig.defaultModel,
      });
      
      if (response && !response.success) {
        throw new Error(response.message || "Failed to save config to backend");
      }
      
      return true;
    } catch (error) {
      console.error("Failed to save model config:", error);
      throw error;
    }
  }, []);

  const updateConfig = useCallback((updates: Partial<ModelConfig>) => {
    setConfig((prev) => {
      const newConfig = { ...prev, ...updates };
      localStorage.setItem(STORAGE_KEY, JSON.stringify(newConfig));
      return newConfig;
    });
  }, []);

  const resetConfig = useCallback(() => {
    localStorage.removeItem(STORAGE_KEY);
    setConfig(DEFAULT_CONFIG);
  }, []);

  const getConfigForAPI = useCallback(() => {
    return {
      api_key: config.apiKey,
      base_url: config.baseUrl,
      default_model: config.defaultModel,
      instructor_model: config.instructorModel || config.defaultModel,
    };
  }, [config]);

  return {
    config,
    isLoaded,
    saveConfig,
    updateConfig,
    resetConfig,
    getConfigForAPI,
  };
}
