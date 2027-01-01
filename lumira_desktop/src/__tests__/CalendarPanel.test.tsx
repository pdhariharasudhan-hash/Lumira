import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { CalendarPanel } from "../components/Common/CalendarPanel";
vi.mock("../api/client", () => ({api: {listCalendarEvents: vi.fn(), saveCalendarEvent: vi.fn(), cancelCalendarEvent: vi.fn()}}));
describe("CalendarPanel", () => {
  beforeEach(() => vi.resetAllMocks());
  afterEach(() => cleanup());
  it("saves a local event and reports overlaps", async () => {
    vi.mocked(api.saveCalendarEvent).mockResolvedValue({success: true, conflict_ids: ["other"]});
    vi.mocked(api.listCalendarEvents).mockResolvedValue({success: true, events: []});
    render(<CalendarPanel />);
    fireEvent.change(screen.getByLabelText("Calendar event title"), {target: {value: "Study session"}});
    fireEvent.change(screen.getByLabelText("Event start"), {target: {value: "2026-12-15T16:00"}});
    fireEvent.change(screen.getByLabelText("Event end"), {target: {value: "2026-12-15T17:00"}});
    fireEvent.click(screen.getByRole("button", {name: "Create calendar event"}));
    expect((await screen.findByRole("status")).textContent).toContain("Overlaps with 1");
    expect(api.saveCalendarEvent).toHaveBeenCalledWith({title: "Study session", start_at: new Date("2026-12-15T16:00").toISOString(), end_at: new Date("2026-12-15T17:00").toISOString()}, undefined);
  });
  it("rejects events with malformed dates", async () => {
    vi.mocked(api.listCalendarEvents).mockResolvedValue({success:true, events:[{event_id:"bad",title:"Invalid event",start_at:"not-a-date",end_at:"2026-12-15T17:00:00Z",status:"scheduled"}]});
    render(<CalendarPanel />);
    fireEvent.click(screen.getByRole("button", {name:"Load calendar"}));
    expect((await screen.findByRole("alert")).textContent).toContain("Calendar response invalid");
    expect(screen.queryByText("Invalid event")).toBeNull();
  });
  it("cancels only through explicit user action", async () => {
    const event = {event_id: "e1", title: "Study", start_at: "2026-12-15T16:00:00Z", end_at: "2026-12-15T17:00:00Z", status: "scheduled"};
    vi.mocked(api.listCalendarEvents).mockResolvedValueOnce({success: true, events: [event]}).mockResolvedValueOnce({success: true, events: [{...event, status: "cancelled"}]});
    vi.mocked(api.cancelCalendarEvent).mockResolvedValue({success: true});
    render(<CalendarPanel />);
    fireEvent.click(screen.getByRole("button", {name: "Load calendar"}));
    fireEvent.click(await screen.findByRole("button", {name: "Cancel event Study"}));
    expect(await screen.findByText("Calendar event cancelled.")).toBeTruthy();
    expect(api.cancelCalendarEvent).toHaveBeenCalledWith("e1");
  });
});
