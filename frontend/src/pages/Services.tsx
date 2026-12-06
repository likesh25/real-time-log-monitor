import { useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, ArrowUpRight, CheckCircle2, Server, ShieldAlert } from "lucide-react";

import { useServices } from "../api/queries";
import type { Health } from "../api/types";
import {
  EmptyState,
  ErrorState,
  HealthBadge,
  LoadingBlock,
  PageHeader,
  Panel,
  StatCard,
} from "../components/ui";
import WindowSelector from "../components/WindowSelector";
import { formatMs, formatNumber, formatPercent, timeAgo } from "../lib/format";

const healthOrder: Record<Health, number> = {
  critical: 0,
  degraded: 1,
  unknown: 2,
  healthy: 3,
};

export default function Services() {
  const [windowSeconds, setWindowSeconds] = useState(900);
  const services = useServices(windowSeconds);
  const rows = [...(services.data?.services ?? [])].sort(
    (a, b) => healthOrder[a.health] - healthOrder[b.health] || a.service.localeCompare(b.service),
  );

  const count = (health: Health) => rows.filter((row) => row.health === health).length;

  return (
    <div className="fade-up">
      <PageHeader
        title="Service health"
        subtitle="Per-service error rates, latency and detection state."
        actions={<WindowSelector value={windowSeconds} onChange={setWindowSeconds} />}
      />

      {services.error && <ErrorState message={services.error.message} />}

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Services"
          value={formatNumber(rows.length)}
          hint="known in local database"
          icon={Server}
          tone="cyan"
          loading={services.isLoading}
        />
        <StatCard
          label="Healthy"
          value={formatNumber(count("healthy"))}
          hint="within all thresholds"
          icon={CheckCircle2}
          tone="emerald"
          loading={services.isLoading}
        />
        <StatCard
          label="Degraded"
          value={formatNumber(count("degraded"))}
          hint="elevated error rate"
          icon={AlertTriangle}
          tone="amber"
          loading={services.isLoading}
        />
        <StatCard
          label="Critical"
          value={formatNumber(count("critical"))}
          hint="critical rate or latency"
          icon={ShieldAlert}
          tone="rose"
          loading={services.isLoading}
        />
      </div>

      <Panel
        className="mt-4"
        title="All services"
        subtitle={`${windowSeconds / 60}m observation window`}
        bodyClassName="p-0"
      >
        {services.isLoading ? (
          <LoadingBlock />
        ) : rows.length > 0 ? (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Service</th>
                  <th>Health</th>
                  <th className="text-right">Logs</th>
                  <th className="text-right">Errors</th>
                  <th className="text-right">Error rate</th>
                  <th className="text-right">p95 latency</th>
                  <th>Last seen</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.service}>
                    <td>
                      <Link
                        to={`/services/${encodeURIComponent(row.service)}`}
                        className="font-medium text-ink hover:text-sage"
                      >
                        {row.service}
                      </Link>
                    </td>
                    <td>
                      <HealthBadge health={row.health} />
                    </td>
                    <td className="mono text-right text-muted">{formatNumber(row.total)}</td>
                    <td className="mono text-right">
                      <span className={row.errors > 0 ? "text-danger-deep" : "text-muted"}>
                        {formatNumber(row.errors)}
                      </span>
                    </td>
                    <td className="mono text-right text-ink/80">{formatPercent(row.error_rate)}</td>
                    <td className="mono text-right text-ink/80">{formatMs(row.p95_response_time_ms)}</td>
                    <td className="whitespace-nowrap text-xs text-muted">{timeAgo(row.last_seen)}</td>
                    <td className="text-right">
                      <Link
                        to={`/services/${encodeURIComponent(row.service)}`}
                        className="inline-flex text-muted hover:text-sage"
                        aria-label={`Open ${row.service}`}
                      >
                        <ArrowUpRight size={15} />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            title="No services reporting"
            description="Services appear here after their first log is ingested."
            icon={Server}
          />
        )}
      </Panel>
    </div>
  );
}
