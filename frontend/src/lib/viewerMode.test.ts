import { describe, expect, it } from "vitest";

import {
  PUBLIC_VIEWER_HOSTNAME,
  isPublicViewerHost,
  isPublicViewerMode,
} from "./viewerMode";

describe("public viewer mode detection", () => {
  it("matches the public PulseLog hostname", () => {
    expect(PUBLIC_VIEWER_HOSTNAME).toBe("pulselog.duckdns.org");
    expect(isPublicViewerHost("pulselog.duckdns.org")).toBe(true);
  });

  it("is case-insensitive and tolerates surrounding whitespace", () => {
    expect(isPublicViewerHost("  PulseLog.DuckDNS.org  ")).toBe(true);
  });

  it("keeps local admin and development hosts in private mode", () => {
    expect(isPublicViewerHost("localhost")).toBe(false);
    expect(isPublicViewerHost("127.0.0.1")).toBe(false);
    expect(isPublicViewerHost("")).toBe(false);
    expect(isPublicViewerHost("pulselog.duckdns.org.evil.example")).toBe(false);
  });

  it("derives viewer mode from the current location", () => {
    expect(isPublicViewerMode({ hostname: "pulselog.duckdns.org" })).toBe(true);
    expect(isPublicViewerMode({ hostname: "localhost" })).toBe(false);
  });
});
