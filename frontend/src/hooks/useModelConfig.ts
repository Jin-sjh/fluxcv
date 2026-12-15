"use client";

import { useState, useEffect, useCallback } from "react";
import { apiClient } from "@/lib/api-client";
import type { ModelConfig } from "@/types";

/** Old browser copy of the config (it held an API key). Removed on load. */
const LEGACY_STORAGE_KEY = "fluxcv_model_config";

const DEFAULT_CONFIG: ModelConfig = {
  hasApiKey: false,
  baseUrl: "https://api.openai.com/v1",
  defaultModel: "gpt-4o-mini",
  instructorModel: "",
};

/**
 * Model configuration. The server is the only source: the API key and the
 * base URL live in the server's environment, and the page only sees whether a
 * key is set. Nothing secret is stored in the browser.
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
        setConfig({
          hasApiKey: backend.config.has_api_key,
          baseUrl: backend.config.base_url || DEFAULT_CONFIG.baseUrl,
          defaultModel: backend.config.default_model || DEFAULT_CONFIG.defaultModel,
          instructorModel: backend.config.instructor_model || "",
        });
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

  const saveConfig = useCallback(async (newConfig: ModelConfig) => {
    const response = await apiClient.updateModelConfig({
      default_model: newConfig.defaultModel,
      instructor_model: newConfig.instructorModel || newConfig.defaultModel,
    });
    if (response && !response.success) {
      throw new Error(response.message || "Failed to save config to backend");
    }
    setConfig({ ...newConfig, hasApiKey: config.hasApiKey });
    return true;
  }, [config.hasApiKey]);

  const updateConfig = useCallback((updates: Partial<ModelConfig>) => {
    setConfig((prev) => ({ ...prev, ...updates }));
  }, []);

  const resetConfig = useCallback(() => {
    setConfig(DEFAULT_CONFIG);
  }, []);

  return {
    config,
    isLoaded,
    saveConfig,
    updateConfig,
    resetConfig,
  };
}
