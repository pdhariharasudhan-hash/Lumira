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
