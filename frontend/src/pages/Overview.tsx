import { useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  Clock3,
  Gauge,
  Server,
  ShieldAlert,
  TriangleAlert,
} from "lucide-react";

import { useAlerts, useAnomalies, useLogs, useOverview, useServices, useTimeseries } from "../api/queries";
import type { Alert, RuleStatus } from "../api/types";
import { LatencyChart, SeverityDonut, VolumeChart } from "../components/charts";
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

const alertTypeLabels: Record<string, string> = {
  high_error_rate: "High error rate",
  critical_rate: "Critical rate",
  high_latency: "Latency spike",
};

function AnomalyStrip({
  alerts,
  rules,
}: {
  alerts: Alert[];
  rules: { rule: RuleStatus; service: string | null }[];
}) {
  if (rules.length === 0 && alerts.length === 0) return null;

  return (
    <div className="mt-4 flex flex-col gap-2 rounded-md border border-warning/20 bg-warning/[0.04] p-3 sm:flex-row sm:items-center">
      <div className="flex items-center gap-2">
        <span className="grid h-8 w-8 shrink-0 place-items-center rounded-md border border-warning/20 bg-warning/10 text-warning-deep">
          <TriangleAlert size={16} />
        </span>
        <div>
          <p className="text-xs font-semibold text-warning-deep">
            {rules.length > 0
              ? `${rules.length} detection rule${rules.length === 1 ? "" : "s"} currently triggered`
              : `${alerts.length} unacknowledged alert${alerts.length === 1 ? "" : "s"}`}
          </p>
          <p className="mt-0.5 line-clamp-1 text-[0.7rem] text-warning-deep/60">
            {rules.length > 0
              ? rules
                  .slice(0, 3)
                  .map(
                    (item) =>
                      `${item.service ?? "Global"} · ${alertTypeLabels[item.rule.alert_type] ?? item.rule.alert_type}`,
                  )
                  .join("  /  ")
              : alerts[0]?.message}
          </p>
        </div>
      </div>
      <Link to="/anomalies" className="btn ml-auto w-full shrink-0 justify-center border-warning/20 bg-warning/10 text-warning-deep sm:w-auto">
        Investigate
        <ArrowUpRight size={14} />
      </Link>
    </div>
  );
}

