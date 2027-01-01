import {cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {V9StudyPlanPanel} from "../components/Common/V9StudyPlanPanel";
import {V9Workspaces} from "../components/Common/V9Workspaces";
vi.mock("../api/client",()=>({api:{v9Insights:vi.fn()}}));
afterEach(()=>{cleanup();vi.resetAllMocks();});
it("shows a bounded preview and deferred cards",async()=>{
 vi.mocked(api.v9Insights).mockResolvedValue({days:[{date:"2026-12-17",cards:[{id:"x",subject:"Math",question:"Angles"}]}],deferred:2,later:3});
 render(<V9StudyPlanPanel/>);fireEvent.click(screen.getByRole("button",{name:"Preview revision plan"}));
 expect(await screen.findByText("Math: Angles")).toBeTruthy();
 expect(screen.getByText("Deferred: 2 | Due later: 3")).toBeTruthy();
});
it("defers unvisited workspace content and retains drafts with lightweight visuals",()=>{
 render(<V9Workspaces sections={[{name:"Overview",content:<input aria-label="Draft" defaultValue="one"/>},{name:"Learning",content:<p>Study view</p>}]}/>);
 expect(screen.queryByText("Study view")).toBeNull();
 fireEvent.change(screen.getByLabelText("Draft"),{target:{value:"edited"}});
 fireEvent.click(screen.getByLabelText("Lightweight workspace visuals"));
 fireEvent.change(screen.getByLabelText(/Workspace width/),{target:{value:"75"}});
 expect(screen.getByLabelText("Overview workspace").style.width).toBe("75%");
 fireEvent.click(screen.getByRole("button",{name:"Learning"}));expect(screen.getByText("Study view")).toBeTruthy();
 fireEvent.click(screen.getByRole("button",{name:"Overview"}));
 expect((screen.getByLabelText("Draft") as HTMLInputElement).value).toBe("edited");
});
