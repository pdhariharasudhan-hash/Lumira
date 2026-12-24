import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { AutonomousDevelopmentPanel } from "../components/Common/AutonomousDevelopmentPanel";

vi.mock("../api/client", () => ({
  api: {
    developmentStatus: vi.fn(),
    developmentAudit: vi.fn(),
    developmentPlan: vi.fn(),
    developmentExecuteNext: vi.fn(),
  },
}));

describe("AutonomousDevelopmentPanel", () => {
  beforeEach(() => vi.resetAllMocks());
  afterEach(() => { cleanup(); vi.restoreAllMocks(); });

  it("shows the host Sandbox blocker and never offers code execution", async () => {
    vi.mocked(api.developmentStatus).mockResolvedValue({
      success: true,
      execution_available: false,
      execution_blockers: ["windows_sandbox_host_memory_low", "autonomous_code_execute_permission_not_granted"],
      sandbox: {available: false, provider: "windows_sandbox", reason: "windows_sandbox_host_memory_low"},
      resources: {resource_pressure: "critical", memory: {available_gib: 0.9, total_gib: 7.7}},
      active_program: {
        program_id: "program-1",
        goal: "Repair Lumira",
        task_count: 1,
        task_counts: {planned: 1},
        tasks: [{task_id: "task-1", objective: "Connect development route", status: "planned", priority: 90, dependencies: []}],
      },
      next_ready_task: {task_id: "task-1", objective: "Connect development route"},
    });
    render(<AutonomousDevelopmentPanel />);

    expect(await screen.findByText(/windows_sandbox_host_memory_low/)).toBeTruthy();
    expect(screen.getByText((_, element) => element?.textContent === "RAM: 0.90 GiB free / 7.7 GiB")).toBeTruthy();
    expect(screen.queryByRole("button", {name: "Execute next task"})).toBeNull();
    expect(api.developmentExecuteNext).not.toHaveBeenCalled();
  });

  it("runs a read-only audit and refreshes status without executing code", async () => {
    vi.mocked(api.developmentStatus).mockResolvedValue({
      success: true,
      execution_available: false,
      execution_blockers: ["windows_sandbox_host_memory_low"],
      sandbox: {available: false, reason: "windows_sandbox_host_memory_low"},
      resources: {resource_pressure: "critical", memory: {available_gib: 1.0, total_gib: 7.7}},
      active_program: null,
      next_ready_task: null,
    });
    vi.mocked(api.developmentAudit).mockResolvedValue({
      success: true,
      changes_applied: false,
      commands_executed: 0,
      audit: {
        file_count: 42,
        findings: [{path: "app/routes/development.py", objective: "Verify development route integration"}],
        completion_ready: false,
        completion_blockers: ["OS Sandbox unavailable"],
      },
    });
    render(<AutonomousDevelopmentPanel />);

    const auditButton = await screen.findByRole("button", {name: "Audit repository"}) as HTMLButtonElement;
    await waitFor(() => expect(auditButton.disabled).toBe(false));
    fireEvent.click(auditButton);
    expect(await screen.findByText((_, element) => element?.textContent === "42 files inspected")).toBeTruthy();
    expect(screen.getByText("Verify development route integration")).toBeTruthy();
    expect(api.developmentAudit).toHaveBeenCalledWith({
      goal: "Audit Lumira and identify the next highest-priority verified improvement.",
      confirmed: true,
    });
    expect(api.developmentExecuteNext).not.toHaveBeenCalled();
  });

  it("saves a bounded plan after confirmation and displays the persisted queue", async () => {
    vi.spyOn(window, "confirm").mockReturnValue(true);
    vi.mocked(api.developmentStatus)
      .mockResolvedValueOnce({
        success: true,
        execution_available: false,
        execution_blockers: ["windows_sandbox_host_memory_low"],
        sandbox: {available: false, reason: "windows_sandbox_host_memory_low"},
        resources: {resource_pressure: "critical", memory: {available_gib: 1.0, total_gib: 7.7}},
        active_program: null,
        next_ready_task: null,
      })
      .mockResolvedValueOnce({
        success: true,
        execution_available: false,
        execution_blockers: ["windows_sandbox_host_memory_low"],
        sandbox: {available: false, reason: "windows_sandbox_host_memory_low"},
        resources: {resource_pressure: "critical", memory: {available_gib: 1.0, total_gib: 7.7}},
        active_program: {
          program_id: "program-2",
          goal: "Create a development panel",
          task_count: 1,
          task_counts: {planned: 1, completed: 0},
          tasks: [{task_id: "task-2", objective: "Add Operations panel", status: "planned", priority: 90, dependencies: []}],
        },
        next_ready_task: {task_id: "task-2", objective: "Add Operations panel"},
      });
    vi.mocked(api.developmentPlan).mockResolvedValue({
      success: true,
      execution_started: false,
      program: {program_id: "program-2", task_count: 1},
    });
    render(<AutonomousDevelopmentPanel />);

    fireEvent.change(screen.getByLabelText("Development objective"), {
      target: {value: "Create a development panel"},
    });
    const planButton = await screen.findByRole("button", {name: "Create development plan"}) as HTMLButtonElement;
    await waitFor(() => expect(planButton.disabled).toBe(false));
    fireEvent.click(planButton);

    expect(await screen.findByText("Add Operations panel")).toBeTruthy();
    expect(api.developmentPlan).toHaveBeenCalledWith({
      goal: "Create a development panel",
      confirmed: true,
    });
    expect(api.developmentExecuteNext).not.toHaveBeenCalled();
  });
});
