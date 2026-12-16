import { cleanup, fireEvent, render, screen, act } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { ReminderInboxPanel } from "../components/Common/ReminderInboxPanel";
vi.mock("../api/client", () => ({api: {listReminders: vi.fn(), listNotifications: vi.fn(), createReminder: vi.fn(), checkDueReminders: vi.fn(), cancelReminder: vi.fn(), markNotificationRead: vi.fn(), markAllNotificationsRead: vi.fn()}}));
describe("ReminderInboxPanel", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(api.listReminders).mockResolvedValue({success: true, reminders: []});
    vi.mocked(api.listNotifications).mockResolvedValue({success: true, notifications: []});
  });
  afterEach(() => {cleanup(); vi.useRealTimers();});
  it("creates an offset-aware reminder from local time", async () => {
    vi.mocked(api.createReminder).mockResolvedValue({success: true});
    render(<ReminderInboxPanel />);
    fireEvent.change(screen.getByLabelText("Reminder message"), {target: {value: "Review notes"}});
    fireEvent.change(screen.getByLabelText("Reminder due time"), {target: {value: "2026-12-15T17:00"}});
    fireEvent.click(screen.getByRole("button", {name: "Save reminder"}));
    expect(await screen.findByText("Reminder saved.")).toBeTruthy();
    expect(api.createReminder).toHaveBeenCalledWith("Review notes", new Date("2026-12-15T17:00").toISOString());
  });
  it("shows partial delivery and lets the user read the delivered notification", async () => {
    vi.mocked(api.checkDueReminders).mockResolvedValue({success: false, pending_delivery: 1, reminders: [{id: "r1"}]});
    vi.mocked(api.listNotifications).mockResolvedValueOnce({success: true, notifications: [{id: "n1", message: "Review notes", status: "unread", level: "info"}]}).mockResolvedValueOnce({success: true, notifications: [{id: "n1", message: "Review notes", status: "read", level: "info"}]});
    vi.mocked(api.markNotificationRead).mockResolvedValue({success: true});
    render(<ReminderInboxPanel />);
    fireEvent.click(screen.getByRole("button", {name: "Check due reminders"}));
    expect((await screen.findByRole("alert")).textContent).toContain("1 due reminders");
    fireEvent.click(await screen.findByRole("button", {name: "Mark read: Review notes"}));
    expect(await screen.findByText("Notifications (0 unread)")).toBeTruthy();
    expect(api.markNotificationRead).toHaveBeenCalledWith("n1");
  });
  it("polls only after opt-in and stops on unmount", async () => {
    vi.useFakeTimers();
    vi.mocked(api.checkDueReminders).mockResolvedValue({success: true, pending_delivery: 0, reminders: []});
    const view = render(<ReminderInboxPanel />);
    await act(async () => {await vi.advanceTimersByTimeAsync(30000);});
    expect(api.checkDueReminders).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("checkbox"));
    await act(async () => {await vi.advanceTimersByTimeAsync(30000);});
    expect(api.checkDueReminders).toHaveBeenCalledTimes(1);
    view.unmount();
    await act(async () => {await vi.advanceTimersByTimeAsync(60000);});
    expect(api.checkDueReminders).toHaveBeenCalledTimes(1);
  });
});
