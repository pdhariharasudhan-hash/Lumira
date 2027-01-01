import {cleanup,fireEvent,render,screen,waitFor} from "@testing-library/react";
import {afterEach,beforeEach,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {DesktopToolsPanel} from "../components/Common/DesktopToolsPanel";
vi.mock("../api/client",()=>({api:{desktopTools:vi.fn(),artifactContentUrl:(id:string)=>"/artifacts/"+id+"/content"}}));
beforeEach(()=>{vi.resetAllMocks();vi.spyOn(window,"confirm").mockReturnValue(true);});
afterEach(cleanup);
const view={title:"Lumira Notes Companion",visible:true,displayed_status:"Words: 0",text:"",widgets:[{id:"count",role:"button",visible:true,enabled:true}]};
it("opens, inspects, interacts with and closes only the owned companion",async()=>{
 vi.mocked(api.desktopTools).mockResolvedValueOnce({success:true,session_id:"owned",view}).mockResolvedValueOnce({success:true,view:{...view,text:"Study notes"}}).mockResolvedValueOnce({success:true,view:{...view,text:"Study notes",displayed_status:"Words: 2"}}).mockResolvedValueOnce({success:true,closed:true});
 render(<DesktopToolsPanel/>);
 vi.mocked(window.confirm).mockReturnValueOnce(false);
 fireEvent.click(screen.getByRole("button",{name:"Open notes companion"}));
 expect(api.desktopTools).not.toHaveBeenCalled();
 fireEvent.click(screen.getByRole("button",{name:"Open notes companion"}));
 await screen.findByText("Lumira Notes Companion / Visible");
 fireEvent.change(screen.getByLabelText("Companion notes"),{target:{value:"Study notes"}});
 fireEvent.click(screen.getByRole("button",{name:"Replace companion notes"}));
 await screen.findByText("Study notes",{selector:"pre"});
 fireEvent.click(screen.getByRole("button",{name:"Click count words"}));
 await screen.findByText("Words: 2");
 expect(api.desktopTools).toHaveBeenCalledWith("/companion/owned/interact","POST",{action:"count",confirmed:true});
 fireEvent.click(screen.getByRole("button",{name:"Close companion"}));
 await waitFor(()=>expect(screen.queryByText("Words: 2")).toBeNull());
});
it("runs a reviewed sequence and reports failure accurately",async()=>{
 vi.mocked(api.desktopTools).mockResolvedValueOnce({success:true,session_id:"owned",view}).mockResolvedValueOnce({success:false,state:"assertion_failed",view:{...view,text:"Read and recall"}});
 render(<DesktopToolsPanel/>);
 fireEvent.click(screen.getByRole("button",{name:"Reconnect to owned companion"}));
 await screen.findByText("Lumira Notes Companion / Visible");
 fireEvent.change(screen.getByLabelText("Companion notes"),{target:{value:"Read"}});
 fireEvent.change(screen.getByLabelText("Append text"),{target:{value:" and recall"}});
 fireEvent.change(screen.getByLabelText("Expected word count"),{target:{value:"4"}});
 fireEvent.click(screen.getByRole("button",{name:"Run reviewed notes sequence"}));
 expect(await screen.findByText("Sequence stopped at a failed assertion.")).toBeTruthy();
 expect(api.desktopTools).toHaveBeenLastCalledWith("/companion/owned/automate","POST",{confirmed:true,steps:[{action:"set",text:"Read"},{action:"append",text:" and recall"},{action:"count"},{action:"assert_word_count",expected:4}]});
});
it("shows a downloadable validated local release and sandboxed preview",async()=>{
 vi.mocked(api.desktopTools).mockResolvedValue({success:true,tests_passed:4,release_commit:"commit123",artifact:{artifact_id:"release1"}});
 render(<DesktopToolsPanel/>);
 fireEvent.change(screen.getByLabelText("Study page title"),{target:{value:"Algebra"}});
 fireEvent.change(screen.getByLabelText("Study page notes"),{target:{value:"Review equations"}});
 fireEvent.click(screen.getByRole("button",{name:"Build local study release"}));
 expect(await screen.findByText("Local release validated: 4 checks passed.")).toBeTruthy();
 expect(screen.getByRole("link",{name:"Save release ZIP"}).getAttribute("href")).toBe("/artifacts/release1/content");
 const preview=screen.getByTitle("Local study page preview");
 expect(preview.getAttribute("sandbox")).toBe("");
 expect(preview.getAttribute("src")).toBe("/desktop-tools/release/release1/preview");
});

it("updates only the owned battery indicator after confirmation",async()=>{
 vi.mocked(api.desktopTools).mockResolvedValueOnce({success:true,session_id:"owned",view}).mockResolvedValueOnce({success:true,telemetry:{percent:52},displayed_indicator:"Battery rule: normal",output_confirmed:true,physical_actuation:false}).mockResolvedValueOnce({success:true,view:{...view,power_indicator:"Battery rule: normal"}});
 render(<DesktopToolsPanel/>);
 fireEvent.click(screen.getByRole("button",{name:"Open notes companion"}));
 await screen.findByText("Lumira Notes Companion / Visible");
 fireEvent.change(screen.getByLabelText("Low battery threshold (%)"),{target:{value:"25"}});
 vi.mocked(window.confirm).mockReturnValueOnce(false);
 fireEvent.click(screen.getByRole("button",{name:"Evaluate battery indicator"}));
 expect(api.desktopTools).toHaveBeenCalledTimes(1);
 fireEvent.click(screen.getByRole("button",{name:"Evaluate battery indicator"}));
 expect(await screen.findByText("Battery: 52%; Battery rule: normal")).toBeTruthy();
 expect(api.desktopTools).toHaveBeenCalledWith("/companion/owned/battery-rule","POST",{confirmed:true,threshold:25});
});

it("retains the owned companion when closure is not confirmed",async()=>{
 vi.mocked(api.desktopTools).mockResolvedValueOnce({success:true,session_id:"owned",view}).mockResolvedValueOnce({success:false,closed:false});
 render(<DesktopToolsPanel/>);
 fireEvent.click(screen.getByRole("button",{name:"Open notes companion"}));
 await screen.findByText("Lumira Notes Companion / Visible");
 fireEvent.click(screen.getByRole("button",{name:"Close companion"}));
 expect((await screen.findByRole("alert")).textContent).toContain("closure was not confirmed");
 expect(screen.getByText("Lumira Notes Companion / Visible")).toBeTruthy();
});
it("does not claim a broken release was validated",async()=>{
 vi.mocked(api.desktopTools).mockResolvedValue({success:true,release_commit:"commit123"});
 render(<DesktopToolsPanel/>);
 fireEvent.change(screen.getByLabelText("Study page title"),{target:{value:"Algebra"}});
 fireEvent.change(screen.getByLabelText("Study page notes"),{target:{value:"Review equations"}});
 fireEvent.click(screen.getByRole("button",{name:"Build local study release"}));
 expect((await screen.findByRole("alert")).textContent).toContain("not validated");
 expect(screen.queryByRole("link",{name:"Save release ZIP"})).toBeNull();
});