export default function Overview() {
  const [windowSeconds, setWindowSeconds] = useState(300);
  const bucketSeconds = Math.max(10, Math.floor(windowSeconds / 24));

  const overview = useOverview(windowSeconds);
  const timeseries = useTimeseries(windowSeconds, bucketSeconds);
  const services = useServices(windowSeconds);
  const anomalies = useAnomalies();
  const alerts = useAlerts({ limit: 5, offset: 0 });
  const logs = useLogs({ limit: 8, offset: 0 });

  const error =
    overview.error ??
    timeseries.error ??
    services.error ??
    anomalies.error ??
    alerts.error ??
    logs.error;

  const triggeredRules = anomalies.data
    ? [
        ...anomalies.data.global_scope.rules
          .filter((rule) => rule.triggered)
          .map((rule) => ({ rule, service: null as string | null })),
        ...anomalies.data.services.flatMap((scope) =>
          scope.rules
            .filter((rule) => rule.triggered)
            .map((rule) => ({ rule, service: scope.service })),
        ),
      ]
    : [];

  const serviceRows = [...(services.data?.services ?? [])]
    .sort((a, b) => {
      const priority = { critical: 0, degraded: 1, unknown: 2, healthy: 3 };
      return priority[a.health] - priority[b.health];
    })
    .slice(0, 6);

  return (
    <div className="fade-up">
      <PageHeader
        title="Overview"
        subtitle="Live operational health across the ingestion pipeline and services."
        actions={<WindowSelector value={windowSeconds} onChange={setWindowSeconds} />}
      />

      {error && <ErrorState message={error.message} />}

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Logs in window"
          value={formatNumber(overview.data?.total_logs ?? 0)}
          hint={`${formatNumber(overview.data?.all_time_total_logs ?? 0)} stored all-time`}
          icon={Activity}
          tone="cyan"
          loading={overview.isLoading}
        />
        <StatCard
          label="Error rate"
          value={formatPercent(overview.data?.error_rate ?? 0)}
          hint={`${formatPercent(overview.data?.critical_rate ?? 0)} critical`}
          icon={Gauge}
          tone="rose"
          loading={overview.isLoading}
        />
        <StatCard
          label="p95 latency"
          value={formatMs(overview.data?.p95_response_time_ms ?? 0)}
          hint={`${formatMs(overview.data?.avg_response_time_ms ?? 0)} average`}
          icon={Clock3}
          tone="violet"
          loading={overview.isLoading}
        />
        <StatCard
          label="Active alerts"
          value={formatNumber(overview.data?.active_alerts ?? 0)}
          hint={`${formatNumber(overview.data?.service_count ?? 0)} services reporting`}
          icon={ShieldAlert}
          tone="amber"
          loading={overview.isLoading}
        />
      </div>

      <AnomalyStrip alerts={alerts.data?.alerts ?? []} rules={triggeredRules} />

      <div className="mt-4 grid gap-4 xl:grid-cols-3">
        <Panel
          className="xl:col-span-2"
          title="Log volume by severity"
          subtitle={`${windowSeconds / 60}m window · ${bucketSeconds}s buckets`}
          action={
            <span className="text-[0.65rem] text-muted">
              {formatNumber(overview.data?.total_logs ?? 0)} events
            </span>
          }
        >
          {timeseries.isLoading ? (
            <LoadingBlock />
          ) : timeseries.data ? (
            <VolumeChart data={timeseries.data.buckets} />
          ) : (
            <EmptyState title="No traffic yet" description="Start the log generator to populate this chart." />
          )}
        </Panel>

        <Panel title="Severity distribution" subtitle="Share of logs by level">
          {overview.isLoading ? (
            <LoadingBlock />
          ) : overview.data ? (
            <SeverityDonut levels={overview.data.levels} />
          ) : (
            <EmptyState title="No logs available" />
          )}
        </Panel>
      </div>

      <div className="mt-4 grid gap-4 xl:grid-cols-3">
        <Panel
          className="xl:col-span-2"
          title="Response-time trend"
          subtitle="Average and p95 latency per bucket"
        >
          {timeseries.isLoading ? (
            <LoadingBlock />
          ) : timeseries.data ? (
            <LatencyChart data={timeseries.data.buckets} />
          ) : (
            <EmptyState title="No latency data" />
          )}
        </Panel>

        <Panel
          title="Service health"
          subtitle={`${serviceRows.length} services in window`}
          action={
            <Link to="/services" className="text-[0.7rem] font-medium text-sage hover:text-sage/70">
              View all
            </Link>
          }
          bodyClassName="p-0"
        >
          {services.isLoading ? (
            <LoadingBlock />
          ) : serviceRows.length > 0 ? (
            <div className="divide-y divide-line">
              {serviceRows.map((service) => (
                <Link
                  key={service.service}
                  to={`/services/${encodeURIComponent(service.service)}`}
                  className="flex items-center justify-between gap-3 px-4 py-2.5 transition-colors hover:bg-hover"
                >
                  <div className="min-w-0">
                    <p className="truncate text-xs font-medium text-ink">{service.service}</p>
                    <p className="mt-0.5 text-[0.65rem] text-muted">
                      {formatNumber(service.total)} logs · {formatPercent(service.error_rate)} errors
                    </p>
                  </div>
                  <div className="flex shrink-0 items-center gap-3">
                    <span className="mono text-[0.65rem] text-muted">
                      {formatMs(service.p95_response_time_ms)}
                    </span>
                    <HealthBadge health={service.health} />
                  </div>
                </Link>
              ))}
            </div>
          ) : (
            <EmptyState title="No services reporting" icon={Server} />
          )}
        </Panel>
      </div>

      <div className="mt-4 grid gap-4 xl:grid-cols-2">
        <Panel
          title="Recent alerts"
          subtitle="Most recent detections"
          action={
            <Link to="/alerts" className="text-[0.7rem] font-medium text-sage hover:text-sage">
              Full history
            </Link>
          }
          bodyClassName="p-0"
        >
          {alerts.isLoading ? (
            <LoadingBlock />
          ) : alerts.data && alerts.data.alerts.length > 0 ? (
            <div className="divide-y divide-line">
              {alerts.data.alerts.slice(0, 5).map((alert) => (
                <div key={alert.id} className="flex items-start gap-3 px-4 py-3">
                  <span className="mt-0.5">
                    <SeverityBadge severity={alert.severity} />
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="line-clamp-1 text-xs text-ink/80">{alert.message}</p>
                    <p className="mt-0.5 text-[0.65rem] text-muted">
                      {alert.service ?? "Global"} · {timeAgo(alert.created_at)}
                    </p>
                  </div>
                  <AlertTriangle size={14} className="mt-0.5 shrink-0 text-muted/80" />
                </div>
              ))}
            </div>
          ) : (
            <EmptyState title="No alerts" description="The detector has not raised any alerts yet." icon={ShieldAlert} />
          )}
        </Panel>

        <Panel
          title="Live log tail"
          subtitle="Newest ingested events"
          action={
            <Link to="/logs" className="text-[0.7rem] font-medium text-sage hover:text-sage">
              Open logs
            </Link>
          }
          bodyClassName="p-0"
        >
          {logs.isLoading ? (
            <LoadingBlock />
          ) : logs.data && logs.data.logs.length > 0 ? (
            <div className="divide-y divide-line">
              {logs.data.logs.slice(0, 8).map((log) => (
                <div key={log.log_id} className="flex items-center gap-2.5 px-4 py-2">
                  <LevelBadge level={log.level} />
                  <span className="shrink-0 text-[0.65rem] text-muted">{log.service}</span>
                  <span className="min-w-0 flex-1 truncate text-[0.7rem] text-muted">{log.message}</span>
                  <span className="mono shrink-0 text-[0.62rem] text-muted/80">{timeAgo(log.timestamp)}</span>
                </div>
              ))}
            </div>
          ) : (
            <EmptyState title="Waiting for logs" description="Run the generator to see events here." />
          )}
        </Panel>
      </div>
    </div>
  );
}
