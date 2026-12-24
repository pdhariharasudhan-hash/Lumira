import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { LearningRegistryPanel } from "../components/Common/LearningRegistryPanel";

vi.mock("../api/client", () => ({
  api: { learningRegistry: vi.fn(), registerLearningSkill: vi.fn(), registerKnowledgeUpdate: vi.fn() },
}));

const empty = { success: true, skills: [], knowledge_updates: [], totals: { skills: 0, knowledge_updates: 0 } };

describe("LearningRegistryPanel", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(api.learningRegistry).mockResolvedValue(empty);
  });
  afterEach(() => cleanup());

  function fill() {
    fireEvent.change(screen.getByLabelText("Proposal name or topic"), { target: { value: "Planning" } });
    fireEvent.change(screen.getByLabelText("Proposal evidence or observation"), { target: { value: "Observed workflow" } });
  }

  it("stores a proposal without activating or approving it", async () => {
    vi.mocked(api.registerLearningSkill).mockResolvedValue({ success: true });
    render(<LearningRegistryPanel />);
    fill();
    fireEvent.change(screen.getByLabelText("Verified experience IDs"), { target: { value: "exp-1, exp-1, exp-2" } });
    fireEvent.click(screen.getByRole("button", { name: "Save learning proposal" }));
    expect(await screen.findByRole("status")).toBeTruthy();
    expect(api.registerLearningSkill).toHaveBeenCalledWith({
      name: "Planning", evidence: ["Observed workflow"], approved: false, source_experience_ids: ["exp-1", "exp-2"],
    });
    await waitFor(() => expect(api.learningRegistry).toHaveBeenCalledTimes(2));
  });

  it("distinguishes verified references from factual verification and stale evidence", async () => {
    vi.mocked(api.learningRegistry).mockResolvedValue({
      success: true,
      skills: [
        { skill_id: "one", name: "Planning", evidence_status: "verified_memory_sources", approved: true },
        { skill_id: "two", name: "Stale", evidence_status: "source_changed_or_unavailable", approved: false },
      ],
      knowledge_updates: [{ update_id: "three", topic: "Claim", evidence_status: "unverified_claim", approved: false }],
      totals: { skills: 2, knowledge_updates: 1 },
    });
    render(<LearningRegistryPanel />);
    expect(await screen.findByText("Verified memory references (not independent factual verification)")).toBeTruthy();
    expect(screen.getByText("Source changed or unavailable")).toBeTruthy();
    expect(screen.getByText("Unverified claim")).toBeTruthy();
  });

  it("preserves the form and displays server rejection", async () => {
    vi.mocked(api.registerLearningSkill).mockRejectedValue(new Error("Invalid experience source"));
    render(<LearningRegistryPanel />);
    fill();
    fireEvent.click(screen.getByRole("button", { name: "Save learning proposal" }));
    expect((await screen.findByRole("alert")).textContent).toContain("Invalid experience source");
    expect((screen.getByLabelText("Proposal name or topic") as HTMLInputElement).value).toBe("Planning");
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("submits knowledge proposals to their separate endpoint", async () => {
    vi.mocked(api.registerKnowledgeUpdate).mockResolvedValue({ success: true });
    render(<LearningRegistryPanel />);
    fireEvent.change(screen.getByLabelText("Proposal type"), { target: { value: "knowledge" } });
    fill();
    fireEvent.change(screen.getByLabelText("Knowledge source"), { target: { value: "User note" } });
    fireEvent.click(screen.getByRole("button", { name: "Save learning proposal" }));
    await screen.findByRole("status");
    expect(api.registerKnowledgeUpdate).toHaveBeenCalledWith({
      topic: "Planning", observation: "Observed workflow", source: "User note", approved: false, source_experience_ids: [],
    });
  });
});
