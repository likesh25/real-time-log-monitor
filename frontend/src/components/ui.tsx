import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import {
  AlertTriangle,
  Bell,
  BellOff,
  ChevronLeft,
  ChevronRight,
  Inbox,
  Loader2,
  XCircle,
} from "lucide-react";
import clsx from "clsx";

import type { Health, LogLevel, Severity } from "../api/types";
import type { LiveStatus } from "../hooks/useLiveEvents";

type Tone = "cyan" | "violet" | "rose" | "emerald" | "amber" | "slate";

const toneClasses: Record<Tone, { icon: string; bar: string }> = {
  cyan: {
    icon: "border-sage/20 bg-sage/10 text-sage",
    bar: "bg-sage",
  },
  violet: {
    icon: "border-sage-soft/30 bg-sage-soft/15 text-sage-soft",
    bar: "bg-sage-soft",
  },
  rose: {
    icon: "border-danger/25 bg-danger/10 text-danger-deep",
    bar: "bg-danger",
  },
  emerald: {
    icon: "border-success/25 bg-success/10 text-success-deep",
    bar: "bg-success",
  },
  amber: {
    icon: "border-warning/30 bg-warning/10 text-warning-deep",
    bar: "bg-warning",
  },
  slate: {
    icon: "border-line bg-hover text-muted",
    bar: "bg-muted",
  },
};

export function Panel({
  title,
  subtitle,
  action,
  children,
  className,
  bodyClassName,
}: {
  title?: string;
  subtitle?: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
  bodyClassName?: string;
}) {
  return (
    <section className={clsx("panel", className)}>
      {(title || action) && (
        <header className="flex flex-wrap items-start justify-between gap-3 border-b border-line px-4 py-3.5">
          <div className="min-w-0">
            {title && (
              <h2 className="text-sm font-semibold tracking-tight text-ink">
                {title}
              </h2>
            )}
            {subtitle && (
              <p className="mt-0.5 text-xs text-muted">{subtitle}</p>
            )}
          </div>
          {action && <div className="shrink-0">{action}</div>}
        </header>
      )}
      <div className={clsx(bodyClassName ?? "p-4")}>{children}</div>
    </section>
  );
}

export function StatCard({
  label,
  value,
  hint,
  icon: Icon,
  tone = "cyan",
  loading = false,
}: {
  label: string;
  value: string;
  hint?: string;
  icon: LucideIcon;
  tone?: Tone;
  loading?: boolean;
}) {
  const palette = toneClasses[tone];
  return (
    <div className="panel relative overflow-hidden p-4">
      <div className="relative flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-[0.68rem] font-semibold uppercase tracking-[0.12em] text-muted">
            {label}
          </p>
          {loading ? (
            <div className="mt-2 h-7 w-24 animate-pulse rounded bg-hover" />
          ) : (
            <p className="mt-1 truncate text-2xl font-semibold tracking-tight text-ink">
              {value}
            </p>
          )}
          {hint && <p className="mt-1 truncate text-xs text-muted">{hint}</p>}
        </div>
        <span
          className={clsx(
            "grid h-9 w-9 shrink-0 place-items-center rounded-md border",
            palette.icon,
          )}
        >
          <Icon size={17} strokeWidth={1.8} />
        </span>
      </div>
    </div>
  );
}

const levelStyles: Record<LogLevel, string> = {
  INFO: "border-sage/25 bg-sage/10 text-sage",
  WARNING: "border-warning/30 bg-warning/10 text-warning-deep",
  ERROR: "border-danger/25 bg-danger/10 text-danger-deep",
  CRITICAL: "border-danger/40 bg-danger/15 text-danger-deep",
};

export function LevelBadge({ level }: { level: LogLevel }) {
  return (
    <span
      className={clsx(
        "inline-flex items-center rounded border px-1.5 py-0.5 text-[0.64rem] font-semibold tracking-wide",
        levelStyles[level],
      )}
    >
      {level}
    </span>
  );
}

