import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { ResearchAnalyticsPanel } from "../components/Common/ResearchAnalyticsPanel";

vi.mock("../api/client", () => ({ api: { researchAnalytics: vi.fn() } }));
describe("ResearchAnalyticsPanel", () => {
  beforeEach(() => vi.resetAllMocks());
  afterEach(() => cleanup());
  it("displays local monthly counts and explicit truncation", async () => {
    vi.mocked(api.researchAnalytics).mockResolvedValue({ success: true, trends: { total_records: 1, matching_records: 2, truncated: true, periods: [{ period: "2026-01", record_count: 1, top_tags: [{ tag: "energy", count: 1 }] }] } });
    render(<ResearchAnalyticsPanel />);
    fireEvent.change(screen.getByLabelText("Research tag filter"), { target: { value: "energy" } });
    fireEvent.click(screen.getByRole("button", { name: "Analyze saved research" }));
    expect((await screen.findByRole("status")).textContent).toContain("1 of 2");
    expect(screen.getByText("2026-01: 1 records")).toBeTruthy();
    expect(screen.getByText("Only the latest matching records are included.")).toBeTruthy();
    expect(api.researchAnalytics).toHaveBeenCalledWith("trends", { limit: 50, tag: "energy" });
  });
  it("explores actual graph edges", async () => {
    vi.mocked(api.researchAnalytics).mockResolvedValue({ success: true, graph: { total_records: 1, matching_records: 1, nodes: [{id: "r1", type: "research", title: "Solar"}, {id: "tag:energy", type: "tag", label: "energy"}], edges: [{from: "r1", to: "tag:energy", relation: "tagged_with"}] } });
    render(<ResearchAnalyticsPanel />);
    fireEvent.change(screen.getByLabelText("Analysis"), { target: { value: "graph" } });
    fireEvent.click(screen.getByRole("button", { name: "Analyze saved research" }));
    fireEvent.change(await screen.findByLabelText("Explore node"), { target: { value: "r1" } });
    expect(screen.getByText("Solar — tagged with — energy")).toBeTruthy();
  });
  it("reports a failed analysis without a result", async () => {
    vi.mocked(api.researchAnalytics).mockRejectedValue(new Error("Research library unavailable"));
    render(<ResearchAnalyticsPanel />);
    fireEvent.click(screen.getByRole("button", { name: "Analyze saved research" }));
    expect((await screen.findByRole("alert")).textContent).toContain("unavailable");
    expect(screen.queryByRole("status")).toBeNull();
  });
});
