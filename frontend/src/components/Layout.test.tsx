import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { isPublicViewerMode } from "../lib/viewerMode";
import Layout from "./Layout";

vi.mock("../api/queries", () => ({
  useHealth: () => ({ isSuccess: false, isError: false, data: undefined }),
  useNotificationSettings: () => ({
    data: { enabled: true },
    isLoading: false,
    isError: false,
  }),
  useUpdateNotificationSettings: () => ({
    isPending: false,
    isError: false,
    mutate: vi.fn(),
  }),
}));

vi.mock("../lib/viewerMode", () => ({
  isPublicViewerMode: vi.fn(),
}));

const mockedViewerMode = vi.mocked(isPublicViewerMode);

function renderLayout() {
  return render(
    <MemoryRouter initialEntries={["/"]}>
      <Layout liveStatus="live">
        <p>dashboard content</p>
      </Layout>
    </MemoryRouter>,
  );
}

describe("Layout resource links", () => {
  beforeEach(() => {
    mockedViewerMode.mockReset();
  });

  it("hides the entire Resources section for public viewers", () => {
    mockedViewerMode.mockReturnValue(true);
    renderLayout();

    expect(screen.queryByText("Resources")).not.toBeInTheDocument();
    expect(screen.queryByText("API documentation")).not.toBeInTheDocument();
    expect(screen.queryByText("Dashboard home")).not.toBeInTheDocument();

    // Primary navigation and the live status indicator stay available.
    expect(screen.getByText("Monitor")).toBeInTheDocument();
    expect(screen.getByRole("status", { name: "WebSocket Live" })).toBeInTheDocument();
  });

  it("keeps the Resources section for local admin access", () => {
    mockedViewerMode.mockReturnValue(false);
    renderLayout();

    expect(screen.getByText("Resources")).toBeInTheDocument();
    expect(screen.getByText("API documentation")).toBeInTheDocument();
    expect(screen.getByText("Dashboard home")).toBeInTheDocument();
  });

  it("keeps the header page title and controls compact but readable", () => {
    mockedViewerMode.mockReturnValue(true);
    renderLayout();

    expect(screen.getByRole("heading", { name: "Overview" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Open menu" })).toBeInTheDocument();
    expect(screen.getByRole("switch", { name: "Alert notifications on" })).toBeInTheDocument();
  });
});