const severityStyles: Record<Severity, string> = {
  critical: "border-danger/40 bg-danger/15 text-danger-deep",
  high: "border-danger/25 bg-danger/10 text-danger-deep",
  medium: "border-warning/30 bg-warning/10 text-warning-deep",
  low: "border-sage/25 bg-sage/10 text-sage",
};

export function SeverityBadge({ severity }: { severity: Severity }) {
  return (
    <span
      className={clsx(
        "inline-flex items-center rounded border px-1.5 py-0.5 text-[0.64rem] font-semibold uppercase tracking-wide",
        severityStyles[severity],
      )}
    >
      {severity}
    </span>
  );
}

const healthStyles: Record<Health, { dot: string; text: string; label: string }> = {
  healthy: { dot: "bg-success", text: "text-success-deep", label: "Healthy" },
  degraded: { dot: "bg-warning", text: "text-warning-deep", label: "Degraded" },
  critical: { dot: "bg-danger", text: "text-danger-deep", label: "Critical" },
  unknown: { dot: "bg-muted/60", text: "text-muted", label: "No data" },
};

export function HealthBadge({ health }: { health: Health }) {
  const style = healthStyles[health];
  return (
    <span className={clsx("inline-flex items-center gap-1.5 text-xs font-medium", style.text)}>
      <span className={clsx("h-1.5 w-1.5 rounded-full", style.dot)} />
      {style.label}
    </span>
  );
}

export function NotificationToggle({
  enabled,
  onToggle,
  busy = false,
  error,
}: {
  enabled: boolean;
  onToggle: (enabled: boolean) => void;
  busy?: boolean;
  error?: string | null;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={enabled}
      aria-label={`Alert notifications ${enabled ? "on" : "off"}`}
      aria-busy={busy}
      title={
        error ??
        "PulseLog and Lambda alert notifications. CloudWatch safety alarms remain active."
      }
      disabled={busy}
      onClick={() => onToggle(!enabled)}
      className={clsx(
        "inline-flex items-center gap-2 rounded-full border px-2 py-1 text-[0.68rem] font-semibold transition-colors sm:px-2.5",
        "disabled:cursor-wait disabled:opacity-60",
        enabled
          ? "border-success/25 bg-success/10 text-success-deep hover:bg-success/15"
          : "border-warning/35 bg-warning/10 text-warning-deep hover:bg-warning/15",
      )}
    >
      {enabled ? (
        <Bell size={13} strokeWidth={2} />
      ) : (
        <BellOff size={13} strokeWidth={2} />
      )}
      <span className="hidden whitespace-nowrap sm:inline">
        Alerts {enabled ? "ON" : "OFF"}
      </span>
      <span
        className={clsx(
          "relative inline-flex h-3.5 w-6 shrink-0 items-center rounded-full transition-colors",
          enabled ? "bg-success/70" : "bg-muted/40",
        )}
        aria-hidden="true"
      >
        <span
          className={clsx(
            "absolute h-2.5 w-2.5 rounded-full bg-white shadow-sm transition-transform",
            enabled ? "translate-x-[0.8rem]" : "translate-x-[0.15rem]",
          )}
        />
      </span>
    </button>
  );
}

export function LiveBadge({ status }: { status: LiveStatus }) {
  const config = {
    live: {
      dot: "bg-success live-dot",
      text: "text-success-deep",
      label: "Live",
    },
    connecting: {
      dot: "bg-warning live-dot",
      text: "text-warning-deep",
      label: "Connecting",
    },
    offline: {
      dot: "bg-muted/60",
      text: "text-muted",
      label: "Polling",
    },
  }[status];

  return (
    <span
      role="status"
      aria-label={`WebSocket ${config.label}`}
      title={`WebSocket ${config.label}`}
      className={clsx(
        "inline-flex items-center gap-1.5 rounded-full border border-line bg-panel px-1.5 py-1 text-[0.68rem] font-semibold sm:px-2.5",
        config.text,
      )}
    >
      <span className={clsx("h-1.5 w-1.5 rounded-full", config.dot)} />
      {config.label}
      <span className="hidden items-center gap-1.5 sm:inline-flex">
        <span className="text-muted/40">·</span>
        <span className="font-normal text-muted">WS</span>
      </span>
    </span>
  );
}

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: string;
  subtitle?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        <h1 className="text-xl font-semibold tracking-tight text-ink sm:text-2xl">
          {title}
        </h1>
        {subtitle && <p className="mt-1 text-sm text-muted">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function EmptyState({
  title,
  description,
  icon: Icon = Inbox,
}: {
  title: string;
  description?: string;
  icon?: LucideIcon;
}) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 px-4 py-10 text-center">
      <span className="grid h-10 w-10 place-items-center rounded-md border border-line bg-hover text-muted">
        <Icon size={18} />
      </span>
      <p className="text-sm font-medium text-ink/80">{title}</p>
      {description && <p className="max-w-sm text-xs text-muted">{description}</p>}
    </div>
  );
}

