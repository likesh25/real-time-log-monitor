import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { HealthBadge, LevelBadge, LiveBadge, NotificationToggle, SeverityBadge } from "./ui";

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

  it("renders and toggles the alert notification switch", () => {
    const onToggle = vi.fn();
    const { rerender } = render(
      <NotificationToggle enabled onToggle={onToggle} />,
    );

    const switchOn = screen.getByRole("switch", {
      name: "Alert notifications on",
    });
    expect(switchOn).toHaveAttribute("aria-checked", "true");
    expect(screen.getByText("Alerts ON")).toBeInTheDocument();

    fireEvent.click(switchOn);
    expect(onToggle).toHaveBeenCalledWith(false);

    rerender(<NotificationToggle enabled={false} onToggle={onToggle} />);
    expect(screen.getByText("Alerts OFF")).toBeInTheDocument();
    expect(
      screen.getByRole("switch", { name: "Alert notifications off" }),
    ).toHaveAttribute("aria-checked", "false");
  });

  it("exposes the WebSocket status for compact mobile headers", () => {
    render(<LiveBadge status="live" />);

    const status = screen.getByRole("status", { name: "WebSocket Live" });
    expect(status).toHaveTextContent("Live");
    expect(status).toHaveTextContent("WS");
  });
});
