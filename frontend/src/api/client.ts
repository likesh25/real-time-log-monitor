import type {
  Alert,
  AlertFilters,
  AlertList,
  AlertStats,
  AnomalyStats,
  DetectionConfig,
  HealthReady,
  LogFilters,
  LogList,
  NotificationSettings,
  Overview,
  ServiceStatsResponse,
  SystemInfo,
  TimeseriesResponse,
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

type QueryValue = string | number | boolean | undefined | null;

function queryString(params: Record<string, QueryValue>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      search.set(key, String(value));
    }
  }
  const result = search.toString();
  return result ? `?${result}` : "";
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });

  if (!response.ok) {
    let detail = `Request failed with ${response.status}`;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") {
        detail = body.detail;
      } else if (Array.isArray(body.detail)) {
        detail = body.detail
          .map((item: { msg?: string }) => item.msg ?? "Invalid value")
          .join("; ");
      }
    } catch {
      // Keep the status-based fallback message.
    }
    throw new ApiError(detail, response.status);
  }

  return (await response.json()) as T;
}

export const api = {
  overview: (windowSeconds: number) =>
    request<Overview>(
      `/stats/overview${queryString({ window_seconds: windowSeconds })}`,
    ),

  timeseries: (windowSeconds: number, bucketSeconds: number, service?: string) =>
    request<TimeseriesResponse>(
      `/stats/timeseries${queryString({
        window_seconds: windowSeconds,
        bucket_seconds: bucketSeconds,
        service,
      })}`,
    ),

  services: (windowSeconds: number) =>
    request<ServiceStatsResponse>(
      `/stats/services${queryString({ window_seconds: windowSeconds })}`,
    ),

  anomalies: () => request<AnomalyStats>("/anomalies/stats"),

  logs: (filters: LogFilters) =>
    request<LogList>(`/logs${queryString({ ...filters })}`),

  alerts: (filters: AlertFilters) =>
    request<AlertList>(`/alerts${queryString({ ...filters })}`),

  alertStats: () => request<AlertStats>("/alerts/stats"),

  acknowledgeAlert: (id: number) =>
    request<Alert>(`/alerts/${id}/acknowledge`, { method: "POST" }),

  config: () => request<DetectionConfig>("/config"),

  updateConfig: (payload: Partial<DetectionConfig>) =>
    request<DetectionConfig>("/config", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  notificationSettings: () =>
    request<NotificationSettings>("/notifications"),

  updateNotificationSettings: (payload: { enabled: boolean; updated_by?: string }) =>
    request<NotificationSettings>("/notifications", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  health: () => request<HealthReady>("/health/ready"),

  systemInfo: () => request<SystemInfo>("/system/info"),
};
