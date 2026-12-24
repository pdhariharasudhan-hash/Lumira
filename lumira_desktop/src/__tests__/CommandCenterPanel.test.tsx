import {cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {CommandCenterPanel} from "../components/Common/CommandCenterPanel";
vi.mock("../api/client",()=>({api:{commandCenter:vi.fn(),removeImportedMemory:vi.fn()}}));
afterEach(()=>{cleanup();vi.resetAllMocks();vi.restoreAllMocks();});
it("shows available and unavailable dashboard sections",async()=>{
 vi.mocked(api.commandCenter).mockResolvedValue({success:true,timestamp:"fixture",sections:{tasks:{status:"available",data:[]},health:{status:"unavailable",reason:"OSError"}}});
 render(<CommandCenterPanel/>);
 fireEvent.click(screen.getByRole("button",{name:"Refresh command center"}));
 expect(await screen.findByText("tasks: 0 records")).toBeTruthy();
 expect(screen.getByText("health: unavailable")).toBeTruthy();
});
it("requires reviewed selection and confirmation before storing a context record",async()=>{
 vi.spyOn(window,"confirm").mockReturnValue(true);
 vi.mocked(api.commandCenter).mockResolvedValueOnce({success:true,preview_token:"fixture",items:[{index:0,title:"Plan",text:"Review fractions",project_id:"revision",source:"notes",historical:true,status:"ready"}]}).mockResolvedValueOnce({success:true,count:1}).mockResolvedValueOnce({success:true,items:[]});
 render(<CommandCenterPanel/>);
 fireEvent.change(screen.getByLabelText("Project memory space"),{target:{value:"Revision"}});
 fireEvent.change(screen.getByLabelText("Source label"),{target:{value:"notes"}});
 fireEvent.change(screen.getByLabelText("Memory title"),{target:{value:"Plan"}});
 fireEvent.change(screen.getByLabelText("Reviewed context"),{target:{value:"Review fractions"}});
 fireEvent.click(screen.getByRole("button",{name:"Preview context import"}));
 await screen.findByText("Review fractions",{selector:"p"});
 expect((screen.getByRole("button",{name:"Save selected context"}) as HTMLButtonElement).disabled).toBe(true);
 fireEvent.click(screen.getByLabelText("Plan - ready"));
 fireEvent.click(screen.getByRole("button",{name:"Save selected context"}));
 expect(await screen.findByText("Saved 1 reviewed record(s).")).toBeTruthy();
 expect(api.commandCenter).toHaveBeenCalledWith("/import/apply","POST",expect.objectContaining({confirmed:true,selected:[0],preview_token:"fixture"}));
});

it("previews a selected memory JSON only after explicit action and strips recall fields",async()=>{
 const record={kind:"study",title:"Old lesson",text:"Review angles",recall:true,historical:false,id:"previous"};
 const file=new File([JSON.stringify({schema_version:1,items:[record]})],"memory.json",{type:"application/json"});
 Object.defineProperty(file,"text",{value:async()=>JSON.stringify({schema_version:1,items:[record]})});
 vi.mocked(api.commandCenter).mockResolvedValue({success:true,preview_token:"fixture",items:[{index:0,title:"Old lesson",text:"Review angles",project_id:"revision",source:"saved notes",historical:true,status:"ready"}]});
 render(<CommandCenterPanel/>);
 fireEvent.change(screen.getByLabelText("Project memory space"),{target:{value:"Revision"}});
 fireEvent.change(screen.getByLabelText("Source label"),{target:{value:"saved notes"}});
 fireEvent.change(screen.getByLabelText("Reviewed context JSON"),{target:{files:[file]}});
 expect(api.commandCenter).not.toHaveBeenCalled();
 fireEvent.click(screen.getByRole("button",{name:"Preview selected JSON context"}));
 await screen.findByText("Review angles",{selector:"p"});
 expect(api.commandCenter).toHaveBeenCalledTimes(1);
 expect(api.commandCenter).toHaveBeenCalledWith("/import/preview","POST",{project:"Revision",source:"saved notes",records:[{kind:"study",title:"Old lesson",text:"Review angles",historical:true}]});
 expect((screen.getByRole("button",{name:"Save selected context"}) as HTMLButtonElement).disabled).toBe(true);
});

it("previews only selected local excerpts without automatic persistence",async()=>{
 const contents="Geometry notes\nReview angles.\n\nUnselected private example.";
 const file=new File([contents],"notes.txt",{type:"text/plain"});
 Object.defineProperty(file,"text",{value:async()=>contents});
 vi.spyOn(window,"confirm").mockReturnValue(true);
 vi.mocked(api.commandCenter).mockResolvedValue({success:true,preview_token:"fixture",items:[{index:0,title:"Note section 1",text:"Geometry notes\nReview angles.",project_id:"revision",source:"notes.txt",historical:true,status:"ready"}]});
 render(<CommandCenterPanel/>);
 fireEvent.change(screen.getByLabelText("Project memory space"),{target:{value:"Revision"}});
 fireEvent.change(screen.getByLabelText("Source label"),{target:{value:"notes.txt"}});
 fireEvent.change(screen.getByLabelText("Context excerpt file"),{target:{files:[file]}});
 fireEvent.click(screen.getByRole("button",{name:"Read selected excerpts locally"}));
 await screen.findByText("Unselected private example.");
 expect(api.commandCenter).not.toHaveBeenCalled();
 fireEvent.change(screen.getByLabelText("Filter relevant excerpts"),{target:{value:"Geometry"}});
 expect(screen.queryByText("Unselected private example.")).toBeNull();
 fireEvent.click(screen.getByLabelText("Note section 1"));
 fireEvent.click(screen.getByRole("button",{name:"Preview selected excerpts for memory"}));
 await screen.findByRole("button",{name:"Save selected context"});
 expect(api.commandCenter).toHaveBeenCalledTimes(1);
 expect(api.commandCenter).toHaveBeenCalledWith("/import/preview","POST",{project:"Revision",source:"notes.txt",records:[{kind:"project",title:"Note section 1",text:"Geometry notes\nReview angles.",historical:true}]});
 expect((screen.getByRole("button",{name:"Save selected context"}) as HTMLButtonElement).disabled).toBe(true);
});
