import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { AgentMailboxPanel } from "../components/Common/AgentMailboxPanel";

vi.mock("../api/client", () => ({ api: { storeAgentMessages: vi.fn(), agentInbox: vi.fn(), acknowledgeAgentMessage: vi.fn() } }));
beforeEach(() => vi.resetAllMocks());
afterEach(cleanup);

it("stores explicit messages without claiming execution", async () => {
  vi.mocked(api.storeAgentMessages).mockResolvedValue({ success: true, delivery_status: "stored_in_recipient_inbox", executed: false });
  render(<AgentMailboxPanel />);
  fireEvent.change(screen.getByLabelText("Mailbox message"), { target: { value: "Review notes" } });
  fireEvent.click(screen.getByRole("button", { name: "Store message" }));
  expect((await screen.findByRole("status")).textContent).toContain("No agent was executed");
  expect(api.storeAgentMessages).toHaveBeenCalledWith([{ sender: "planner_agent", recipient: "research_agent", content: "Review notes" }]);
});

it("loads and acknowledges the selected recipient's message", async () => {
  const message = { id: "one", sender: "planner_agent", content: "Review notes", acknowledged_at: null };
  const response = { success: true, executed: false, recipient: "research_agent", total: 1 };
  vi.mocked(api.agentInbox).mockResolvedValueOnce({ ...response, messages: [message] }).mockResolvedValueOnce({ ...response, messages: [{ ...message, acknowledged_at: "now" }] });
  vi.mocked(api.acknowledgeAgentMessage).mockResolvedValue({ success: true, executed: false });
  render(<AgentMailboxPanel />);
  fireEvent.click(screen.getByRole("button", { name: "Refresh inbox" }));
  fireEvent.click(await screen.findByRole("button", { name: "Acknowledge message" }));
  expect((await screen.findByRole("button", { name: "Acknowledged" }) as HTMLButtonElement).disabled).toBe(true);
  expect(api.acknowledgeAgentMessage).toHaveBeenCalledWith("research_agent", "one");
});

it("preserves an unsent draft on failure", async () => {
  vi.mocked(api.storeAgentMessages).mockRejectedValue(new Error("Storage unavailable"));
  render(<AgentMailboxPanel />);
  fireEvent.change(screen.getByLabelText("Mailbox message"), { target: { value: "Keep this draft" } });
  fireEvent.click(screen.getByRole("button", { name: "Store message" }));
  expect((await screen.findByRole("alert")).textContent).toContain("Storage unavailable");
  expect((screen.getByLabelText("Mailbox message") as HTMLTextAreaElement).value).toBe("Keep this draft");
});
