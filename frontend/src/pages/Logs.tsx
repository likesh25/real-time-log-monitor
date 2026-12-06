import { useEffect, useState } from "react";
import { FilterX, RefreshCw, Search, ScrollText } from "lucide-react";

import { useLogs, useServices } from "../api/queries";
import type { LogLevel } from "../api/types";
import {
  EmptyState,
  ErrorState,
  LevelBadge,
  LoadingBlock,
  PageHeader,
  Pagination,
  Panel,
} from "../components/ui";
import { formatDateTime, formatMs, formatNumber, timeAgo } from "../lib/format";

const PAGE_SIZE = 25;
const LEVELS: LogLevel[] = ["INFO", "WARNING", "ERROR", "CRITICAL"];

export default function Logs() {
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [service, setService] = useState("");
  const [level, setLevel] = useState<LogLevel | "">("");
  const [live, setLive] = useState(true);
  const [page, setPage] = useState(1);

  const services = useServices(3600);
  const logs = useLogs(
    {
      limit: PAGE_SIZE,
      offset: (page - 1) * PAGE_SIZE,
      service: service || undefined,
      level: level || undefined,
      search: search || undefined,
    },
    live,
  );

  useEffect(() => {
    const timer = window.setTimeout(() => setSearch(searchInput.trim()), 300);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  useEffect(() => {
    setPage(1);
  }, [search, service, level]);

  useEffect(() => {
    if (!logs.data) return;
    const totalPages = Math.max(1, Math.ceil(logs.data.total_logs / PAGE_SIZE));
    if (page > totalPages) setPage(totalPages);
  }, [logs.data, page]);

  const resetFilters = () => {
    setSearchInput("");
    setSearch("");
    setService("");
    setLevel("");
    setPage(1);
  };

  const hasFilters = Boolean(search || service || level);

  return (
    <div className="fade-up">
      <PageHeader
        title="Live logs"
        subtitle="Search and filter every persisted event in the ingestion pipeline."
        actions={
          <>
            <label className="flex cursor-pointer items-center gap-2 rounded-md border border-line bg-hover px-2.5 py-1.5 text-[0.7rem] text-muted">
              <input
                type="checkbox"
                className="accent-sage"
                checked={live}
                onChange={(event) => setLive(event.target.checked)}
              />
              Live
            </label>
            <button
              type="button"
              className="btn"
              onClick={() => void logs.refetch()}
              aria-label="Refresh logs"
            >
              <RefreshCw size={14} className={logs.isFetching ? "animate-spin" : ""} />
              Refresh
            </button>
          </>
        }
      />

      <Panel className="mb-4" bodyClassName="p-3">
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-[1fr_180px_150px_auto]">
          <div className="relative">
            <Search size={14} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-muted" />
            <input
              className="input pl-8"
              placeholder="Search message, service or log ID…"
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
            />
          </div>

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
            value={level}
            onChange={(event) => setLevel(event.target.value as LogLevel | "")}
            aria-label="Filter by level"
          >
            <option value="">All levels</option>
            {LEVELS.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>

          <button
            type="button"
            className="btn"
            onClick={resetFilters}
            disabled={!hasFilters}
          >
            <FilterX size={14} />
            Reset
          </button>
        </div>
      </Panel>

      {logs.error && <ErrorState message={logs.error.message} />}

      <Panel
        title="Event stream"
        subtitle={`${formatNumber(logs.data?.total_logs ?? 0)} matching logs`}
        action={
          logs.isFetching ? (
            <span className="flex items-center gap-1.5 text-[0.65rem] text-sage">
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-sage" />
              updating
            </span>
          ) : null
        }
        bodyClassName="p-0"
      >
        {logs.isLoading ? (
          <LoadingBlock label="Loading logs…" />
        ) : logs.data && logs.data.logs.length > 0 ? (
          <>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Time</th>
                    <th>Level</th>
                    <th>Service</th>
                    <th>Message</th>
                    <th>Status</th>
                    <th className="text-right">Latency</th>
                  </tr>
                </thead>
                <tbody>
                  {logs.data.logs.map((log) => (
                    <tr key={log.log_id}>
                      <td className="whitespace-nowrap">
                        <span className="mono text-[0.7rem] text-muted" title={formatDateTime(log.timestamp)}>
                          {formatDateTime(log.timestamp)}
                        </span>
                        <span className="ml-2 text-[0.62rem] text-muted/80">{timeAgo(log.timestamp)}</span>
                      </td>
                      <td>
                        <LevelBadge level={log.level} />
                      </td>
                      <td className="whitespace-nowrap text-ink/80">{log.service}</td>
                      <td className="max-w-[420px]">
                        <span className="line-clamp-1 text-muted" title={log.message}>
                          {log.message}
                        </span>
                      </td>
                      <td>
                        <span
                          className={
                            log.status_code >= 500
                              ? "mono text-[0.7rem] font-semibold text-danger-deep"
                              : log.status_code >= 400
                                ? "mono text-[0.7rem] font-semibold text-warning-deep"
                                : "mono text-[0.7rem] font-semibold text-success-deep"
                          }
                        >
                          {log.status_code}
                        </span>
                      </td>
                      <td className="mono whitespace-nowrap text-right text-[0.7rem] text-muted">
                        {formatMs(log.response_time_ms)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination
              page={page}
              pageSize={PAGE_SIZE}
              total={logs.data.total_logs}
              onPageChange={setPage}
            />
          </>
        ) : (
          <EmptyState
            title={hasFilters ? "No logs match these filters" : "No logs yet"}
            description={
              hasFilters
                ? "Try a different level, service or search term."
                : "Start the generator or POST to /logs to populate the stream."
            }
            icon={ScrollText}
          />
        )}
      </Panel>
    </div>
  );
}
