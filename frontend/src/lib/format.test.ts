import { describe, expect, it } from "vitest";

import {
  formatDateTime,
  formatIstTime,
  formatMs,
  formatNumber,
  formatPercent,
  formatUptime,
  windowLabel,
} from "./format";

describe("format helpers", () => {
  it("formats numbers with grouping", () => {
    expect(formatNumber(1234.6)).toBe("1,235");
    expect(formatNumber(0)).toBe("0");
  });

  it("formats percentages", () => {
    expect(formatPercent(0.456)).toBe("45.6%");
    expect(formatPercent(0.3, 0)).toBe("30%");
  });

  it("formats milliseconds and seconds", () => {
    expect(formatMs(42)).toBe("42ms");
    expect(formatMs(1500)).toBe("1.50s");
  });

  it("formats uptime across ranges", () => {
    expect(formatUptime(30)).toBe("30s");
    expect(formatUptime(90)).toBe("1m");
    expect(formatUptime(3661)).toBe("1h 1m");
    expect(formatUptime(90061)).toBe("1d 1h");
  });

  it("formats window labels", () => {
    expect(windowLabel(300)).toBe("5m");
    expect(windowLabel(3600)).toBe("1h");
    expect(windowLabel(86400)).toBe("1d");
  });

  it("handles invalid datetimes gracefully", () => {
    expect(formatDateTime(null)).toBe("—");
    expect(formatDateTime("not-a-date")).toBe("—");
    expect(formatDateTime("2026-01-01T00:00:00Z")).not.toBe("—");
  });

  it("formats UTC instants in Asia/Kolkata as IST", () => {
    expect(formatIstTime(new Date("2026-01-01T00:00:00Z"))).toBe("05:30:00");
    expect(formatIstTime(new Date("2026-01-01T18:30:00Z"))).toBe("00:00:00");
    expect(formatIstTime(new Date("not-a-date"))).toBe("—");
  });
});
