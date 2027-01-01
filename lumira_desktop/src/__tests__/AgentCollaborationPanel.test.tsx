import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { AgentCollaborationPanel } from "../components/Common/AgentCollaborationPanel";

vi.mock("../api/client", () => ({
  api: { collaborateAgents: vi.fn(), evaluateAgentOutcomes: vi.fn(), optimizeAgentOutcomes: vi.fn() },
}));

describe("AgentCollaborationPanel", () => {
  beforeEach(() => vi.resetAllMocks());
  afterEach(() => cleanup());

  function fill(task = "Create a bounded plan") {
    fireEvent.change(screen.getByLabelText("Collaboration task 1"), { target: { value: task } });
  }

  it("submits explicit ordered tasks and preserves a partial failure", async () => {
    const results = [{ agent: "planner_agent", result: { success: false, state: "failed" } }];
    vi.mocked(api.collaborateAgents).mockResolvedValue({ success: false, remaining_tasks: 1, results });
    render(<AgentCollaborationPanel />);
    fill();
    fireEvent.click(screen.getByRole("button", { name: "Add collaboration task" }));
    fireEvent.change(screen.getByLabelText("Collaboration task 2"), { target: { value: "Review evidence" } });
    fireEvent.click(screen.getByRole("button", { name: "Run collaboration" }));
    expect((await screen.findByRole("status")).textContent).toContain("without complete success");
    expect(screen.getByText("1 tasks not run.")).toBeTruthy();
    expect(api.collaborateAgents).toHaveBeenCalledWith([
      { agent: "planner_agent", task: "Create a bounded plan" },
      { agent: "research_agent", task: "Review evidence" },
    ]);
    expect(api.evaluateAgentOutcomes).not.toHaveBeenCalled();
  });

  it("runs advisory review only after explicit action", async () => {
    const results = [{ agent: "planner_agent", result: { success: true } }];
    vi.mocked(api.collaborateAgents).mockResolvedValue({ success: true, remaining_tasks: 0, results });
    vi.mocked(api.evaluateAgentOutcomes).mockResolvedValue({ success: true, accepted: 1 });
    vi.mocked(api.optimizeAgentOutcomes).mockResolvedValue({ success: true, policy_changed: false });
    render(<AgentCollaborationPanel />);
    fill();
    fireEvent.click(screen.getByRole("button", { name: "Run collaboration" }));
    await screen.findByRole("status");
    fireEvent.click(screen.getByRole("button", { name: "Review agent outcomes" }));
    expect(await screen.findByText("Advisory outcome review")).toBeTruthy();
    expect(api.evaluateAgentOutcomes).toHaveBeenCalledWith(results);
    expect(api.optimizeAgentOutcomes).toHaveBeenCalledWith(results);
  });

  it("preserves draft on rejection and never reports success", async () => {
    vi.mocked(api.collaborateAgents).mockRejectedValue(new Error("brain_validation_failed"));
    render(<AgentCollaborationPanel />);
    fill();
    fireEvent.click(screen.getByRole("button", { name: "Run collaboration" }));
    expect((await screen.findByRole("alert")).textContent).toContain("brain_validation_failed");
    expect((screen.getByLabelText("Collaboration task 1") as HTMLTextAreaElement).value).toBe("Create a bounded plan");
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("caps batches at three and rejects duplicates", async () => {
    render(<AgentCollaborationPanel />);
    fill("Same");
    fireEvent.click(screen.getByRole("button", { name: "Add collaboration task" }));
    fireEvent.change(screen.getByLabelText("Collaboration agent 2"), { target: { value: "planner_agent" } });
    fireEvent.change(screen.getByLabelText("Collaboration task 2"), { target: { value: "Same" } });
    fireEvent.click(screen.getByRole("button", { name: "Run collaboration" }));
    expect((await screen.findByRole("alert")).textContent).toContain("Duplicate");
    expect(api.collaborateAgents).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Add collaboration task" }));
    expect((screen.getByRole("button", { name: "Add collaboration task" }) as HTMLButtonElement).disabled).toBe(true);
  });
});
