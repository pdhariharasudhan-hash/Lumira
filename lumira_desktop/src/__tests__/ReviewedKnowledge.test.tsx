import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { LearningRegistryPanel } from "../components/Common/LearningRegistryPanel";
vi.mock("../api/client", () => ({api: {learningRegistry: vi.fn(), reviewKnowledge: vi.fn(), searchReviewedKnowledge: vi.fn()}}));
describe("Reviewed knowledge", () => {
  beforeEach(() => vi.resetAllMocks());
  afterEach(() => cleanup());
  it("requires explicit review and retrieves eligible observations", async () => {
    const item = {update_id: "k1", topic: "Study planning", observation: "Use shorter notes", source: "Verified experience", approved: false, evidence_status: "verified_memory_sources"};
    vi.mocked(api.learningRegistry).mockResolvedValueOnce({success: true, skills: [], knowledge_updates: [item], totals: {skills: 0, knowledge_updates: 1}}).mockResolvedValue({success: true, skills: [], knowledge_updates: [{...item, approved: true}], totals: {skills: 0, knowledge_updates: 1}});
    vi.mocked(api.reviewKnowledge).mockResolvedValue({success: true});
    vi.mocked(api.searchReviewedKnowledge).mockResolvedValue({success: true, items: [{...item, approved: true}]});
    render(<LearningRegistryPanel />);
    fireEvent.click(await screen.findByRole("button", {name: "Approve for retrieval: Study planning"}));
    expect(await screen.findByRole("button", {name: "Withdraw approval: Study planning"})).toBeTruthy();
    expect(api.reviewKnowledge).toHaveBeenCalledWith("k1", true);
    fireEvent.change(screen.getByLabelText("Reviewed knowledge query"), {target: {value: "study"}});
    fireEvent.click(screen.getByRole("button", {name: "Search reviewed knowledge"}));
    expect(await screen.findByText("Source: Verified experience")).toBeTruthy();
    expect(api.searchReviewedKnowledge).toHaveBeenCalledWith("study");
  });
  it("blocks approval for unverified claims", async () => {
    vi.mocked(api.learningRegistry).mockResolvedValue({success: true, skills: [], knowledge_updates: [{update_id: "k2", topic: "Claim", approved: false, evidence_status: "unverified_claim"}], totals: {skills: 0, knowledge_updates: 1}});
    render(<LearningRegistryPanel />);
    expect((await screen.findByRole("button", {name: "Approve for retrieval: Claim"}) as HTMLButtonElement).disabled).toBe(true);
  });
});
