import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2, RotateCcw, Save, ShieldAlert, SlidersHorizontal } from "lucide-react";

import { useAnomalies, useConfig, useUpdateConfig } from "../api/queries";
import type { DetectionConfig, RuleStatus } from "../api/types";
import {
  EmptyState,
  ErrorState,
  LoadingBlock,
  PageHeader,
  Panel,
  ProgressBar,
  SeverityBadge,
} from "../components/ui";
import { formatMs, formatNumber, formatPercent } from "../lib/format";

const ruleLabels: Record<string, string> = {
  high_error_rate: "Error rate",
  critical_rate: "Critical rate",
  high_latency: "p95 latency",
};

interface FormState {
  windowSeconds: number;
  minSamples: number;
  errorRatePct: number;
  criticalRatePct: number;
  latencyMs: number;
  cooldownSeconds: number;
}

function toForm(config: DetectionConfig): FormState {
  return {
    windowSeconds: config.window_seconds,
    minSamples: config.min_samples,
    errorRatePct: Math.round(config.error_rate_threshold * 1000) / 10,
    criticalRatePct: Math.round(config.critical_rate_threshold * 1000) / 10,
    latencyMs: config.latency_p95_threshold_ms,
    cooldownSeconds: config.cooldown_seconds,
  };
}

function RuleCard({ rule, samples }: { rule: RuleStatus; samples: number }) {
  const isLatency = rule.alert_type === "high_latency";
  const ratio = isLatency
    ? Math.min(1, rule.value / Math.max(1, rule.threshold * 2))
    : rule.value;
  const marker = isLatency ? 0.5 : rule.threshold;

  return (
    <div
      className={`rounded-md border p-3.5 ${
        rule.triggered
          ? "border-danger/25 bg-danger/[0.06]"
          : "border-line bg-hover"
      }`}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold text-ink">
          {ruleLabels[rule.alert_type] ?? rule.alert_type}
        </span>
        <SeverityBadge severity={rule.severity} />
      </div>
      <div className="mt-2 flex items-end justify-between gap-2">
        <p className="mono text-lg text-ink">
          {isLatency ? formatMs(rule.value) : formatPercent(rule.value)}
        </p>
        <span
          className={`text-[0.62rem] font-semibold uppercase tracking-wide ${
            rule.triggered
              ? "text-danger-deep"
              : rule.sample_sufficient
                ? "text-success-deep"
                : "text-muted"
          }`}
        >
          {rule.triggered ? "triggered" : rule.sample_sufficient ? "ok" : "low sample"}
        </span>
      </div>
      <div className="mt-2">
        <ProgressBar
          value={ratio}
          threshold={marker}
          tone={rule.triggered ? "rose" : "emerald"}
        />
      </div>
      <p className="mt-1.5 text-[0.62rem] text-muted">
        threshold {isLatency ? formatMs(rule.threshold) : formatPercent(rule.threshold)} ·{" "}
        {formatNumber(samples)} samples
      </p>
    </div>
  );
}

