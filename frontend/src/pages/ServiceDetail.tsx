import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  ArrowLeft,
  Clock3,
  Gauge,
  ScrollText,
  Server,
  ShieldAlert,
} from "lucide-react";

import { useAlerts, useAnomalies, useLogs, useServices, useTimeseries } from "../api/queries";
import { LatencyChart, VolumeChart } from "../components/charts";
import {
  EmptyState,
  ErrorState,
  HealthBadge,
  LevelBadge,
  LoadingBlock,
  PageHeader,
  Panel,
  SeverityBadge,
  StatCard,
} from "../components/ui";
import WindowSelector from "../components/WindowSelector";
import { formatMs, formatNumber, formatPercent, timeAgo } from "../lib/format";

const ruleLabels: Record<string, string> = {
  high_error_rate: "Error rate",
  critical_rate: "Critical rate",
  high_latency: "p95 latency",
};

export default function ServiceDetail() {
  const params = useParams<{ service: string }>();
  const service = decodeURIComponent(params.service ?? "");
  const [windowSeconds, setWindowSeconds] = useState(900);
  const bucketSeconds = Math.max(10, Math.floor(windowSeconds / 24));

  const services = useServices(windowSeconds);
  const timeseries = useTimeseries(windowSeconds, bucketSeconds, service);
  const logs = useLogs({ service, limit: 10, offset: 0 });
  const alerts = useAlerts({ service, limit: 5, offset: 0 });
  const anomalies = useAnomalies();

  const stat = services.data?.services.find((item) => item.service === service);
  const scope = anomalies.data?.services.find((item) => item.service === service);
  const error = services.error ?? timeseries.error ?? logs.error ?? anomalies.error;

  return (
    <div className="fade-up">
      <PageHeader
        title={service || "Service detail"}
        subtitle="Service-specific traffic, latency, detection rules and recent events."
        actions={
          <>
            <Link to="/services" className="btn">
              <ArrowLeft size={14} />
              All services
            </Link>
            <WindowSelector value={windowSeconds} onChange={setWindowSeconds} />
          </>
        }
      />

      {error && <ErrorState message={error.message} />}

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Logs in window"
          value={formatNumber(stat?.total ?? 0)}
          hint={stat ? `${formatNumber(stat.errors)} errors · ${formatNumber(stat.criticals)} critical` : "no data"}
          icon={Server}
          tone="cyan"
          loading={services.isLoading}
        />
        <StatCard
          label="Error rate"
          value={formatPercent(stat?.error_rate ?? 0)}
          hint={`${formatPercent(stat?.critical_rate ?? 0)} critical`}
          icon={Gauge}
          tone="rose"
          loading={services.isLoading}
        />
        <StatCard
          label="p95 latency"
          value={formatMs(stat?.p95_response_time_ms ?? 0)}
          hint={`${formatMs(stat?.avg_response_time_ms ?? 0)} average`}
          icon={Clock3}
          tone="violet"
          loading={services.isLoading}
        />
        <StatCard
          label="Health"
          value={stat ? stat.health.toUpperCase() : "UNKNOWN"}
          hint={stat ? `last event ${timeAgo(stat.last_seen)}` : "no recent events"}
          icon={ShieldAlert}
          tone={stat?.health === "critical" ? "rose" : stat?.health === "degraded" ? "amber" : "emerald"}
          loading={services.isLoading}
        />
      </div>

      {scope && (
        <Panel className="mt-4" title="Detection rules" subtitle="Current rule state for this service">
          <div className="grid gap-2 sm:grid-cols-3">
            {scope.rules.map((rule) => (
              <div
                key={rule.alert_type}
                className={`rounded-md border p-3 ${
                  rule.triggered
                    ? "border-danger/25 bg-danger/[0.06]"
                    : "border-line bg-hover"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-medium text-ink/80">
                    {ruleLabels[rule.alert_type] ?? rule.alert_type}
                  </span>
                  <span
                    className={`text-[0.62rem] font-semibold uppercase tracking-wide ${
                      rule.triggered ? "text-danger-deep" : rule.sample_sufficient ? "text-success-deep" : "text-muted"
                    }`}
                  >
                    {rule.triggered ? "triggered" : rule.sample_sufficient ? "ok" : "low sample"}
                  </span>
                </div>
                <p className="mono mt-2 text-sm text-ink">
                  {rule.alert_type === "high_latency"
                    ? formatMs(rule.value)
                    : formatPercent(rule.value)}
                </p>
                <p className="mt-0.5 text-[0.62rem] text-muted">
                  threshold {rule.alert_type === "high_latency" ? formatMs(rule.threshold) : formatPercent(rule.threshold)}
                </p>
              </div>
            ))}
          </div>
        </Panel>
      )}

      <div className="mt-4 grid gap-4 xl:grid-cols-2">
        <Panel title="Log volume" subtitle="Events by severity">
          {timeseries.isLoading ? (
            <LoadingBlock />
          ) : timeseries.data ? (
            <VolumeChart data={timeseries.data.buckets} />
          ) : (
            <EmptyState title="No traffic" />
          )}
        </Panel>
        <Panel title="Response time" subtitle="Average and p95 latency">
          {timeseries.isLoading ? (
            <LoadingBlock />
          ) : timeseries.data ? (
            <LatencyChart data={timeseries.data.buckets} />
          ) : (
            <EmptyState title="No latency data" />
          )}
        </Panel>
      </div>

      <div className="mt-4 grid gap-4 xl:grid-cols-3">
        <Panel
          className="xl:col-span-2"
          title="Recent logs"
          subtitle={`Latest events from ${service}`}
          action={
            <Link
              to="/logs"
              className="text-[0.7rem] font-medium text-sage hover:text-sage/70"
            >
              Open live logs
            </Link>
          }
          bodyClassName="p-0"
        >
          {logs.isLoading ? (
            <LoadingBlock />
          ) : logs.data && logs.data.logs.length > 0 ? (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Time</th>
                    <th>Level</th>
                    <th>Message</th>
                    <th className="text-right">Status</th>
                    <th className="text-right">Latency</th>
                  </tr>
                </thead>
                <tbody>
                  {logs.data.logs.map((log) => (
                    <tr key={log.log_id}>
                      <td className="mono whitespace-nowrap text-[0.68rem] text-muted">
                        {timeAgo(log.timestamp)}
                      </td>
                      <td>
                        <LevelBadge level={log.level} />
                      </td>
                      <td className="max-w-[360px]">
                        <span className="line-clamp-1 text-muted" title={log.message}>
                          {log.message}
                        </span>
                      </td>
                      <td className="mono text-right text-muted">{log.status_code}</td>
                      <td className="mono text-right text-muted">{formatMs(log.response_time_ms)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState title="No logs for this service" icon={ScrollText} />
          )}
        </Panel>

        <Panel
          title="Recent alerts"
          subtitle="Service-scoped detections"
          action={
            <Link to="/alerts" className="text-[0.7rem] font-medium text-sage hover:text-sage/70">
              History
            </Link>
          }
          bodyClassName="p-0"
        >
          {alerts.isLoading ? (
            <LoadingBlock />
          ) : alerts.data && alerts.data.alerts.length > 0 ? (
            <div className="divide-y divide-line">
              {alerts.data.alerts.map((alert) => (
                <div key={alert.id} className="px-4 py-3">
                  <div className="flex items-center gap-2">
                    <SeverityBadge severity={alert.severity} />
                    <span className="text-[0.65rem] text-muted">{timeAgo(alert.created_at)}</span>
                  </div>
                  <p className="mt-1.5 line-clamp-2 text-xs text-ink/80">{alert.message}</p>
                </div>
              ))}
            </div>
          ) : (
            <EmptyState title="No alerts for this service" icon={ShieldAlert} />
          )}
        </Panel>
      </div>

      {stat && (
        <div className="mt-4 flex items-center gap-2 text-[0.65rem] text-muted/80">
          <HealthBadge health={stat.health} />
          <span>·</span>
          <span>Last seen {timeAgo(stat.last_seen)}</span>
        </div>
      )}
    </div>
  );
}
