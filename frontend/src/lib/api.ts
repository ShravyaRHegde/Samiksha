export interface DatabaseHealth {
  connected: boolean;
  dialect: string;
  error: string | null;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  app: string;
  version: string;
  environment: string;
  timestamp: string;
  database: DatabaseHealth;
}

export interface SystemStatusResponse {
  status: "ok" | "degraded";
  timestamp: string;
  python_version: string;
  database: DatabaseHealth;
  config: {
    app_name: string;
    app_env: string;
    app_version: string;
    ollama_base_url: string;
    ollama_default_model: string;
    ollama_embed_model: string;
    ollama_max_context: number;
    gemini_configured: boolean;
    gemini_default_model: string;
    limits: {
      max_tests_per_run: number;
      max_response_tokens: number;
      request_timeout_seconds: number;
      max_concurrent_requests: number;
      memory_min_free_mb: number;
    };
  };
  resources: {
    ram_total_mb: number;
    ram_free_mb: number;
    ram_percent_used: number;
  };
  providers: {
    ollama: {
      base_url: string;
      connection_checked: boolean;
      status: string;
      note: string;
    };
    gemini: {
      configured: boolean;
      connection_checked: boolean;
      status: string;
      note: string;
    };
  };
}

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

async function fetchJson<T>(path: string, timeoutMs = 8000): Promise<T> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(`${API_BASE}${path}`, {
      signal: controller.signal,
      headers: { Accept: "application/json" },
    });
    if (!res.ok) {
      let message = `HTTP ${res.status}`;
      try {
        const body = await res.json();
        message = body?.error?.message ?? message;
      } catch {
        // Keep generic HTTP message
      }
      throw new Error(message);
    }
    return (await res.json()) as T;
  } finally {
    window.clearTimeout(timer);
  }
}

export function getHealth(): Promise<HealthResponse> {
  return fetchJson<HealthResponse>("/api/v1/health");
}

export function getSystemStatus(): Promise<SystemStatusResponse> {
  return fetchJson<SystemStatusResponse>("/api/v1/status");
}
