import {cleanup, fireEvent, render, screen} from "@testing-library/react";
import {afterEach, beforeEach, describe, expect, it, vi} from "vitest";
import {api} from "../api/client";
import {PermissionSafetyPanel} from "../components/Common/PermissionSafetyPanel";
vi.mock("../api/client", () => ({api:{autonomyPermissions:vi.fn(),revokeAutonomyPermissions:vi.fn()}}));
describe("PermissionSafetyPanel", () => {
  beforeEach(() => vi.resetAllMocks());
  afterEach(() => cleanup());
  it("requires confirmation and displays verified disabled state", async () => {
    vi.mocked(api.revokeAutonomyPermissions).mockResolvedValue({success:true});
    vi.mocked(api.autonomyPermissions).mockResolvedValue({success:true,permissions:{"agent.dispatch":{enabled:false},"workflow.run":{enabled:false},"code.execute":{enabled:false}}});
    render(<PermissionSafetyPanel />);
    const button = screen.getByRole("button",{name:"Revoke all autonomous permissions"}) as HTMLButtonElement;
    expect(button.disabled).toBe(true);
    fireEvent.click(screen.getByRole("checkbox",{name:"Confirm revoke all autonomous permissions"}));
    fireEvent.click(button);
    expect((await screen.findByRole("status")).textContent).toContain("does not stop already running work");
    expect(screen.getByText("code.execute: Disabled")).toBeTruthy();
  });
  it("does not claim revocation on error", async () => {
    vi.mocked(api.revokeAutonomyPermissions).mockRejectedValue(new Error("Revocation unavailable"));
    render(<PermissionSafetyPanel />);
    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(screen.getByRole("button",{name:"Revoke all autonomous permissions"}));
    expect((await screen.findByRole("alert")).textContent).toContain("unavailable");
    expect(screen.queryByRole("status")).toBeNull();
  });
});
