import {cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {V9RoutinePanel} from "../components/Common/V9RoutinePanel";
vi.mock("../api/client",()=>({api:{v9Tools:vi.fn()}}));
afterEach(()=>{cleanup();vi.resetAllMocks();vi.restoreAllMocks();});
it("requires confirmation and displays due routine state",async()=>{
 vi.spyOn(window,"confirm").mockReturnValue(true);
 vi.mocked(api.v9Tools).mockImplementation(async path=>path==="/action-level"?{selected:3,scope:"fixed local"}:{items:[{id:"fixture",title:"Geometry review",state:"ready",due:true,due_at:"2026-12-18T00:00:00Z",next_check:"geometry",revision:2,results:[]}]});
 render(<V9RoutinePanel/>);
 fireEvent.click(screen.getByRole("button",{name:"Refresh routines and action level"}));
 const button=await screen.findByRole("button",{name:"Run next check"});
 fireEvent.click(button);
 expect(await screen.findByText("Routine updated.")).toBeTruthy();
 expect(api.v9Tools).toHaveBeenCalledWith("/routines/fixture","POST",{revision:2,action:"run-next",confirmed:true});
});
