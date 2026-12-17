import {cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {V9TracePanel} from "../components/Common/V9TracePanel";
vi.mock("../api/client",()=>({api:{v9Trace:vi.fn()}}));
afterEach(()=>{cleanup();vi.resetAllMocks();});
it("displays recorded failure and pending dependencies without implying execution",async()=>{
 vi.mocked(api.v9Trace).mockResolvedValueOnce({workflows:[{id:"w",title:"Review",status:"failed"}],skills:[]}).mockResolvedValueOnce({title:"Review",status:"failed",steps:[{title:"Read",status:"failed",tool:"not recorded",blocker:"Missing reference"},{title:"Check",status:"pending",tool:"not recorded",unmet_dependency_ids:["first"]}]});
 render(<V9TracePanel/>);fireEvent.click(screen.getByRole("button",{name:"Load execution records"}));await screen.findByRole("option",{name:"Review / failed"});
 fireEvent.change(screen.getByLabelText("Recorded operation"),{target:{value:"/workflow/w"}});
 fireEvent.click(screen.getByRole("button",{name:"Refresh selected timeline"}));expect(await screen.findByText("Recorded blocker: Missing reference")).toBeTruthy();expect(screen.getByText("1 unmet dependencies")).toBeTruthy();
});
