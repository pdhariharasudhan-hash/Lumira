import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { DailyCheckIn, PersonalOSPanel } from "../components/Common/PersonalOSPanel";

vi.mock("../api/client", () => ({ api: {
  personalDailyBriefing: vi.fn(), personalCheckIn: vi.fn(), personalMemories: vi.fn(),
  personalMemoryGraph: vi.fn(), savePersonalMemory: vi.fn(), removePersonalMemory: vi.fn(),
  setPersonalDeadline: vi.fn(),
}}));
beforeEach(() => {
  vi.resetAllMocks();
  window.localStorage.clear();
  vi.mocked(api.personalDailyBriefing).mockResolvedValue({success:true,date:"2026-12-16",
    calendar:[{title:"Science class"}],due_today:[{title:"Finish notes"}],
    overdue:[{title:"Review algebra",suggestion:"Choose one small next step."}],
    tasks:[{task_id:"task-1",title:"Finish notes"}],projects:[{title:"Science project",percent:50}],
    goals:[],study:[],reminders:[],project_scope:"Recorded workflows only"});
  vi.mocked(api.personalMemories).mockResolvedValue({success:true,items:[]});
  vi.mocked(api.personalMemoryGraph).mockResolvedValue({success:true,nodes:[],edges:[]});
});
afterEach(()=>{cleanup();vi.useRealTimers();});
it("renders calendar, overdue recovery suggestions and real progress",async()=>{
  render(<PersonalOSPanel/>);
  fireEvent.click(screen.getByRole("button",{name:"Refresh personal briefing"}));
  expect(await screen.findByText("Science class")).toBeTruthy();
  expect(screen.getByText("Choose one small next step.")).toBeTruthy();
  expect(screen.getByText("50% recorded workflow progress")).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Commitment task"),{target:{value:"task-1"}});
  fireEvent.change(screen.getByLabelText("Commitment date"),{target:{value:"2026-12-17"}});
  vi.mocked(api.setPersonalDeadline).mockResolvedValue({success:true});
  fireEvent.click(screen.getByRole("button",{name:"Save deadline"}));
  await waitFor(()=>expect(api.setPersonalDeadline).toHaveBeenCalledWith("task-1","2026-12-17"));
  expect((await screen.findByRole("status")).textContent).toBe("Deadline saved.");
});
it("saves an explicit memory with opt-in recall and preserves failed drafts",async()=>{
  render(<PersonalOSPanel/>);
  fireEvent.change(screen.getByLabelText("Memory title"),{target:{value:"Study goal"}});
  fireEvent.change(screen.getByLabelText("Memory details"),{target:{value:"Practice algebra"}});
  fireEvent.change(screen.getByLabelText("Memory tags"),{target:{value:"math,study"}});
  vi.mocked(api.savePersonalMemory).mockRejectedValueOnce(new Error("Storage unavailable"));
  fireEvent.click(screen.getByRole("button",{name:"Save memory"}));
  expect((await screen.findByRole("alert")).textContent).toContain("Storage unavailable");
  expect((screen.getByLabelText("Memory details") as HTMLTextAreaElement).value).toBe("Practice algebra");
  expect(vi.mocked(api.savePersonalMemory).mock.calls[0][0].recall).toBe(false);
  fireEvent.click(screen.getByLabelText("Allow automatic recall in future chats"));
  vi.mocked(api.savePersonalMemory).mockResolvedValue({success:true});
  fireEvent.click(screen.getByRole("button",{name:"Save memory"}));
  expect((await screen.findByRole("status")).textContent).toBe("Memory saved locally.");
  expect(api.savePersonalMemory).toHaveBeenLastCalledWith({kind:"conversation",title:"Study goal",text:"Practice algebra",tags:["math","study"],recall:true});
});
it("checks in once per local day and respects the pause control",async()=>{
  vi.useFakeTimers();
  vi.setSystemTime(new Date(2026,11,16,8,0));
  vi.mocked(api.personalCheckIn).mockResolvedValue({success:true,state:"available"});
  render(<DailyCheckIn/>);
  await vi.advanceTimersByTimeAsync(300000);
  expect(api.personalCheckIn).toHaveBeenCalledTimes(1);
  cleanup();
  window.localStorage.setItem("lumira.personal-os.check-in","paused");
  render(<DailyCheckIn/>);
  await vi.advanceTimersByTimeAsync(300000);
  expect(api.personalCheckIn).toHaveBeenCalledTimes(1);
});
