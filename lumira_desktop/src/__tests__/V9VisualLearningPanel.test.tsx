import {cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {V9VisualLearningPanel,V9CodeLessonPanel} from "../components/Common/V9VisualLearningPanel";
vi.mock("../api/client",()=>({api:{v9Tools:vi.fn()}}));
afterEach(()=>{cleanup();vi.resetAllMocks();vi.restoreAllMocks();});
it("uses only a selected file and reveals generated answers on request",async()=>{
 vi.spyOn(window,"confirm").mockReturnValue(true);
 vi.mocked(api.v9Tools).mockResolvedValue({diagram:{width:128,height:128,answer:1,objects:[{id:"S1",kind:"square",pixels:400,box:{x:10,y:10,width:20,height:20}}]},questions:[{question:"Count?",answer:1,evidence_ids:["S1"]}],roles:[]});
 render(<V9VisualLearningPanel/>);
 const file=new File(["fixture"],"diagram.png",{type:"image/png"});
 Object.defineProperty(file,"arrayBuffer",{value:async()=>new Uint8Array([1,2,3]).buffer});
 fireEvent.change(screen.getByLabelText("Educational PNG"),{target:{files:[file]}});
 await screen.findByText("diagram.png");
 fireEvent.click(screen.getByRole("button",{name:"Build visual lesson with specialists"}));
 expect(await screen.findByText("Detected count: 1")).toBeTruthy();
 expect(screen.queryByText(/Answer: 1/)).toBeNull();
 fireEvent.click(screen.getByRole("button",{name:"Reveal answers"}));
 expect(screen.getByText(/Answer: 1/)).toBeTruthy();
});
it("creates a static coding checklist",async()=>{
 vi.spyOn(window,"confirm").mockReturnValue(true);
 vi.mocked(api.v9Tools).mockResolvedValue({complete:true,roles:[],steps:[{task:"Review line 1",evidence:"Syntax error"}]});
 render(<V9CodeLessonPanel/>);
 fireEvent.change(screen.getByLabelText("Source for lesson"),{target:{value:"return 1"}});
 fireEvent.click(screen.getByRole("button",{name:"Prepare coding lesson"}));
 expect(await screen.findByText("Specialist handoff complete")).toBeTruthy();
 expect(api.v9Tools).toHaveBeenCalledWith("/code-lesson","POST",{language:"python",source:"return 1",confirmed:true});
});
