import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { FocusTimer } from "../components/Common/FocusTimer";
import { PersonalTodoPanel } from "../components/Common/PersonalTodoPanel";
import { DocumentLibraryPanel } from "../components/Common/DocumentLibraryPanel";
import { ResearchAnalyticsPanel } from "../components/Common/ResearchAnalyticsPanel";
vi.mock("../api/client",()=>({api:{listTodos:vi.fn(),listDocuments:vi.fn(),researchAnalytics:vi.fn(),createArtifact:vi.fn()}}));
describe("Expanded desktop workflows",()=>{
  beforeEach(()=>vi.resetAllMocks());
  afterEach(()=>{cleanup();vi.useRealTimers();});
  it("uses a real deadline and supports pause, resume and completion",async()=>{
    vi.useFakeTimers();
    render(<FocusTimer/>);
    fireEvent.change(screen.getByLabelText("Focus duration (minutes)"),{target:{value:"1"}});
    fireEvent.click(screen.getByRole("button",{name:"Start timer"}));
    await act(async()=>{await vi.advanceTimersByTimeAsync(10000);});
    expect(screen.getByLabelText("Time remaining").textContent).toBe("00:50");
    fireEvent.click(screen.getByRole("button",{name:"Pause timer"}));
    await act(async()=>{await vi.advanceTimersByTimeAsync(20000);});
    expect(screen.getByLabelText("Time remaining").textContent).toBe("00:50");
    fireEvent.click(screen.getByRole("button",{name:"Resume timer"}));
    await act(async()=>{await vi.advanceTimersByTimeAsync(50000);});
    expect(screen.getByText("Timer complete.")).toBeTruthy();
    expect(screen.getByLabelText("Time remaining").textContent).toBe("00:00");
  });
  it("searches tasks locally and sorts by priority without mutating them",async()=>{
    vi.mocked(api.listTodos).mockResolvedValue({success:true,tasks:[
      {task_id:"a",title:"Alpha task",priority:"low",status:"pending",progress:0},
      {task_id:"b",title:"Beta task",priority:"critical",status:"pending",progress:0}
    ]});
    render(<PersonalTodoPanel/>);
    fireEvent.click(screen.getByRole("button",{name:"Load personal tasks"}));
    fireEvent.change(await screen.findByLabelText("Sort tasks"),{target:{value:"priority"}});
    expect(screen.getAllByRole("article")[0].textContent).toContain("Beta task");
    fireEvent.change(screen.getByLabelText("Search tasks"),{target:{value:"alpha"}});
    expect(screen.getAllByRole("article")).toHaveLength(1);
    expect(screen.getByText("Alpha task")).toBeTruthy();
  });
  it("compares two real catalog extracts locally",async()=>{
    vi.mocked(api.listDocuments).mockResolvedValue({success:true,items:[
      {item_id:"a",title:"First",content:"abc"},
      {item_id:"b",title:"Second",content:"abcd"}
    ]});
    render(<DocumentLibraryPanel/>);
    fireEvent.click(screen.getByRole("button",{name:"Load or search documents"}));
    fireEvent.click(await screen.findByRole("button",{name:"First"}));
    fireEvent.change(screen.getByLabelText("Compare with another document"),{target:{value:"b"}});
    expect(screen.getByText(/Extracted texts differ/)).toBeTruthy();
    expect(screen.getByText("abcd")).toBeTruthy();
  });
  it("exports actual research counts and scope only after confirmation",async()=>{
    vi.mocked(api.researchAnalytics).mockResolvedValue({success:true,trends:{total_records:1,matching_records:1,periods:[]}});
    vi.mocked(api.createArtifact).mockResolvedValue({success:true});
    render(<ResearchAnalyticsPanel/>);
    fireEvent.click(screen.getByRole("button",{name:"Analyze saved research"}));
    const save=await screen.findByRole("button",{name:"Save research analysis report"});
    expect(api.createArtifact).not.toHaveBeenCalled();
    fireEvent.click(save);
    expect(await screen.findByText("Research analysis saved to Artifact Manager.")).toBeTruthy();
    const payload=vi.mocked(api.createArtifact).mock.calls[0][0];
    expect(JSON.parse(String(payload.content)).analysis.total_records).toBe(1);
  });
});
