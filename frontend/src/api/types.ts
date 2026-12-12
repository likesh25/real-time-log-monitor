export type LogLevel = "INFO" | "WARNING" | "ERROR" | "CRITICAL";
export type Severity = "critical" | "high" | "medium" | "low";
export type Health = "healthy" | "degraded" | "critical" | "unknown";

export interface LogEntry {
  log_id: string;
  timestamp: string;
  service: string;
  level: LogLevel;
  message: string;
  status_code: number;
  response_time_ms: number;
  received_at: string;
}

export interface LogList {
  total_logs: number;
  logs: LogEntry[];
  limit: number;
  offset: number;
  has_more: boolean;
}

export interface Overview {
  window_seconds: number;
  window_start: string;
  window_end: string;
  total_logs: number;
  levels: Record<LogLevel, number>;
  error_rate: number;
  critical_rate: number;
  avg_response_time_ms: number;
  p95_response_time_ms: number;
  service_count: number;
  all_time_total_logs: number;
  active_alerts: number;
}

export interface ServiceStat {
  service: string;
  total: number;
  levels: Record<LogLevel, number>;
  errors: number;
  criticals: number;
  error_rate: number;
  critical_rate: number;
  avg_response_time_ms: number;
  p95_response_time_ms: number;
  last_seen: string | null;
  health: Health;
}

export interface ServiceStatsResponse {
  window_seconds: number;
  window_start: string;
  window_end: string;
  services: ServiceStat[];
}

export interface TimeseriesBucket {
  timestamp: string;
  total: number;
  levels: Record<LogLevel, number>;
  error_rate: number;
  avg_response_time_ms: number;
  p95_response_time_ms: number;
}

export interface TimeseriesResponse {
  window_seconds: number;
  bucket_seconds: number;
  window_start: string;
  window_end: string;
  buckets: TimeseriesBucket[];
}

export interface RuleStatus {
  alert_type: "high_error_rate" | "critical_rate" | "high_latency";
  severity: Severity;
  triggered: boolean;
  value: number;
  threshold: number;
  sample_sufficient: boolean;
}

export interface Metrics {
  total: number;
  error_count: number;
  critical_count: number;
  error_rate: number;
  critical_rate: number;
  avg_response_time_ms: number;
  p95_response_time_ms: number;
}

export interface ScopeAnomaly {
  scope: "global" | "service";
  service: string | null;
  metrics: Metrics;
  rules: RuleStatus[];
}

export interface DetectionConfig {
  window_seconds: number;
  min_samples: number;
  error_rate_threshold: number;
  critical_rate_threshold: number;
  latency_p95_threshold_ms: number;
  cooldown_seconds: number;
  updated_at: string | null;
}

export interface AnomalyStats {
  window_seconds: number;
  window_start: string;
  window_end: string;
  config: DetectionConfig;
  global_scope: ScopeAnomaly;
  services: ScopeAnomaly[];
}

export interface Alert {
  id: number;
  alert_type: string;
  severity: Severity;
  scope: "global" | "service";
  service: string | null;
  message: string;
  metric_value: number;
  threshold: number;
  window_seconds: number;
  details: Record<string, unknown>;
  created_at: string;
  acknowledged: boolean;
  acknowledged_at: string | null;
}

export interface AlertList {
  total: number;
  alerts: Alert[];
  limit: number;
  offset: number;
  has_more: boolean;
}

export interface AlertStats {
  total: number;
  unacknowledged: number;
  last_24h: number;
  by_severity: Record<string, number>;
  by_type: Record<string, number>;
  last_alert_at: string | null;
}

export interface HealthReady {
  status: "ready" | "not_ready";
  database: string;
  detector: string;
  uptime_seconds: number;
  version: string;
}

export interface SystemInfo {
  version: string;
  environment: string;
  uptime_seconds: number;
  database: string;
  detection: DetectionConfig;
  websocket_connections: number;
  log_format: string;
}

export interface NotificationSettings {
  enabled: boolean;
  updated_at: string | null;
  updated_by: string | null;
  source: string;
}

export interface LogFilters {
  limit?: number;
  offset?: number;
  service?: string;
  level?: LogLevel;
  search?: string;
}

export interface AlertFilters {
  limit?: number;
  offset?: number;
  service?: string;
  alert_type?: string;
  severity?: Severity;
  acknowledged?: boolean;
}
