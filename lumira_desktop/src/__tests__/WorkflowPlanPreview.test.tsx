import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { WorkflowPlanPreview } from "../components/Common/WorkflowPlanPreview";

vi.mock("../api/client", () => ({ api: { previewWorkflowPlan: vi.fn() } }));

describe("WorkflowPlanPreview", () => {
  beforeEach(() => vi.resetAllMocks());
  afterEach(() => cleanup());

  it("previews a reordered plan without executing anything", async () => {
    vi.mocked(api.previewWorkflowPlan).mockResolvedValue({
      success: true, mode: "preview_only", steps: ["validate", "builder", "execute", "code", "save_project"],
      dependency_ready: true, missing_prerequisites: {},
    });
    render(<WorkflowPlanPreview />);
    fireEvent.click(screen.getByRole("button", { name: "Move code up" }));
    fireEvent.click(screen.getByRole("button", { name: "Preview optimized plan" }));
    expect(api.previewWorkflowPlan).toHaveBeenCalledWith(["validate", "builder", "code", "execute", "save_project"]);
    expect((await screen.findByRole("status")).textContent).toContain("No missing prerequisites");
    expect(screen.getByText("No stages have been run.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Remove execute" }));
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("displays missing prerequisites without claiming readiness", async () => {
    vi.mocked(api.previewWorkflowPlan).mockResolvedValue({
      success: true, mode: "preview_only", steps: ["validate", "builder", "code", "save_project"],
      dependency_ready: false, missing_prerequisites: { code: ["execute"] },
    });
    render(<WorkflowPlanPreview />);
    fireEvent.click(screen.getByRole("button", { name: "Remove execute" }));
    fireEvent.click(screen.getByRole("button", { name: "Preview optimized plan" }));
    expect((await screen.findByRole("status")).textContent).toContain("Missing prerequisites");
  });

  it("does not represent a failed response as a successful preview", async () => {
    vi.mocked(api.previewWorkflowPlan).mockResolvedValue({ success: false, code: "invalid_plan" });
    render(<WorkflowPlanPreview />);
    fireEvent.click(screen.getByRole("button", { name: "Preview optimized plan" }));
    expect((await screen.findByRole("alert")).textContent).toContain("not confirmed");
    expect(screen.queryByRole("status")).toBeNull();
  });
});
