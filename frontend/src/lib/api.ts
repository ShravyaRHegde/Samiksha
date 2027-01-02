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

export interface ProviderRecord {
  id: number | string;
  name: string;
  provider_type?: string;
  base_url?: string | null;
  is_active?: boolean;
}

export interface ModelConfigRecord {
  id: number | string;
  provider_id?: number | string;
  model_identifier?: string;
  model_name?: string;
  display_name?: string;
  role?: string;
}

export interface OllamaDiscoverResponse {
  models?: Array<{ name: string; size?: number; modified_at?: string }>;
}

export interface AuditRecord {
  id: number | string;
  title?: string;
  name?: string;
  status?: string;
  created_at?: string;
  [key: string]: unknown;
}

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

async function requestJson<T>(
  path: string,
  init: RequestInit = {},
  timeoutMs = 10000,
): Promise<T> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    const headers = new Headers(init.headers);
    headers.set("Accept", "application/json");
    if (init.body !== undefined && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
    const res = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers,
      signal: controller.signal,
    });
    if (!res.ok) {
      let message = `HTTP ${res.status}`;
      try {
        const body = await res.json();
        message = body?.error?.message ?? body?.detail ?? message;
      } catch {
        // Keep generic HTTP message
      }
      throw new Error(message);
    }
    if (res.status === 204) {
      return undefined as T;
    }
    return (await res.json()) as T;
  } finally {
    window.clearTimeout(timer);
  }
}

export function getHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/api/v1/health", {}, 8000);
}

export function getSystemStatus(): Promise<SystemStatusResponse> {
  return requestJson<SystemStatusResponse>("/api/v1/status", {}, 8000);
}

export function listProviders(): Promise<ProviderRecord[]> {
  return requestJson<ProviderRecord[]>("/api/v1/providers");
}

export function listModels(): Promise<ModelConfigRecord[]> {
  return requestJson<ModelConfigRecord[]>("/api/v1/models");
}

export function discoverOllamaModels(): Promise<OllamaDiscoverResponse> {
  return requestJson<OllamaDiscoverResponse>("/api/v1/providers/ollama/discover");
}

export function checkProvider(providerName: string): Promise<Record<string, unknown>> {
  return requestJson<Record<string, unknown>>(
    `/api/v1/providers/${encodeURIComponent(providerName)}/check`,
    { method: "POST" },
  );
}

export function listSuites(): Promise<Array<Record<string, unknown>>> {
  return requestJson<Array<Record<string, unknown>>>("/api/v1/suites");
}

export function previewGenerator(
  payload: Record<string, unknown>,
): Promise<Record<string, unknown>> {
  return requestJson<Record<string, unknown>>("/api/v1/generator/preview", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listAudits(): Promise<AuditRecord[]> {
  return requestJson<AuditRecord[]>("/api/v1/audits");
}

export function getAudit(auditId: string | number): Promise<Record<string, unknown>> {
  return requestJson<Record<string, unknown>>(
    `/api/v1/audits/${encodeURIComponent(String(auditId))}`,
  );
}

export function getAuditVerifications(
  auditId: string | number,
): Promise<Record<string, unknown> | Array<Record<string, unknown>>> {
  return requestJson<Record<string, unknown> | Array<Record<string, unknown>>>(
    `/api/v1/audits/${encodeURIComponent(String(auditId))}/verifications`,
  );
}

export function getAuditMetrics(
  auditId: string | number,
): Promise<Record<string, unknown>> {
  return requestJson<Record<string, unknown>>(
    `/api/v1/audits/${encodeURIComponent(String(auditId))}/metrics`,
  );
}

export function getFailureAnalysis(
  auditId?: string | number,
): Promise<Record<string, unknown>> {
  const qs =
    auditId !== undefined && String(auditId).trim() !== ""
      ? `?audit_id=${encodeURIComponent(String(auditId).trim())}`
      : "";
  return requestJson<Record<string, unknown>>(
    `/api/v1/metrics/failure-analysis${qs}`,
  );
}