import { useEffect, useState, type ReactNode } from "react";
import { Link, NavLink, useLocation } from "react-router-dom";
import {
  Activity,
  Bell,
  BookOpen,
  ExternalLink,
  LayoutDashboard,
  Menu,
  ScrollText,
  SearchCode,
  Server,
  ShieldAlert,
  X,
} from "lucide-react";
import clsx from "clsx";

import { useHealth, useNotificationSettings, useUpdateNotificationSettings } from "../api/queries";
import type { LiveStatus } from "../hooks/useLiveEvents";
import { formatIstTime } from "../lib/format";
import { isPublicViewerMode } from "../lib/viewerMode";
import { LiveBadge, NotificationToggle } from "./ui";

const NAV_ITEMS = [
  { to: "/", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/logs", label: "Live logs", icon: ScrollText },
  { to: "/services", label: "Services", icon: Server },
  { to: "/anomalies", label: "Anomalies", icon: ShieldAlert },
  { to: "/alerts", label: "Alerts", icon: Bell },
  { to: "/system", label: "System", icon: Activity },
];

const TITLES: Record<string, string> = {
  "/": "Overview",
  "/logs": "Live logs",
  "/services": "Service health",
  "/anomalies": "Anomaly detection",
  "/alerts": "Alert history",
  "/system": "System status",
};

function Clock() {
  const [now, setNow] = useState(() => new Date());

  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  return (
    <span className="mono hidden text-[0.68rem] text-muted sm:inline">
      {formatIstTime(now)} IST
    </span>
  );
}

function AlertNotificationsControl() {
  const settings = useNotificationSettings();
  const mutation = useUpdateNotificationSettings();
  const enabled = settings.data?.enabled ?? true;
  const busy = settings.isLoading || mutation.isPending || !settings.data;
  const error =
    settings.isError
      ? "Notification setting unavailable"
      : mutation.isError
        ? mutation.error.message
        : null;

  return (
    <NotificationToggle
      enabled={enabled}
      busy={busy}
      error={error}
      onToggle={(next) => {
        if (!settings.data || mutation.isPending) return;
        mutation.mutate({ enabled: next, updated_by: "dashboard" });
      }}
    />
  );
}

export default function Layout({
  children,
  liveStatus,
}: {
  children: ReactNode;
  liveStatus: LiveStatus;
}) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const health = useHealth();
  const publicViewer = isPublicViewerMode();

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  const title =
    TITLES[location.pathname] ??
    (location.pathname.startsWith("/services/") ? "Service detail" : "PulseLog");

  return (
    <div className="min-h-screen">
      {mobileOpen && (
        <button
          type="button"
          aria-label="Close navigation"
          className="fixed inset-0 z-30 bg-ink/35 lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      <aside
        className={clsx(
          "fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-line bg-shell transition-transform duration-200 lg:translate-x-0",
          mobileOpen ? "translate-x-0" : "-translate-x-full",
        )}
      >
        <div className="flex h-16 items-center justify-between px-5">
          <Link to="/" className="flex items-center gap-2.5">
            <span className="grid h-9 w-9 place-items-center rounded-md border border-sage/25 bg-sage/10 text-sage">
              <Activity size={19} strokeWidth={2.2} />
            </span>
            <span>
              <span className="block text-sm font-semibold tracking-tight text-ink">
                PulseLog
              </span>
              <span className="block text-[0.62rem] uppercase tracking-[0.18em] text-muted">
                Observability
              </span>
            </span>
          </Link>
          <button
            type="button"
            className="btn px-2 py-1.5 lg:hidden"
            onClick={() => setMobileOpen(false)}
            aria-label="Close menu"
          >
            <X size={15} />
          </button>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-3">
          <p className="px-2 pb-2 pt-1 text-[0.62rem] font-semibold uppercase tracking-[0.16em] text-muted/70">
            Monitor
          </p>
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                clsx("nav-link", isActive && "active")
              }
            >
              <item.icon size={16} strokeWidth={1.9} />
              {item.label}
            </NavLink>
          ))}

          {!publicViewer && (
            <>
              <p className="px-2 pb-2 pt-5 text-[0.62rem] font-semibold uppercase tracking-[0.16em] text-muted/70">
                Resources
              </p>
              <a
                href="/docs"
                target="_blank"
                rel="noreferrer"
                className="nav-link"
              >
                <BookOpen size={16} strokeWidth={1.9} />
                API documentation
                <ExternalLink size={12} className="ml-auto text-muted/60" />
              </a>
              <a href="/dashboard/" className="nav-link">
                <SearchCode size={16} strokeWidth={1.9} />
                Dashboard home
              </a>
            </>
          )}
        </nav>

        <div className="border-t border-line p-3">
          <div className="rounded-md border border-line bg-panel p-3">
            <div className="flex items-center justify-between">
              <span className="text-[0.65rem] font-semibold uppercase tracking-wider text-muted">
                Backend
              </span>
              <span
                className={clsx(
                  "h-1.5 w-1.5 rounded-full",
                  health.isSuccess && health.data.status === "ready"
                    ? "bg-success live-dot"
                    : health.isError
                      ? "bg-danger"
                      : "bg-warning",
                )}
              />
            </div>
            <p className="mt-1 text-xs font-medium text-ink">
              {health.isSuccess
                ? health.data.status === "ready"
                  ? "API & database ready"
                  : "API starting"
                : health.isError
                  ? "API unreachable"
                  : "Checking API…"}
            </p>
            <p className="mt-0.5 text-[0.65rem] text-muted/80">
              {health.data ? `v${health.data.version}` : "PulseLog local"}
            </p>
          </div>
        </div>
      </aside>

      <div className="min-w-0 lg:pl-64">
        <header className="sticky top-0 z-20 flex h-14 items-center gap-2 border-b border-line bg-ivory/85 px-2.5 backdrop-blur-xl sm:h-16 sm:gap-3 sm:px-6">
          <button
            type="button"
            className="btn shrink-0 px-2 py-1.5 lg:hidden"
            onClick={() => setMobileOpen(true)}
            aria-label="Open menu"
          >
            <Menu size={17} />
          </button>

          <div className="min-w-0 flex-1">
            <p className="hidden text-[0.62rem] uppercase tracking-[0.16em] text-muted/80 sm:block">
              Real-time log monitor
            </p>
            <h2 className="truncate text-sm font-semibold text-ink" title={title}>
              {title}
            </h2>
          </div>

          <div className="flex shrink-0 items-center gap-1 sm:gap-3">
            <AlertNotificationsControl />
            <Clock />
            <LiveBadge status={liveStatus} />
          </div>
        </header>

        <main className="mx-auto w-full min-w-0 max-w-[1500px] px-3 py-4 sm:px-6 sm:py-6">
          {children}
        </main>

        <footer className="mx-auto flex w-full max-w-[1500px] flex-wrap items-center justify-between gap-2 px-4 pb-6 text-[0.65rem] text-muted/80 sm:px-6">
          <span>PulseLog · local observability stack</span>
          <span className="mono">FastAPI · SQLite · React · Recharts</span>
        </footer>
      </div>
    </div>
  );
}
