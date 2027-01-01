import {cleanup, fireEvent, render, screen} from "@testing-library/react";
import {afterEach, beforeEach, describe, expect, it, vi} from "vitest";
import {api} from "../api/client";
import {AgentRuntimeReviewPanel} from "../components/Common/AgentRuntimeReviewPanel";
vi.mock("../api/client", () => ({api: {actualAgentOutcomeReview: vi.fn()}}));
describe("AgentRuntimeReviewPanel", () => {
  beforeEach(() => vi.resetAllMocks());
  afterEach(() => cleanup());
  it("shows recorded outcomes and advisory review", async () => {
    vi.mocked(api.actualAgentOutcomeReview).mockResolvedValue({success:true,policy_changed:false,total:2,recommendations:[{agent:"planner_agent",sample_count:2,acceptance_rate:.5,recommendation:"review_nonaccepted_outcomes"}],recent:[{id:"r1",agent:"planner_agent",assessment:"accepted",duration_ms:20}]});
    render(<AgentRuntimeReviewPanel />);
    fireEvent.click(screen.getByRole("button",{name:"Load recorded agent outcomes"}));
    expect(await screen.findByText("2 recorded attempts. Policy unchanged.")).toBeTruthy();
    expect(screen.getByText("2 samples · 50% runtime accepted")).toBeTruthy();
  });
  it("reports unavailable evidence", async () => {
    vi.mocked(api.actualAgentOutcomeReview).mockRejectedValue(new Error("Evidence unavailable"));
    render(<AgentRuntimeReviewPanel />);
    fireEvent.click(screen.getByRole("button",{name:"Load recorded agent outcomes"}));
    expect((await screen.findByRole("alert")).textContent).toContain("unavailable");
    expect(screen.queryByRole("status")).toBeNull();
  });
});
