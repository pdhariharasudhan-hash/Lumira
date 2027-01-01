import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { SecurityAuditPanel } from "../components/Common/SecurityAuditPanel";
vi.mock("../api/client", () => ({api: {securityAuditSummary: vi.fn(), securityPreflight: vi.fn()}}));
describe("SecurityAuditPanel", () => {
  beforeEach(() => vi.resetAllMocks());
  afterEach(() => cleanup());
  it("displays verified local audit metadata", async () => {
    vi.mocked(api.securityAuditSummary).mockResolvedValue({success: true, integrity_valid: true, event_count: 1, events: [{sequence: 1, timestamp: "2026-12-15T12:00:00Z", event_type: "review", action: "read", outcome: "allowed", actor: "api"}]});
    render(<SecurityAuditPanel />);
    fireEvent.click(screen.getByRole("button", {name: "Check audit integrity"}));
    expect((await screen.findByRole("status")).textContent).toContain("1 recorded events");
    expect(screen.getByText("review · allowed")).toBeTruthy();
  });
  it("rejects malformed audit metadata instead of rendering a success", async () => {
    vi.mocked(api.securityAuditSummary).mockResolvedValue({success:true, integrity_valid:true, event_count:1, events:[null]});
    render(<SecurityAuditPanel />);
    fireEvent.click(screen.getByRole("button", {name:"Check audit integrity"}));
    expect((await screen.findByRole("alert")).textContent).toContain("could not be confirmed");
    expect(screen.queryByRole("status")).toBeNull();
  });
  it("does not claim integrity when the API fails", async () => {
    vi.mocked(api.securityAuditSummary).mockRejectedValue(new Error("Integrity check failed"));
    render(<SecurityAuditPanel />);
    fireEvent.click(screen.getByRole("button", {name: "Check audit integrity"}));
    expect((await screen.findByRole("alert")).textContent).toContain("Integrity check failed");
    expect(screen.queryByRole("status")).toBeNull();
  });
});


it("distinguishes a blocked review from execution", async () => {
  vi.mocked(api.securityPreflight).mockResolvedValue({success:true,allowed:false,findings:[{rule:"review_required"}]});
  render(<SecurityAuditPanel />);
  fireEvent.change(screen.getByLabelText("Review proposed instruction"),{target:{value:"Review a proposed action"}});
  fireEvent.click(screen.getByRole("button",{name:"Review instruction safety"}));
  expect((await screen.findByRole("status")).textContent).toContain("Nothing executed");
  expect(api.securityPreflight).toHaveBeenCalledWith("Review a proposed action");
  cleanup();
});
