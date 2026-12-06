import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { HealthBadge, LevelBadge, SeverityBadge } from "./ui";

describe("badge components", () => {
  it("renders the log level text", () => {
    render(<LevelBadge level="ERROR" />);
    expect(screen.getByText("ERROR")).toBeInTheDocument();
  });

  it("renders severity", () => {
    render(<SeverityBadge severity="critical" />);
    expect(screen.getByText("critical")).toBeInTheDocument();
  });

  it("maps health values to readable labels", () => {
    render(<HealthBadge health="degraded" />);
    expect(screen.getByText("Degraded")).toBeInTheDocument();
  });
});
