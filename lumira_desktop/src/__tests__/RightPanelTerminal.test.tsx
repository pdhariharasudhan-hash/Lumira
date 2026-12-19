import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import RightPanel from "../components/RightPanel/RightPanel";

const commands = { pytest: ["python", "-m", "pytest", "-q"], npm_build: ["npm", "run", "build"] };

function props(overrides: Record<string, unknown> = {}) {
  const onRun = vi.fn();
  return {
    onRun,
    values: {
      mode: "full" as const,
      width: 350,
      projects: [{ project: "demo" }],
      project: "demo",
      version: "v1",
      versions: ["v1"],
      files: [],
      selectedFile: null,
      fileContent: null,
      fileLoading: false,
      previewInput: "",
      onPreviewInput: vi.fn(),
      onPreviewRegister: vi.fn(),
      onPreviewStop: vi.fn(),
      terminalCommands: commands,
      terminalRuns: [],
      terminalBusy: false,
      terminalEnabled: false,
      terminalReason: "execution_disabled",
      onTerminalRun: onRun,
      apiPaths: [],
      runs: [],
      onToggle: vi.fn(),
      onResize: vi.fn(),
      onTabChange: vi.fn(),
      activeTab: "terminal" as const,
      onProjectChange: vi.fn(),
      onVersionChange: vi.fn(),
      onFileSelect: vi.fn(),
      ...overrides,
    },
  };
}

afterEach(cleanup);

describe("Project terminal UI safety gate", () => {
  it("keeps command buttons disabled when sandbox readiness is false", () => {
    const { values, onRun } = props();
    render(<RightPanel {...values} />);
    const pytest = screen.getByRole("button", { name: /pytest python/ });
    expect((pytest as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByRole("status").textContent).toMatch(/disabled because no OS-level sandbox is configured/);
    fireEvent.click(pytest);
    expect(onRun).not.toHaveBeenCalled();
  });

  it("allows only listed actions when sandbox is verified and a project is selected", () => {
    const { values, onRun } = props({ terminalEnabled: true, terminalReason: "ready" });
    render(<RightPanel {...values} />);
    const pytest = screen.getByRole("button", { name: /pytest python/ });
    expect((pytest as HTMLButtonElement).disabled).toBe(false);
    expect(screen.getByRole("status").textContent).toMatch(/Main Brain authorization/);
    fireEvent.click(pytest);
    expect(onRun).toHaveBeenCalledTimes(1);
    expect(onRun).toHaveBeenCalledWith("pytest");
    expect(screen.queryByRole("button", { name: /execution_enabled/ })).toBeNull();
  });

  it("blocks commands when busy or no project is selected", () => {
    const { values } = props({ terminalEnabled: true, terminalBusy: true });
    const { rerender } = render(<RightPanel {...values} />);
    expect((screen.getByRole("button", { name: /Running… python/ }) as HTMLButtonElement).disabled).toBe(true);
    rerender(<RightPanel {...values} terminalBusy={false} project={null} />);
    expect((screen.getByRole("button", { name: /pytest python/ }) as HTMLButtonElement).disabled).toBe(true);
  });
});
