import {cleanup, fireEvent, render, screen} from "@testing-library/react";
import {afterEach, beforeEach, describe, expect, it, vi} from "vitest";
import {api} from "../api/client";
import {AgentCollaborationPanel} from "../components/Common/AgentCollaborationPanel";
vi.mock("../api/client", () => ({api:{actualAgentOutcomeReview:vi.fn()}}));
describe("Recorded agent outcome review", () => {
  beforeEach(() => vi.resetAllMocks());
  afterEach(() => cleanup());
  it("shows actual recorded counts without claiming policy changes", async () => {
    vi.mocked(api.actualAgentOutcomeReview).mockResolvedValue({success:true,policy_changed:false,total:2,recent:[],recommendations:[{agent:"planner_agent",sample_count:2,acceptance_rate:0.5,recommendation:"review_nonaccepted_outcomes"}]});
    render(<AgentCollaborationPanel />);
    fireEvent.click(screen.getByRole("button",{name:"Review recorded agent outcomes"}));
    expect(await screen.findByText(/2 attempts · 50% accepted/)).toBeTruthy();
    expect(screen.getByText("No allocation policy changed.")).toBeTruthy();
  });
  it("reports unavailable evidence instead of invented metrics", async () => {
    vi.mocked(api.actualAgentOutcomeReview).mockRejectedValue(new Error("Evidence unavailable"));
    render(<AgentCollaborationPanel />);
    fireEvent.click(screen.getByRole("button",{name:"Review recorded agent outcomes"}));
    expect((await screen.findByRole("alert")).textContent).toContain("Evidence unavailable");
  });
});
