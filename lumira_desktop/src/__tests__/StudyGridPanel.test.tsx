import {cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {StudyGridPanel} from "../components/Common/StudyGridPanel";
vi.mock("../api/client",()=>({api:{studyGrid:vi.fn()}}));
afterEach(()=>{cleanup();vi.resetAllMocks();});
it("solves the entered fictional board and displays turn-by-turn states",async()=>{
 vi.mocked(api.studyGrid).mockResolvedValue({success:true,state:"solved",moves:1,frames:[{A:[0,0]},{A:[0,1]}]});
 render(<StudyGridPanel/>);
 fireEvent.change(screen.getByLabelText("Puzzle board"),{target:{value:"Aa\n.."}});
 fireEvent.click(screen.getByRole("button",{name:"Solve board puzzle"}));
 expect(await screen.findByText("Solved in 1 turns.")).toBeTruthy();
 expect(api.studyGrid).toHaveBeenCalledWith(["Aa",".."]);
 fireEvent.click(screen.getByRole("button",{name:"Next turn"}));
 expect(screen.getByRole("slider").getAttribute("value")).toBe("1");
 expect(screen.getAllByRole("gridcell")[1].textContent).toBe("A");
});
it("reports no solution without claiming successful movement",async()=>{
 vi.mocked(api.studyGrid).mockResolvedValue({success:true,state:"no_solution",frames:[]});
 render(<StudyGridPanel/>);
 fireEvent.click(screen.getByRole("button",{name:"Solve board puzzle"}));
 expect(await screen.findByText("No solution exists.")).toBeTruthy();
 expect(screen.queryByRole("grid")).toBeNull();
});
