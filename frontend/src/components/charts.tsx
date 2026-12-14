import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { LogLevel, TimeseriesBucket } from "../api/types";
import { formatMs, formatNumber, formatTime } from "../lib/format";

const axisStyle = { fill: "#748078", fontSize: 10 };
const gridStroke = "#e5e8e1";
const tooltipStyle = {
  background: "#ffffff",
  border: "1px solid #e5e8e1",
  borderRadius: "8px",
  fontSize: "11px",
  color: "#293a35",
  boxShadow: "0 8px 24px -16px rgba(41, 58, 53, 0.35)",
};

export const levelColors: Record<LogLevel, string> = {
  INFO: "#527c70",
  WARNING: "#d4a45f",
  ERROR: "#c97870",
  CRITICAL: "#a9605a",
};

export function VolumeChart({ data }: { data: TimeseriesBucket[] }) {
  const chartData = data.map((bucket) => ({
    time: formatTime(bucket.timestamp),
    INFO: bucket.levels.INFO,
    WARNING: bucket.levels.WARNING,
    ERROR: bucket.levels.ERROR,
    CRITICAL: bucket.levels.CRITICAL,
  }));

  return (
    <div className="h-56 w-full sm:h-64">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={chartData} margin={{ top: 6, right: 8, left: -18, bottom: 0 }}>
          <defs>
            {Object.entries(levelColors).map(([level, color]) => (
              <linearGradient key={level} id={`fill-${level}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={color} stopOpacity={0.22} />
                <stop offset="100%" stopColor={color} stopOpacity={0.02} />
              </linearGradient>
            ))}
          </defs>
          <CartesianGrid stroke={gridStroke} vertical={false} />
          <XAxis dataKey="time" tick={axisStyle} tickLine={false} axisLine={false} minTickGap={28} />
          <YAxis tick={axisStyle} tickLine={false} axisLine={false} allowDecimals={false} width={44} />
          <Tooltip
            contentStyle={tooltipStyle}
            labelStyle={{ color: "#748078" }}
            itemStyle={{ color: "#293a35" }}
          />
          {(["INFO", "WARNING", "ERROR", "CRITICAL"] as LogLevel[]).map((level) => (
            <Area
              key={level}
              type="monotone"
              dataKey={level}
              stackId="1"
              stroke={levelColors[level]}
              strokeWidth={1.8}
              fill={`url(#fill-${level})`}
              isAnimationActive={false}
            />
          ))}
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

export function LatencyChart({ data }: { data: TimeseriesBucket[] }) {
  const chartData = data.map((bucket) => ({
    time: formatTime(bucket.timestamp),
    avg: bucket.avg_response_time_ms,
    p95: bucket.p95_response_time_ms,
  }));

  return (
    <div className="h-48 w-full sm:h-52">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={chartData} margin={{ top: 6, right: 8, left: -10, bottom: 0 }}>
          <CartesianGrid stroke={gridStroke} vertical={false} />
          <XAxis dataKey="time" tick={axisStyle} tickLine={false} axisLine={false} minTickGap={28} />
          <YAxis
            tick={axisStyle}
            tickLine={false}
            axisLine={false}
            width={52}
            tickFormatter={(value: number) => formatMs(value)}
          />
          <Tooltip
            contentStyle={tooltipStyle}
            labelStyle={{ color: "#748078" }}
            itemStyle={{ color: "#293a35" }}
            formatter={(value) => formatMs(Number(value))}
          />
          <Line
            type="monotone"
            dataKey="avg"
            name="Average"
            stroke="#527c70"
            strokeWidth={2}
            dot={false}
            isAnimationActive={false}
          />
          <Line
            type="monotone"
            dataKey="p95"
            name="p95"
            stroke="#8ca99a"
            strokeWidth={2}
            strokeDasharray="4 3"
            dot={false}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export function SeverityDonut({ levels }: { levels: Record<LogLevel, number> }) {
  const entries = (["INFO", "WARNING", "ERROR", "CRITICAL"] as LogLevel[])
    .map((level) => ({ name: level, value: levels[level] ?? 0, color: levelColors[level] }))
    .filter((entry) => entry.value > 0);

  const total = entries.reduce((sum, entry) => sum + entry.value, 0);

  if (total === 0) {
    return (
      <div className="flex h-40 items-center justify-center text-xs text-muted">
        No logs in this window
      </div>
    );
  }

  return (
    <div className="flex flex-col items-center gap-4 sm:flex-row">
      <div className="relative h-40 w-40 shrink-0">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={entries}
              dataKey="value"
              nameKey="name"
              innerRadius={52}
              outerRadius={72}
              paddingAngle={2}
              stroke="#ffffff"
              strokeWidth={2}
              isAnimationActive={false}
            >
              {entries.map((entry) => (
                <Cell key={entry.name} fill={entry.color} />
              ))}
            </Pie>
            <Tooltip
              contentStyle={tooltipStyle}
              itemStyle={{ color: "#293a35" }}
            />
          </PieChart>
        </ResponsiveContainer>
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-lg font-semibold text-ink">{formatNumber(total)}</span>
          <span className="text-[0.62rem] uppercase tracking-wider text-muted">logs</span>
        </div>
      </div>
      <div className="w-full min-w-0 flex-1 space-y-2 sm:w-auto">
        {entries.map((entry) => (
          <div key={entry.name} className="flex items-center justify-between gap-2 text-xs">
            <span className="flex items-center gap-2 text-muted">
              <span className="h-2 w-2 rounded-full" style={{ background: entry.color }} />
              {entry.name}
            </span>
            <span className="font-medium text-ink">
              {formatNumber(entry.value)}
              <span className="ml-1 text-[0.65rem] text-muted">
                {((entry.value / total) * 100).toFixed(0)}%
              </span>
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