export function ErrorState({ message }: { message: string }) {
  return (
    <div className="flex items-start gap-2 rounded-md border border-danger/25 bg-danger/5 p-3 text-xs text-danger-deep">
      <XCircle size={15} className="mt-0.5 shrink-0" />
      <div>
        <p className="font-semibold">Could not load data</p>
        <p className="mt-0.5 text-danger-deep/80">{message}</p>
      </div>
    </div>
  );
}

export function LoadingBlock({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 py-10 text-xs text-muted">
      <Loader2 size={15} className="animate-spin" />
      {label}
    </div>
  );
}

export function InlineWarning({ message }: { message: string }) {
  return (
    <div className="flex items-start gap-2 rounded-md border border-warning/30 bg-warning/10 p-3 text-xs text-warning-deep">
      <AlertTriangle size={15} className="mt-0.5 shrink-0" />
      <span>{message}</span>
    </div>
  );
}

export function Pagination({
  page,
  pageSize,
  total,
  onPageChange,
}: {
  page: number;
  pageSize: number;
  total: number;
  onPageChange: (page: number) => void;
}) {
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line px-4 py-3">
      <p className="text-xs text-muted">
        {total === 0
          ? "No results"
          : `Showing ${(page - 1) * pageSize + 1}–${Math.min(page * pageSize, total)} of ${total.toLocaleString()}`}
      </p>
      <div className="flex items-center gap-2">
        <button
          type="button"
          className="btn px-2 py-1.5"
          onClick={() => onPageChange(page - 1)}
          disabled={page <= 1}
          aria-label="Previous page"
        >
          <ChevronLeft size={15} />
        </button>
        <span className="min-w-16 text-center text-xs text-ink/80">
          {page} / {totalPages}
        </span>
        <button
          type="button"
          className="btn px-2 py-1.5"
          onClick={() => onPageChange(page + 1)}
          disabled={page >= totalPages}
          aria-label="Next page"
        >
          <ChevronRight size={15} />
        </button>
      </div>
    </div>
  );
}

export function ProgressBar({
  value,
  threshold,
  tone = "cyan",
}: {
  value: number;
  threshold?: number;
  tone?: Tone;
}) {
  const percent = Math.min(100, Math.max(0, value * 100));
  const thresholdPercent =
    threshold === undefined ? undefined : Math.min(100, Math.max(0, threshold * 100));
  return (
    <div className="relative h-1.5 w-full overflow-hidden rounded-full bg-line">
      <div
        className={clsx("h-full rounded-full transition-all", toneClasses[tone].bar)}
        style={{ width: `${percent}%` }}
      />
      {thresholdPercent !== undefined && (
        <div
          className="absolute top-0 h-full w-px bg-ink/40"
          style={{ left: `${thresholdPercent}%` }}
          title={`Threshold ${thresholdPercent.toFixed(0)}%`}
        />
      )}
    </div>
  );
}

export function KeyValue({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-4 border-b border-line py-2.5 last:border-none">
      <span className="text-xs text-muted">{label}</span>
      <span className="text-right text-xs font-medium text-ink">{value}</span>
    </div>
  );
}
