import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { ResourceOptimizationPanel } from "../components/Common/ResourceOptimizationPanel";
vi.mock("../api/client", () => ({api: {resourceRuntime: vi.fn()}}));
describe("ResourceOptimizationPanel", () => {
  beforeEach(() => vi.resetAllMocks());
  afterEach(() => cleanup());
  it("reports measured headroom and actual gate events", async () => {
    vi.mocked(api.resourceRuntime).mockResolvedValue({resource_pressure: "constrained", memory: {available: true, available_gib: 1.25}, local_inference: {sample_count: 3, active: 0, max_concurrent: 1, outcome_counts: {completed: 1, failed: 0, deferred: 2}, occupied_slot_deferrals: 1, median_completed_ms: 10}});
    render(<ResourceOptimizationPanel />);
    fireEvent.click(screen.getByRole("button", {name: "Check optimization metrics"}));
    expect((await screen.findByRole("status")).textContent).toContain("1.25 GiB available");
    expect(screen.getByText(/2 deferred/)).toBeTruthy();
    expect(screen.getByText(/Occupied-slot deferrals: 1/)).toBeTruthy();
  });
  it("does not invent measurements", async () => {
    vi.mocked(api.resourceRuntime).mockResolvedValue({});
    render(<ResourceOptimizationPanel />);
    fireEvent.click(screen.getByRole("button", {name: "Check optimization metrics"}));
    expect((await screen.findByRole("alert")).textContent).toContain("not confirmed");
    expect(screen.queryByRole("status")).toBeNull();
  });
});

it("keeps only confirmed manual memory samples and allows clearing them", async () => {
  const data = {resource_pressure:"normal",memory:{available:true,available_gib:2},local_inference:{sample_count:0}};
  vi.mocked(api.resourceRuntime).mockResolvedValueOnce(data).mockResolvedValueOnce({...data,memory:{available:true,available_gib:1.5}});
  render(<ResourceOptimizationPanel/>);
  fireEvent.click(screen.getByRole("button",{name:"Check optimization metrics"}));
  await screen.findByLabelText("Available memory sample 1");
  fireEvent.click(screen.getByRole("button",{name:"Check optimization metrics"}));
  expect((await screen.findByLabelText("Available memory sample 2")).getAttribute("value")).toBe("1.5");
  fireEvent.click(screen.getByRole("button",{name:"Clear memory sample history"}));
  expect(screen.queryByLabelText("Available memory sample 1")).toBeNull();
  cleanup();
});
