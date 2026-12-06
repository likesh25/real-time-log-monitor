import { useEffect, useState } from "react";
import { Bell, Check, Clock3, FilterX, ShieldAlert } from "lucide-react";

import { useAcknowledgeAlert, useAlerts, useAlertStats, useServices } from "../api/queries";
import type { Severity } from "../api/types";
import {
  EmptyState,
  ErrorState,
  LoadingBlock,
  PageHeader,
  Pagination,
  Panel,
  SeverityBadge,
  StatCard,
} from "../components/ui";
import { formatNumber, formatPercent, timeAgo } from "../lib/format";

const PAGE_SIZE = 20;
const SEVERITIES: Severity[] = ["critical", "high", "medium", "low"];
const ALERT_TYPES = [
  { value: "high_error_rate", label: "High error rate" },
  { value: "critical_rate", label: "Critical rate" },
  { value: "high_latency", label: "Latency spike" },
];

const typeLabels: Record<string, string> = {
  high_error_rate: "High error rate",
  critical_rate: "Critical rate",
  high_latency: "Latency spike",
};

function alertValue(alertType: string, value: number): string {
  return alertType === "high_latency" ? `${Math.round(value)}ms` : formatPercent(value);
}

export default function Alerts() {
  const [severity, setSeverity] = useState<Severity | "">("");
  const [alertType, setAlertType] = useState("");
  const [service, setService] = useState("");
  const [ackFilter, setAckFilter] = useState<"all" | "false" | "true">("all");
  const [page, setPage] = useState(1);

  const services = useServices(3600);
  const stats = useAlertStats();
  const alerts = useAlerts({
    limit: PAGE_SIZE,
    offset: (page - 1) * PAGE_SIZE,
    severity: severity || undefined,
    alert_type: alertType || undefined,
    service: service || undefined,
    acknowledged: ackFilter === "all" ? undefined : ackFilter === "true",
  });
  const acknowledge = useAcknowledgeAlert();

  useEffect(() => {
    setPage(1);
  }, [severity, alertType, service, ackFilter]);

  useEffect(() => {
    if (!alerts.data) return;
    const totalPages = Math.max(1, Math.ceil(alerts.data.total / PAGE_SIZE));
    if (page > totalPages) setPage(totalPages);
  }, [alerts.data, page]);

  const resetFilters = () => {
    setSeverity("");
    setAlertType("");
    setService("");
    setAckFilter("all");
  };

  return (
    <div className="fade-up">
      <PageHeader
        title="Alert history"
        subtitle="Every detection persisted by the anomaly engine, with cooldown-aware de-duplication."
        actions={
          <button type="button" className="btn" onClick={resetFilters}>
            <FilterX size={14} />
            Reset filters
          </button>
        }
      />

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Total alerts"
          value={formatNumber(stats.data?.total ?? 0)}
          hint="all persisted detections"
          icon={Bell}
          tone="cyan"
          loading={stats.isLoading}
        />
        <StatCard
          label="Unacknowledged"
          value={formatNumber(stats.data?.unacknowledged ?? 0)}
          hint="needs operator review"
          icon={ShieldAlert}
          tone="rose"
          loading={stats.isLoading}
        />
        <StatCard
          label="Last 24 hours"
          value={formatNumber(stats.data?.last_24h ?? 0)}
          hint="recent detections"
          icon={Clock3}
          tone="amber"
          loading={stats.isLoading}
        />
        <StatCard
          label="Last alert"
          value={stats.data?.last_alert_at ? timeAgo(stats.data.last_alert_at) : "Never"}
          hint={stats.data?.last_alert_at ?? "no alerts raised"}
          icon={ShieldAlert}
          tone="violet"
          loading={stats.isLoading}
        />
      </div>

      <Panel className="mt-4" bodyClassName="p-3">
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
          <select
            className="input"
            value={severity}
            onChange={(event) => setSeverity(event.target.value as Severity | "")}
            aria-label="Filter by severity"
          >
            <option value="">All severities</option>
            {SEVERITIES.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>

          <select
            className="input"
            value={alertType}
            onChange={(event) => setAlertType(event.target.value)}
            aria-label="Filter by alert type"
          >
            <option value="">All alert types</option>
            {ALERT_TYPES.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>

          <select
            className="input"
            value={service}
            onChange={(event) => setService(event.target.value)}
            aria-label="Filter by service"
          >
            <option value="">All services</option>
            {services.data?.services.map((item) => (
              <option key={item.service} value={item.service}>
                {item.service}
              </option>
            ))}
          </select>

          <select
            className="input"
            value={ackFilter}
            onChange={(event) => setAckFilter(event.target.value as typeof ackFilter)}
            aria-label="Filter by acknowledgement"
          >
            <option value="all">All acknowledgements</option>
            <option value="false">Unacknowledged</option>
            <option value="true">Acknowledged</option>
          </select>
        </div>
      </Panel>

      {alerts.error && <ErrorState message={alerts.error.message} />}
      {acknowledge.isError && <ErrorState message={acknowledge.error.message} />}

      <Panel
        title="Detections"
        subtitle={`${formatNumber(alerts.data?.total ?? 0)} alerts matching filters`}
        bodyClassName="p-0"
      >
        {alerts.isLoading ? (
          <LoadingBlock />
        ) : alerts.data && alerts.data.alerts.length > 0 ? (
          <>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Severity</th>
                    <th>Type</th>
                    <th>Scope</th>
                    <th>Message</th>
                    <th className="text-right">Value</th>
                    <th>Time</th>
                    <th className="text-right">Action</th>
                  </tr>
                </thead>
                <tbody>
                  {alerts.data.alerts.map((alert) => (
                    <tr key={alert.id}>
                      <td>
                        <SeverityBadge severity={alert.severity} />
                      </td>
                      <td className="whitespace-nowrap text-xs text-ink/80">
                        {typeLabels[alert.alert_type] ?? alert.alert_type}
                      </td>
                      <td className="whitespace-nowrap text-xs text-muted">
                        {alert.scope === "global" ? "Global" : alert.service}
                      </td>
                      <td className="max-w-[390px]">
                        <span className="line-clamp-2 text-muted" title={alert.message}>
                          {alert.message}
                        </span>
                      </td>
                      <td className="mono whitespace-nowrap text-right text-[0.7rem] text-ink/80">
                        {alertValue(alert.alert_type, alert.metric_value)}
                        <span className="ml-1 text-muted/80">/ {alertValue(alert.alert_type, alert.threshold)}</span>
                      </td>
                      <td className="whitespace-nowrap text-[0.68rem] text-muted">
                        {timeAgo(alert.created_at)}
                      </td>
                      <td className="text-right">
                        {alert.acknowledged ? (
                          <span className="inline-flex items-center gap-1 text-[0.65rem] text-success-deep">
                            <Check size={12} />
                            Acknowledged
                          </span>
                        ) : (
                          <button
                            type="button"
                            className="btn px-2 py-1 text-[0.65rem]"
                            onClick={() => acknowledge.mutate(alert.id)}
                            disabled={acknowledge.isPending}
                          >
                            <Check size={12} />
                            Acknowledge
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination
              page={page}
              pageSize={PAGE_SIZE}
              total={alerts.data.total}
              onPageChange={setPage}
            />
          </>
        ) : (
          <EmptyState
            title="No alerts match these filters"
            description="Alerts appear when error, critical or latency thresholds are crossed."
            icon={ShieldAlert}
          />
        )}
      </Panel>
    </div>
  );
}
