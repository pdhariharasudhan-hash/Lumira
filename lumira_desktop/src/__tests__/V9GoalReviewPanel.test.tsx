import {cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {V9GoalReviewPanel,V9StaticReviewPanel} from "../components/Common/V9GoalReviewPanel";
vi.mock("../api/client",()=>({api:{v9Tools:vi.fn()}}));
afterEach(()=>{cleanup();vi.resetAllMocks();vi.restoreAllMocks();});
it("requires evidence for accepted criteria and labels user review",async()=>{
 vi.spyOn(window,"confirm").mockReturnValue(true);
 vi.mocked(api.v9Tools).mockResolvedValue({accepted_count:1,criterion_count:1});
 render(<V9GoalReviewPanel/>);
 fireEvent.change(screen.getByLabelText("Goal objective"),{target:{value:"Review notes"}});
 fireEvent.change(screen.getByLabelText("Constraints (one per line)"),{target:{value:"Local only\nReview evidence"}});
 fireEvent.change(screen.getByLabelText("Criterion 1"),{target:{value:"Check notes"}});
 fireEvent.change(screen.getByLabelText("Review status 1"),{target:{value:"accepted"}});
 const button=screen.getByRole("button",{name:"Review goal"}) as HTMLButtonElement;
 expect(button.disabled).toBe(true);
 fireEvent.change(screen.getByLabelText("Evidence 1"),{target:{value:"Reviewed"}});
 fireEvent.click(button);
 expect(await screen.findByText(/1\/1 criteria accepted by you/)).toBeTruthy();
 expect(api.v9Tools).toHaveBeenCalledWith("/goal-review","POST",expect.objectContaining({constraints:["Local only","Review evidence"]}));
});
it("parses selected source without claiming execution",async()=>{
 vi.spyOn(window,"confirm").mockReturnValue(true);
 vi.mocked(api.v9Tools).mockResolvedValue({syntax_valid:false,findings:[{message:"Invalid syntax",line:1}]});
 render(<V9StaticReviewPanel/>);
 fireEvent.change(screen.getByLabelText("Selected source"),{target:{value:"def ("}});
 fireEvent.click(screen.getByRole("button",{name:"Check syntax"}));
 expect(await screen.findByText("Parser found issues; not executed.")).toBeTruthy();
});
