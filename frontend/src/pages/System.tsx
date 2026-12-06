import {
  Activity,
  Clock3,
  Database,
  Gauge,
  Radio,
  Server,
  ShieldCheck,
  Wifi,
} from "lucide-react";

import { useAlertStats, useConfig, useHealth, useSystemInfo } from "../api/queries";
import {
  ErrorState,
  KeyValue,
  LoadingBlock,
  PageHeader,
  Panel,
  StatCard,
} from "../components/ui";
import { formatMs, formatNumber, formatPercent, formatUptime, timeAgo } from "../lib/format";

function statusPill(ok: boolean) {
  return ok
    ? "border-success/20 bg-success/10 text-success-deep"
    : "border-danger/20 bg-danger/10 text-danger-deep";
}

export default function System() {
  const health = useHealth();
  const info = useSystemInfo();
  const config = useConfig();
  const alertStats = useAlertStats();

  const error = health.error ?? info.error ?? config.error ?? alertStats.error;
  const ready = health.data?.status === "ready";
  const detection = config.data ?? info.data?.detection;

  return (
    <div className="fade-up">
      <PageHeader
        title="System status"
        subtitle="Runtime health, storage, real-time transport and active detection configuration."
        actions={
          <span
            className={`inline-flex items-center gap-2 rounded-md border px-2.5 py-1.5 text-[0.7rem] font-semibold ${statusPill(
              Boolean(ready),
            )}`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                ready ? "bg-success live-dot" : health.isError ? "bg-danger" : "bg-warning"
              }`}
            />
            {health.isLoading
              ? "Checking"
              : health.isError
                ? "Not ready"
                : ready
                  ? "All systems ready"
                  : "Degraded"}
          </span>
        }
      />

      {error && <ErrorState message={error.message} />}

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="API uptime"
          value={info.data ? formatUptime(info.data.uptime_seconds) : "—"}
          hint={health.data ? `readiness ${health.data.status}` : "awaiting readiness"}
          icon={Clock3}
          tone="cyan"
          loading={info.isLoading || health.isLoading}
        />
        <StatCard
          label="Database"
          value={health.data?.database === "ok" ? "Connected" : "Unavailable"}
          hint="SQLite · persisted store"
          icon={Database}
          tone={health.data?.database === "ok" ? "emerald" : "rose"}
          loading={health.isLoading}
        />
        <StatCard
          label="WebSocket clients"
          value={formatNumber(info.data?.websocket_connections ?? 0)}
          hint="live dashboard subscribers"
          icon={Wifi}
          tone="violet"
          loading={info.isLoading}
        />
        <StatCard
          label="Stored alerts"
          value={formatNumber(alertStats.data?.total ?? 0)}
          hint={`${formatNumber(alertStats.data?.unacknowledged ?? 0)} unacknowledged`}
          icon={ShieldCheck}
          tone="amber"
          loading={alertStats.isLoading}
        />
      </div>

      <div className="mt-4 grid gap-4 xl:grid-cols-2">
        <Panel title="Runtime" subtitle="Backend service information">
          {info.isLoading ? (
            <LoadingBlock />
          ) : info.data ? (
            <div>
              <KeyValue
                label="Application version"
                value={<span className="mono">v{info.data.version}</span>}
              />
              <KeyValue label="Environment" value={info.data.environment} />
              <KeyValue
                label="Uptime"
                value={formatUptime(info.data.uptime_seconds)}
              />
              <KeyValue
                label="Database"
                value={
                  <span className={info.data.database === "ok" ? "text-success-deep" : "text-danger-deep"}>
                    {info.data.database === "ok" ? "Healthy" : "Error"}
                  </span>
                }
              />
              <KeyValue label="Log format" value={<span className="mono">{info.data.log_format}</span>} />
              <KeyValue
                label="WebSocket subscribers"
                value={formatNumber(info.data.websocket_connections)}
              />
            </div>
          ) : (
            <ErrorState message="System information unavailable" />
          )}
        </Panel>

        <Panel title="Health checks" subtitle="Liveness and readiness probes">
          {health.isLoading ? (
            <LoadingBlock />
          ) : health.data ? (
            <div>
              <KeyValue
                label="Overall readiness"
                value={
                  <span
                    className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-[0.65rem] font-semibold uppercase ${statusPill(
                      ready,
                    )}`}
                  >
                    <span className={`h-1.5 w-1.5 rounded-full ${ready ? "bg-success" : "bg-danger"}`} />
                    {health.data.status}
                  </span>
                }
              />
              <KeyValue
                label="Database probe"
                value={
                  <span className={health.data.database === "ok" ? "text-success-deep" : "text-danger-deep"}>
                    {health.data.database}
                  </span>
                }
              />
              <KeyValue
                label="Detector probe"
                value={
                  <span className={health.data.detector === "ok" ? "text-success-deep" : "text-danger-deep"}>
                    {health.data.detector}
                  </span>
                }
              />
              <KeyValue label="Version" value={<span className="mono">v{health.data.version}</span>} />
              <KeyValue label="Since start" value={formatUptime(health.data.uptime_seconds)} />
            </div>
          ) : (
            <ErrorState message="Readiness endpoint unavailable" />
          )}
        </Panel>
      </div>

      <div className="mt-4 grid gap-4 xl:grid-cols-2">
        <Panel title="Active detection thresholds" subtitle="Applied to every incoming log">
          {detection ? (
            <div>
              <KeyValue label="Window" value={`${detection.window_seconds}s`} />
              <KeyValue label="Minimum samples" value={formatNumber(detection.min_samples)} />
              <KeyValue label="Error-rate threshold" value={formatPercent(detection.error_rate_threshold)} />
              <KeyValue
                label="Critical-rate threshold"
                value={formatPercent(detection.critical_rate_threshold)}
              />
              <KeyValue label="p95 latency threshold" value={formatMs(detection.latency_p95_threshold_ms)} />
              <KeyValue label="Alert cooldown" value={`${detection.cooldown_seconds}s`} />
              <KeyValue
                label="Last updated"
                value={detection.updated_at ? timeAgo(detection.updated_at) : "defaults"}
              />
            </div>
          ) : (
            <LoadingBlock />
          )}
        </Panel>

        <Panel title="Alert summary" subtitle="Persisted detector output">
          {alertStats.isLoading ? (
            <LoadingBlock />
          ) : alertStats.data ? (
            <div>
              <KeyValue label="Total alerts" value={formatNumber(alertStats.data.total)} />
              <KeyValue label="Unacknowledged" value={formatNumber(alertStats.data.unacknowledged)} />
              <KeyValue label="Last 24 hours" value={formatNumber(alertStats.data.last_24h)} />
              <KeyValue
                label="Last alert"
                value={
                  alertStats.data.last_alert_at ? timeAgo(alertStats.data.last_alert_at) : "never"
                }
              />
              {Object.entries(alertStats.data.by_severity).length > 0 && (
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {Object.entries(alertStats.data.by_severity).map(([severity, count]) => (
                    <span
                      key={severity}
                      className="rounded-md border border-line bg-hover px-2 py-1 text-[0.65rem] text-muted"
                    >
                      {severity}: <span className="font-semibold text-ink">{count}</span>
                    </span>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <LoadingBlock />
          )}
        </Panel>
      </div>

      <div className="mt-4 grid gap-3 sm:grid-cols-3">
        <div className="panel flex items-center gap-3 p-3.5">
          <span className="grid h-9 w-9 place-items-center rounded-md border border-sage/20 bg-sage/10 text-sage">
            <Server size={16} />
          </span>
          <div>
            <p className="text-xs font-semibold text-ink">FastAPI backend</p>
            <p className="text-[0.65rem] text-muted">Async REST + WebSocket API</p>
          </div>
        </div>
        <div className="panel flex items-center gap-3 p-3.5">
          <span className="grid h-9 w-9 place-items-center rounded-md border border-sage-soft/20 bg-sage-soft/10 text-sage-soft">
            <Radio size={16} />
          </span>
          <div>
            <p className="text-xs font-semibold text-ink">Live transport</p>
            <p className="text-[0.65rem] text-muted">WebSocket with polling fallback</p>
          </div>
        </div>
        <div className="panel flex items-center gap-3 p-3.5">
          <span className="grid h-9 w-9 place-items-center rounded-md border border-success/20 bg-success/10 text-success-deep">
            <Gauge size={16} />
          </span>
          <div>
            <p className="text-xs font-semibold text-ink">Detection engine</p>
            <p className="text-[0.65rem] text-muted">
              <Activity size={11} className="mr-1 inline" />
              sliding window · cooldown-aware
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
