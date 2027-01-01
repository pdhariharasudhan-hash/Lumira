import {cleanup,fireEvent,render,screen,waitFor} from "@testing-library/react";
import {afterEach,beforeEach,describe,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {ProviderDiagnosticsPanel} from "../components/Common/ProviderDiagnosticsPanel";
import {ProjectExportPanel} from "../components/Common/ProjectExportPanel";
import {CalendarPanel} from "../components/Common/CalendarPanel";
import {SecurityAuditPanel} from "../components/Common/SecurityAuditPanel";
vi.mock("../api/client",()=>({api:{providerStatus:vi.fn(),projectTextExport:vi.fn(),artifactContentUrl:(id:string)=>"/artifacts/"+id+"/content",listCalendarEvents:vi.fn(),saveCalendarEvent:vi.fn(),securityAuditSummary:vi.fn()}}));
beforeEach(()=>vi.resetAllMocks());
afterEach(cleanup);
describe("Desktop workflow reliability",()=>{
  it("clears stale provider registrations when refresh is malformed",async()=>{
    vi.mocked(api.providerStatus).mockResolvedValueOnce({providers:{vision:{registered:true,configured:true,model:"example"}}}).mockResolvedValueOnce({});
    render(<ProviderDiagnosticsPanel/>);
    await screen.findByText("vision");
    fireEvent.click(screen.getByRole("button",{name:"Refresh providers"}));
    expect((await screen.findByRole("alert")).textContent).toContain("not confirmed");
    expect(screen.queryByText("vision")).toBeNull();
  });
  it("filters actual registered providers without making new API requests",async()=>{
    vi.mocked(api.providerStatus).mockResolvedValue({providers:{vision:{registered:true,configured:true},speech:{registered:false,configured:true}}});
    render(<ProviderDiagnosticsPanel/>);
    await screen.findByText("vision");
    fireEvent.change(screen.getByLabelText("Registration filter"),{target:{value:"registered"}});
    expect(screen.queryByText("speech")).toBeNull();
    expect(api.providerStatus).toHaveBeenCalledTimes(1);
  });
  it("never displays an export for the previous project or version",async()=>{
    vi.mocked(api.projectTextExport).mockResolvedValue({success:true,project:"study",version:"v1",source_modified:false,file_count:1,files:["README.md"],artifact:{artifact_id:"old"}});
    const view=render(<ProjectExportPanel project="study" version="v1"/>);
    fireEvent.click(screen.getByRole("button",{name:"Create project text ZIP"}));
    await screen.findByRole("link",{name:"Download project text ZIP"});
    view.rerender(<ProjectExportPanel project="study" version="v2"/>);
    expect(screen.queryByRole("link",{name:"Download project text ZIP"})).toBeNull();
    expect(api.projectTextExport).toHaveBeenCalledTimes(1);
  });
  it("distinguishes a saved calendar event from a failed refresh",async()=>{
    vi.mocked(api.saveCalendarEvent).mockResolvedValue({success:true});
    vi.mocked(api.listCalendarEvents).mockRejectedValue(new Error("offline"));
    render(<CalendarPanel/>);
    fireEvent.change(screen.getByLabelText("Calendar event title"),{target:{value:"Project review"}});
    fireEvent.change(screen.getByLabelText("Event start"),{target:{value:"2026-12-19T16:00"}});
    fireEvent.change(screen.getByLabelText("Event end"),{target:{value:"2026-12-19T17:00"}});
    fireEvent.click(screen.getByRole("button",{name:"Create calendar event"}));
    expect((await screen.findByRole("alert")).textContent).toContain("Event change recorded, but refresh failed");
    expect(api.saveCalendarEvent).toHaveBeenCalledTimes(1);
  });
  it("clears loaded calendar events when the date range changes",async()=>{
    vi.mocked(api.listCalendarEvents).mockResolvedValue({success:true,events:[{event_id:"event-1",title:"Project review",start_at:"2026-12-19T16:00:00",end_at:"2026-12-19T17:00:00",status:"scheduled"}]});
    render(<CalendarPanel/>);
    fireEvent.click(screen.getByRole("button",{name:"Load calendar"}));
    await screen.findByText("Project review");
    fireEvent.change(screen.getByLabelText("Calendar range end"),{target:{value:"2027-01-10T16:00"}});
    expect(screen.queryByText("Project review")).toBeNull();
    expect(api.listCalendarEvents).toHaveBeenCalledTimes(1);
  });
  it("filters confirmed audit events with no additional request",async()=>{
    vi.mocked(api.securityAuditSummary).mockResolvedValue({success:true,integrity_valid:true,event_count:2,events:[{sequence:1,event_type:"review",outcome:"allowed",action:"read",actor:"api"},{sequence:2,event_type:"review",outcome:"blocked",action:"review",actor:"api"}]});
    render(<SecurityAuditPanel/>);
    fireEvent.click(screen.getByRole("button",{name:"Check audit integrity"}));
    await screen.findByText("review · blocked");
    fireEvent.change(screen.getByLabelText("Audit outcome filter"),{target:{value:"blocked"}});
    await waitFor(()=>expect(screen.queryByText("review · allowed")).toBeNull());
    expect(api.securityAuditSummary).toHaveBeenCalledTimes(1);
  });
});
