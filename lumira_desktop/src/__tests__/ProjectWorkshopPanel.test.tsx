import {cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {ProjectWorkshopPanel} from "../components/Common/ProjectWorkshopPanel";
vi.mock("../api/client",()=>({api:{projectWorkshop:vi.fn()}}));
afterEach(()=>{cleanup();vi.resetAllMocks();vi.restoreAllMocks();});
it("compares approaches without executing anything",async()=>{
 vi.mocked(api.projectWorkshop).mockResolvedValue({success:true,recommendation:"balanced",approaches:[{id:"balanced",label:"Staged delivery",steps:["Review","Validate"]}]});
 render(<ProjectWorkshopPanel/>);
 fireEvent.change(screen.getByLabelText("Task objective"),{target:{value:"Study algebra"}});
 fireEvent.click(screen.getByRole("button",{name:"Compare six approaches"}));
 expect(await screen.findByText("Recommended strategy: Staged delivery")).toBeTruthy();
 expect(api.projectWorkshop).toHaveBeenCalledWith("/approaches","POST",expect.objectContaining({objective:"Study algebra",priority:"balanced",offline:true}));
});
it("saves explicitly confirmed component records",async()=>{
 vi.spyOn(window,"confirm").mockReturnValue(true);
 vi.mocked(api.projectWorkshop).mockResolvedValueOnce({success:true,item:{id:"component"}}).mockResolvedValueOnce({success:true,items:[{id:"component",name:"Resistor",model:"1k",quantity:4,availability:"recorded_available",revision:1}]});
 render(<ProjectWorkshopPanel/>);
 for(const [label,value] of [["Component name","Resistor"],["Component model","1k"],["Quantity","4"],["Specifications","Recorded 1k"],["Storage location","Box"]])fireEvent.change(screen.getByLabelText(label),{target:{value}});
 fireEvent.click(screen.getByRole("button",{name:"Add component"}));
 expect(await screen.findByText("Component saved.")).toBeTruthy();
 expect(screen.getByText("Resistor / 1k")).toBeTruthy();
 expect(api.projectWorkshop).toHaveBeenCalledWith("/components","POST",expect.objectContaining({quantity:4,confirmed:true,revision:null}));
});
it("restores the recorded next step and updates using its revision",async()=>{
 vi.spyOn(window,"confirm").mockReturnValue(true);
 const state={objective:"Build dashboard",completed:["Inspect"],remaining:["Test"],files:["src/example.tsx"],errors:[],decisions:[],revision:1};
 vi.mocked(api.projectWorkshop).mockResolvedValueOnce({success:true,checkpoint:{state}}).mockResolvedValueOnce({success:true,checkpoint:{state:{...state,revision:2,completed:["Inspect","Test"],remaining:[]}}});
 render(<ProjectWorkshopPanel/>);
 fireEvent.change(screen.getByLabelText("Handoff project"),{target:{value:"Lumira"}});
 fireEvent.click(screen.getByRole("button",{name:"Load project handoff"}));
 expect(await screen.findByText("Recorded revision 1. Next saved step: Test")).toBeTruthy();
 fireEvent.change(screen.getByLabelText("Completed steps (one per line)"),{target:{value:"Inspect\nTest"}});
 fireEvent.change(screen.getByLabelText("Remaining steps (one per line)"),{target:{value:""}});
 fireEvent.click(screen.getByRole("button",{name:"Update project handoff"}));
 expect(await screen.findByText("Recorded revision 2. Next saved step: No remaining steps recorded.")).toBeTruthy();
 expect(api.projectWorkshop).toHaveBeenCalledWith("/handoff","POST",expect.objectContaining({revision:1,remaining:[],confirmed:true}));
});
