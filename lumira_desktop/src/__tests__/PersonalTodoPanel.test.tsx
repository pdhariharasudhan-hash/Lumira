import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { PersonalTodoPanel } from "../components/Common/PersonalTodoPanel";
vi.mock("../api/client", () => ({api: {listTodos: vi.fn(), createTodo: vi.fn(), updateTodoProgress: vi.fn(), resolveTodoBlocker: vi.fn(), getTaskPriorityPreference: vi.fn(), setTaskPriorityPreference: vi.fn(), clearTaskPriorityPreference: vi.fn()}}));
describe("PersonalTodoPanel", () => {
  beforeEach(() => vi.resetAllMocks());
  afterEach(() => cleanup());
  it("creates a task and reloads persisted progress", async () => {
    const item = {task_id: "t1", title: "Review plan", priority: "medium", status: "pending", progress: 0};
    vi.mocked(api.createTodo).mockResolvedValue({success: true, task: item});
    vi.mocked(api.listTodos).mockResolvedValueOnce({success: true, tasks: [item]}).mockResolvedValueOnce({success: true, tasks: [{...item, status: "completed", progress: 100}]});
    vi.mocked(api.updateTodoProgress).mockResolvedValue({success: true});
    render(<PersonalTodoPanel />);
    fireEvent.change(screen.getByLabelText("Personal task title"), {target: {value: "Review plan"}});
    fireEvent.click(screen.getByRole("button", {name: "Add personal task"}));
    fireEvent.change(await screen.findByLabelText("Progress for Review plan"), {target: {value: "100"}});
    fireEvent.click(screen.getByRole("button", {name: "Save progress for Review plan"}));
    expect(await screen.findByText("completed · medium priority · 100%")).toBeTruthy();
    expect(api.updateTodoProgress).toHaveBeenCalledWith("t1", 100);
  });
  it("requires explicit blocker resolution", async () => {
    const item = {task_id: "t1", title: "Review plan", priority: "high", status: "blocked", progress: 20, blocker: "Await review"};
    vi.mocked(api.listTodos).mockResolvedValueOnce({success: true, tasks: [item]}).mockResolvedValueOnce({success: true, tasks: [{...item, blocker: null, status: "in_progress"}]});
    vi.mocked(api.resolveTodoBlocker).mockResolvedValue({success: true});
    render(<PersonalTodoPanel />);
    fireEvent.click(screen.getByRole("button", {name: "Load personal tasks"}));
    fireEvent.change(await screen.findByLabelText("Progress for Review plan"), {target: {value: "100"}});
    expect((screen.getByRole("button", {name: "Save progress for Review plan"}) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole("button", {name: "Resolve blocker for Review plan"}));
    expect(await screen.findByText("in_progress · high priority · 20%")).toBeTruthy();
    expect(api.resolveTodoBlocker).toHaveBeenCalledWith("t1");
  });
  it("reports an unavailable task store without an empty success", async () => {
    vi.mocked(api.listTodos).mockRejectedValue(new Error("Task store unavailable"));
    render(<PersonalTodoPanel />);
    fireEvent.click(screen.getByRole("button", {name: "Load personal tasks"}));
    expect((await screen.findByRole("alert")).textContent).toContain("unavailable");
    expect(screen.queryByText("No matching personal tasks.")).toBeNull();
  });
});

it("remembers a user-confirmed default and allows per-task override", async () => {
  vi.mocked(api.setTaskPriorityPreference).mockResolvedValue({success: true});
  vi.mocked(api.getTaskPriorityPreference).mockResolvedValueOnce({success: true, priority: "high"}).mockResolvedValueOnce({success: true, priority: "medium"});
  vi.mocked(api.clearTaskPriorityPreference).mockResolvedValue({success: true});
  vi.mocked(api.createTodo).mockResolvedValue({success: true});
  vi.mocked(api.listTodos).mockResolvedValue({success: true, tasks: []});
  render(<PersonalTodoPanel />);
  fireEvent.change(screen.getByLabelText("Preferred task priority"), {target: {value: "high"}});
  fireEvent.click(screen.getByRole("button", {name: "Save default priority"}));
  expect(await screen.findByText("Current default: high")).toBeTruthy();
  expect(api.setTaskPriorityPreference).toHaveBeenCalledWith("high");
  fireEvent.change(screen.getByLabelText("Personal task title"), {target: {value: "Use default"}});
  fireEvent.click(screen.getByRole("button", {name: "Add personal task"}));
  expect(await screen.findByText("Task saved.")).toBeTruthy();
  expect(api.createTodo).toHaveBeenCalledWith({title: "Use default"});
  fireEvent.change(screen.getByLabelText("Task priority", {exact: true}), {target: {value: "low"}});
  fireEvent.change(screen.getByLabelText("Personal task title"), {target: {value: "Override"}});
  fireEvent.click(screen.getByRole("button", {name: "Add personal task"}));
  expect(await screen.findByText("Task saved.")).toBeTruthy();
  expect(api.createTodo).toHaveBeenCalledWith({title: "Override", priority: "low"});
  fireEvent.click(screen.getByRole("button", {name: "Reset default priority"}));
  expect(await screen.findByText("Current default: medium")).toBeTruthy();
  cleanup();
});