export default function Anomalies() {
  const anomalies = useAnomalies();
  const config = useConfig();
  const update = useUpdateConfig();
  const [form, setForm] = useState<FormState | null>(null);

  useEffect(() => {
    if (config.data) setForm(toForm(config.data));
  }, [config.data]);

  const updateField = (field: keyof FormState, value: number) => {
    setForm((current) => (current ? { ...current, [field]: value } : current));
  };

  const save = () => {
    if (!form) return;
    update.mutate({
      window_seconds: form.windowSeconds,
      min_samples: form.minSamples,
      error_rate_threshold: form.errorRatePct / 100,
      critical_rate_threshold: form.criticalRatePct / 100,
      latency_p95_threshold_ms: form.latencyMs,
      cooldown_seconds: form.cooldownSeconds,
    });
  };

  const services = [...(anomalies.data?.services ?? [])].sort((a, b) => {
    const aTriggered = a.rules.some((rule) => rule.triggered) ? 0 : 1;
    const bTriggered = b.rules.some((rule) => rule.triggered) ? 0 : 1;
    return aTriggered - bTriggered || (a.service ?? "").localeCompare(b.service ?? "");
  });

  return (
    <div className="fade-up">
      <PageHeader
        title="Anomaly detection"
        subtitle="Sliding-window rules for error rates, critical rates and p95 latency."
        actions={
          <span className="rounded-md border border-line bg-hover px-2.5 py-1.5 text-[0.68rem] text-muted">
            window {anomalies.data?.window_seconds ?? "—"}s ·{" "}
            {formatNumber(anomalies.data?.global_scope.metrics.total ?? 0)} samples
          </span>
        }
      />

      {(anomalies.error || config.error) && (
        <ErrorState message={(anomalies.error ?? config.error)!.message} />
      )}

      <Panel
        title="Global rule state"
        subtitle="Evaluated continuously against the current time window"
      >
        {anomalies.isLoading ? (
          <LoadingBlock />
        ) : anomalies.data ? (
          <div className="grid gap-3 sm:grid-cols-3">
            {anomalies.data.global_scope.rules.map((rule) => (
              <RuleCard
                key={rule.alert_type}
                rule={rule}
                samples={anomalies.data!.global_scope.metrics.total}
              />
            ))}
          </div>
        ) : (
          <EmptyState title="No detection state" icon={ShieldAlert} />
        )}
      </Panel>

      <div className="mt-4 grid gap-4 xl:grid-cols-[1.25fr_1fr]">
        <Panel
          title="Per-service attribution"
          subtitle="Which services are crossing thresholds?"
          bodyClassName="p-0"
        >
          {anomalies.isLoading ? (
            <LoadingBlock />
          ) : services.length > 0 ? (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Service</th>
                    <th className="text-right">Logs</th>
                    <th className="text-right">Error rate</th>
                    <th className="text-right">p95</th>
                    <th>Triggered rules</th>
                  </tr>
                </thead>
                <tbody>
                  {services.map((scope) => {
                    const triggered = scope.rules.filter((rule) => rule.triggered);
                    return (
                      <tr key={scope.service}>
                        <td>
                          <Link
                            to={`/services/${encodeURIComponent(scope.service ?? "")}`}
                            className="font-medium text-ink hover:text-sage"
                          >
                            {scope.service}
                          </Link>
                        </td>
                        <td className="mono text-right text-muted">
                          {formatNumber(scope.metrics.total)}
                        </td>
                        <td className="mono text-right text-ink/80">
                          {formatPercent(scope.metrics.error_rate)}
                        </td>
                        <td className="mono text-right text-ink/80">
                          {formatMs(scope.metrics.p95_response_time_ms)}
                        </td>
                        <td>
                          {triggered.length > 0 ? (
                            <div className="flex flex-wrap gap-1">
                              {triggered.map((rule) => (
                                <span
                                  key={rule.alert_type}
                                  className="rounded-md border border-danger/20 bg-danger/10 px-1.5 py-0.5 text-[0.62rem] font-medium text-danger-deep"
                                >
                                  {ruleLabels[rule.alert_type] ?? rule.alert_type}
                                </span>
                              ))}
                            </div>
                          ) : (
                            <span className="text-[0.65rem] text-muted/80">within thresholds</span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState
              title="No service samples"
              description="Per-service rules activate once each service has enough recent logs."
            />
          )}
        </Panel>

        <Panel
          title="Threshold configuration"
          subtitle="Persisted in SQLite and applied immediately"
          action={
            <span className="grid h-7 w-7 place-items-center rounded-md border border-line bg-hover text-muted">
              <SlidersHorizontal size={14} />
            </span>
          }
        >
          {config.isLoading || !form ? (
            <LoadingBlock />
          ) : (
            <div className="space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <label className="block">
                  <span className="mb-1 block text-[0.68rem] text-muted">Window (seconds)</span>
                  <input
                    className="input"
                    type="number"
                    min={10}
                    max={3600}
                    value={form.windowSeconds}
                    onChange={(event) => updateField("windowSeconds", Number(event.target.value))}
                  />
                </label>
                <label className="block">
                  <span className="mb-1 block text-[0.68rem] text-muted">Min samples</span>
                  <input
                    className="input"
                    type="number"
                    min={5}
                    max={10000}
                    value={form.minSamples}
                    onChange={(event) => updateField("minSamples", Number(event.target.value))}
                  />
                </label>
                <label className="block">
                  <span className="mb-1 block text-[0.68rem] text-muted">Error rate (%)</span>
                  <input
                    className="input"
                    type="number"
                    min={0.1}
                    max={100}
                    step={0.1}
                    value={form.errorRatePct}
                    onChange={(event) => updateField("errorRatePct", Number(event.target.value))}
                  />
                </label>
                <label className="block">
                  <span className="mb-1 block text-[0.68rem] text-muted">Critical rate (%)</span>
                  <input
                    className="input"
                    type="number"
                    min={0.1}
                    max={100}
                    step={0.1}
                    value={form.criticalRatePct}
                    onChange={(event) => updateField("criticalRatePct", Number(event.target.value))}
                  />
                </label>
                <label className="block">
                  <span className="mb-1 block text-[0.68rem] text-muted">p95 latency (ms)</span>
                  <input
                    className="input"
                    type="number"
                    min={1}
                    step={50}
                    value={form.latencyMs}
                    onChange={(event) => updateField("latencyMs", Number(event.target.value))}
                  />
                </label>
                <label className="block">
                  <span className="mb-1 block text-[0.68rem] text-muted">Cooldown (seconds)</span>
                  <input
                    className="input"
                    type="number"
                    min={1}
                    max={86400}
                    value={form.cooldownSeconds}
                    onChange={(event) => updateField("cooldownSeconds", Number(event.target.value))}
                  />
                </label>
              </div>

              {update.isError && <ErrorState message={update.error.message} />}
              {update.isSuccess && (
                <div className="flex items-center gap-2 rounded-md border border-success/20 bg-success/5 px-3 py-2 text-[0.7rem] text-success-deep">
                  <CheckCircle2 size={14} />
                  Saved. New thresholds are active immediately.
                </div>
              )}

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  className="btn btn-primary flex-1"
                  onClick={save}
                  disabled={update.isPending}
                >
                  <Save size={14} />
                  {update.isPending ? "Saving…" : "Save thresholds"}
                </button>
                <button
                  type="button"
                  className="btn"
                  onClick={() => {
                    if (config.data) setForm(toForm(config.data));
                  }}
                  disabled={update.isPending}
                >
                  <RotateCcw size={14} />
                  Reset
                </button>
              </div>

              <p className="text-[0.62rem] leading-relaxed text-muted/80">
                Rules only evaluate after the minimum sample count is reached. Alerts are
                de-duplicated per rule, scope and service for the cooldown period.
              </p>
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
}
