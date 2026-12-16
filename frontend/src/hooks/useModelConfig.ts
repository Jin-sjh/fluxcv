"use client";

import { useState, useEffect, useCallback } from "react";
import { apiClient } from "@/lib/api-client";
import type { ModelConfig, ModelConfigData, ModelConfigRequest } from "@/types";

/** Old browser copy of the config (it held an API key). Removed on load. */
const LEGACY_STORAGE_KEY = "fluxcv_model_config";

const DEFAULT_CONFIG: ModelConfig = {
  hasApiKey: false,
  baseUrl: "https://api.openai.com/v1",
  defaultModel: "gpt-4o-mini",
  instructorModel: "",
};

export interface ModelConfigSaveInput {
  baseUrl: string;
  defaultModel: string;
  instructorModel: string;
  apiKey?: string;
}

function toModelConfig(data: ModelConfigData): ModelConfig {
  return {
    hasApiKey: data.has_api_key,
    baseUrl: data.base_url || DEFAULT_CONFIG.baseUrl,
    defaultModel: data.default_model || DEFAULT_CONFIG.defaultModel,
    instructorModel: data.instructor_model || "",
  };
}

/**
 * Model configuration. The server is the source of truth; a newly entered key
 * is only passed through saveConfig and never kept in state or storage.
 */
export function useModelConfig() {
  const [config, setConfig] = useState<ModelConfig>(DEFAULT_CONFIG);
  const [isLoaded, setIsLoaded] = useState(false);

  const loadConfig = useCallback(async () => {
    try {
      localStorage.removeItem(LEGACY_STORAGE_KEY);
    } catch {
      // storage unavailable: nothing to clean up
    }
    try {
      const backend = await apiClient.getModelConfig();
      if (backend && backend.success && backend.config) {
        setConfig(toModelConfig(backend.config));
      }
    } catch (error) {
      console.error("Failed to load model config:", error);
    } finally {
      setIsLoaded(true);
    }
  }, []);

  useEffect(() => {
    loadConfig();
  }, [loadConfig]);

  const saveConfig = useCallback(async (newConfig: ModelConfigSaveInput) => {
    const apiKey = newConfig.apiKey?.trim();
    const request: ModelConfigRequest = {
      default_model: newConfig.defaultModel,
      instructor_model: newConfig.instructorModel || newConfig.defaultModel,
      base_url: newConfig.baseUrl,
      ...(apiKey ? { api_key: apiKey } : {}),
    };
    const response = await apiClient.updateModelConfig(request);
    if (!response || !response.success) {
      throw new Error(response?.message || "Failed to save config to backend");
    }
    if (response.config) {
      setConfig(toModelConfig(response.config));
    }
  }, []);

  const clearApiKey = useCallback(async () => {
    const response = await apiClient.clearApiKey();
    if (!response || !response.success) {
      throw new Error(response?.message || "Failed to clear API key");
    }
    if (response.config) {
      setConfig(toModelConfig(response.config));
    } else {
      setConfig((prev) => ({ ...prev, hasApiKey: false }));
    }
  }, []);

  return {
    config,
    isLoaded,
    saveConfig,
    clearApiKey,
  };
}
